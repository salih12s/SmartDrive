import os
from shlex import quote

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler, Shutdown
from launch.conditions import UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    simulation_share = get_package_share_directory('smartdrive_simulation')
    control_share = get_package_share_directory('smartdrive_control')

    world_file = os.path.join(simulation_share, 'worlds', 'smartdrive_test.sdf')
    world_name = 'smartdrive_world'
    xacro_file = os.path.join(control_share, 'urdf', 'smartdrive_control.urdf.xacro')

    robot_description = ParameterValue(
        Command([
            FindExecutable(name='xacro'),
            ' ',
            quote(xacro_file),
        ]),
        value_type=str,
    )

    # Run both processes directly so launch can stop them before a restart.
    gazebo_server = ExecuteProcess(
        cmd=[FindExecutable(name='gz'), 'sim', '-r', '-s', world_file, '--force-version', '8'],
        name='gazebo_server',
        output='screen',
        on_exit=Shutdown(),
    )
    gazebo_gui = ExecuteProcess(
        cmd=[FindExecutable(name='gz'), 'sim', '-g', '--force-version', '8'],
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
            '-z', LaunchConfiguration('spawn_z'),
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
        get_package_share_directory('smartdrive_description'), 'config', 'wheel_geometry.yaml'
    )
    states = spawner('joint_state_broadcaster')
    drive = spawner('drive', [
        '--param-file', geometry_file,
        '--param-file', os.path.join(control_share, 'config', 'drive.yaml'),
        '--controller-ros-args', '-r ~/cmd_vel:=/cmd_vel -r ~/odom:=/odom',
    ])

    def after_success(process, next_actions):
        def on_exit(event, context):
            if context.is_shutdown:
                return []
            if event.returncode != 0:
                return [Shutdown(reason=f'{process.name} exited with {event.returncode}')]
            return next_actions
        return RegisterEventHandler(OnProcessExit(target_action=process, on_exit=on_exit))

    return LaunchDescription([
        DeclareLaunchArgument(
            'spawn_z',
            default_value='0.178',
            description='Initial base_link height above the floor in meters.',
        ),
        DeclareLaunchArgument(
            'headless', default_value='false', choices=['true', 'false'],
            description='Run Gazebo without its graphical client.',
        ),
        after_success(spawn_robot, [states]),
        after_success(states, [drive]),
        after_success(drive, []),
        gazebo_server,
        gazebo_gui,
        robot_state_publisher,
        clock_bridge,
        spawn_robot,
    ])
