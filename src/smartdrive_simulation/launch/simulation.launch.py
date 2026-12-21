import math
import os
from shlex import quote

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, RegisterEventHandler, Shutdown
from launch.conditions import UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def simulation_nodes(context):
    def option(name):
        return LaunchConfiguration(name).perform(context)

    fusion = option('sensor_fusion') == 'true'
    evaluation = option('evaluation') == 'true'
    validation_inputs = option('validation_inputs') == 'true'
    variant = option('robot_variant')
    cad = variant != 'legacy'
    if (evaluation and not fusion) or (validation_inputs and not evaluation):
        raise ValueError('Evaluation requires sensor fusion, and validation inputs require evaluation.')

    xacro_options = []
    if fusion:
        xacro_options.extend(['sensors:=true', f'evaluation:={str(evaluation).lower()}'])
        for name in ('gyro_stddev', 'gyro_bias', 'left_wheel_slip'):
            number = float(option(name))
            if (not math.isfinite(number) or (name == 'gyro_stddev' and number <= 0)
                    or (name == 'left_wheel_slip' and number < 0)):
                raise ValueError(f'Invalid {name}: {number}')
            xacro_options.append(f'{name}:={number}')

    simulation_share = get_package_share_directory('smartdrive_simulation')
    control_share = get_package_share_directory('smartdrive_control')

    world = 'smartdrive_sensor_test.sdf' if fusion else 'smartdrive_test.sdf'
    world_file = option('world_file') or os.path.join(simulation_share, 'worlds', world)
    config = os.path.join(simulation_share, 'config')
    world_name = 'smartdrive_world'
    xacro_file = os.path.join(control_share, 'urdf',
                              f'smartdrive_{variant}_control.urdf.xacro' if cad
                              else 'smartdrive_control.urdf.xacro')

    robot_description = ParameterValue(
        Command([
            FindExecutable(name='xacro'),
            ' ',
            quote(xacro_file),
            ' ' + ' '.join(xacro_options),
        ]),
        value_type=str,
    )

    # Run both processes directly so launch can stop them before a restart.
    server_command = [FindExecutable(name='gz'), 'sim', '-r', '-s', world_file, '--force-version', '8']
    if fusion and option('headless_rendering') == 'true':
        server_command += ['--headless-rendering']
    gazebo_server = ExecuteProcess(
        cmd=server_command,
        name='gazebo_server',
        output='screen',
        on_exit=Shutdown(),
    )
    gui_command = [FindExecutable(name='gz'), 'sim', '-g', '--force-version', '8']
    if option('gui_render_engine') != 'ogre2':
        gui_command += ['--render-engine-gui', option('gui_render_engine')]
    gazebo_gui = ExecuteProcess(
        cmd=gui_command,
        name='gazebo_gui',
        output='screen',
        condition=UnlessCondition(LaunchConfiguration('headless')),
        on_exit=Shutdown(),
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )

    gazebo_clock = f'/world/{world_name}/clock'
    clock_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='gazebo_clock_bridge',
        output='screen',
        arguments=[f'{gazebo_clock}@rosgraph_msgs/msg/Clock[gz.msgs.Clock'],
        remappings=[(gazebo_clock, '/clock')],
    )

    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_smartdrive',
        output='screen',
        arguments=[
            '-world', world_name,
            '-topic', 'robot_description',
            '-name', 'smartdrive',
            '-x', '0.0',
            '-y', '0.0',
            '-z', '0.080' if cad else LaunchConfiguration('spawn_z'),
        ],
    )

    def spawner(name, extra=()):
        return Node(
            package='controller_manager',
            executable='spawner',
            output='screen',
            arguments=[name, '--controller-manager-timeout', '60', *extra],
        )

    geometry_file = os.path.join(
        get_package_share_directory('smartdrive_description'), 'config',
        f'{variant}_wheel_geometry.yaml' if cad else 'wheel_geometry.yaml')
    states = spawner('joint_state_broadcaster')
    drive_parameters = [
        '--param-file', geometry_file,
        '--param-file', os.path.join(control_share, 'config', 'drive.yaml'),
    ]
    wheel_topic = '/odom'
    if fusion:
        drive_parameters.extend(['--param-file', os.path.join(config, 'fusion_drive.yaml')])
        wheel_topic = '/odometry/wheel'
    if cad:
        drive_parameters.extend(['--param-file', os.path.join(control_share, 'config',
                                                              f'{variant}_drive.yaml')])
    drive = spawner('drive', [
        *drive_parameters, '--controller-ros-args', f'-r ~/cmd_vel:=/cmd_vel -r ~/odom:={wheel_topic}',
    ])

    def after_success(process, next_actions):
        def on_exit(event, context):
            if context.is_shutdown:
                return []
            if event.returncode != 0:
                return [Shutdown(reason=f'{process.name} exited with {event.returncode}')]
            return next_actions
        return RegisterEventHandler(OnProcessExit(target_action=process, on_exit=on_exit))

    actions = [
        after_success(spawn_robot, [states]),
        after_success(states, [drive]),
        after_success(drive, []),
        gazebo_server,
        gazebo_gui,
        robot_state_publisher,
        clock_bridge,
        spawn_robot,
    ]

    def bridge(name, filename):
        return Node(
            package='ros_gz_bridge', executable='parameter_bridge', name=name,
            parameters=[{'config_file': os.path.join(config, filename), 'use_sim_time': True}],
            output='screen',
        )

    if fusion:
        ekf_parameters = [os.path.join(config, 'ekf.yaml')]
        if validation_inputs:
            ekf_parameters.append({'odom0': '/validation/wheel', 'imu0': '/validation/imu'})
        actions.extend([
            bridge('sensor_bridge', f'{variant}_sensor_bridge.yaml' if cad else 'sensor_bridge.yaml'),
            Node(
                package='robot_localization', executable='ekf_node', name='ekf_filter_node',
                parameters=ekf_parameters, output='screen',
            ),
        ])
        if evaluation:
            actions.append(bridge('evaluation_bridge', 'reference_bridge.yaml'))
        if option('rviz') == 'true':
            actions.append(Node(
                package='rviz2', executable='rviz2', name='rviz2',
                arguments=['-d', os.path.join(simulation_share, 'rviz', 'sensor_fusion.rviz')],
                parameters=[{'use_sim_time': True}], output='screen',
            ))
    return actions


def generate_launch_description():
    def boolean(name, default, description):
        return DeclareLaunchArgument(name, default_value=default, choices=['true', 'false'],
                                     description=description)

    return LaunchDescription([
        DeclareLaunchArgument(
            'spawn_z', default_value='0.178',
            description='Initial base_link height above the floor in meters.',
        ),
        DeclareLaunchArgument('world_file', default_value='',
                              description='Optional absolute SDF path with world smartdrive_world.'),
        DeclareLaunchArgument('robot_variant', default_value='legacy', choices=['legacy', 'revf1', 'revf2']),
        DeclareLaunchArgument('gui_render_engine', default_value='ogre2',
                              choices=['ogre2', 'ogre'],
                              description='Gazebo GUI renderer; ogre can help on WSLg D3D12.'),
        boolean('headless', 'false', 'Run Gazebo without the graphical client.'),
        boolean('sensor_fusion', 'false', 'Enable the SmartDrive sensor world and EKF.'),
        boolean('headless_rendering', 'true', 'Use offscreen EGL for the Gazebo sensor server.'),
        boolean('rviz', 'false', 'Start the sensor-fusion RViz view.'),
        boolean('evaluation', 'false', 'Bridge model-pose odometry for evaluation only.'),
        boolean('validation_inputs', 'false', 'Route EKF inputs through the validation tool.'),
        DeclareLaunchArgument('gyro_stddev', default_value='0.01', description='IMU noise in rad/s.'),
        DeclareLaunchArgument('gyro_bias', default_value='0.0', description='Z gyro offset in rad/s.'),
        DeclareLaunchArgument('left_wheel_slip', default_value='0.0',
                              description='Longitudinal WheelSlip compliance on the left wheel.'),
        OpaqueFunction(function=simulation_nodes),
    ])
