"""Run mapping or saved-map navigation in the SmartDrive factory."""

import math
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterFile
from nav2_common.launch import RewrittenYaml
import yaml


NAV_NODES = (
    ('nav2_map_server', 'map_server'),
    ('nav2_amcl', 'amcl'),
    ('nav2_collision_monitor', 'collision_monitor'),
    ('nav2_controller', 'controller_server'),
    ('nav2_planner', 'planner_server'),
    ('nav2_behaviors', 'behavior_server'),
    ('nav2_bt_navigator', 'bt_navigator'),
)


def footprint_parameters(path):
    """Load a convex outline in base_link coordinates."""
    spec = yaml.safe_load(path.read_text())
    points = [(float(x), float(y)) for x, y in spec['footprint']]
    padding = float(spec['footprint_padding'])
    if len(points) < 3 or not math.isfinite(padding) or padding < 0:
        raise ValueError('Footprint needs at least three points and nonnegative padding.')
    if not all(math.isfinite(x) and math.isfinite(y) for x, y in points):
        raise ValueError('Footprint points must be finite.')
    # For a convex ordered polygon, all other vertices and the origin must
    # lie strictly on the same side of each oriented edge.
    signs = set()
    for i, (ax, ay) in enumerate(points):
        bx, by = points[(i + 1) % len(points)]
        others = [(0.0, 0.0)] + [p for j, p in enumerate(points)
                                 if j not in (i, (i + 1) % len(points))]
        for x, y in others:
            cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
            if abs(cross) < 1e-9:
                raise ValueError('Footprint edges must enclose base_link and form a convex polygon.')
            signs.add(cross > 0)
    if len(signs) != 1:
        raise ValueError('Footprint must be convex and ordered around base_link.')
    return {'footprint': str([list(p) for p in points]), 'footprint_padding': padding}


def factory(context, share):
    def option(name):
        return LaunchConfiguration(name).perform(context)

    def include(package, filename, **arguments):
        source = Path(get_package_share_directory(package)) / 'launch' / filename
        return IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(source)), launch_arguments=arguments.items(),
        )

    hardware = option('backend') == 'stm32'
    sim_time = not hardware

    def manager(group, names):
        return Node(
            package='nav2_lifecycle_manager', executable='lifecycle_manager',
            name=f'lifecycle_manager_{group}', output='screen',
            parameters=[{'use_sim_time': sim_time, 'autostart': True, 'node_names': names}],
        )

    mapping = option('mode') == 'mapping'
    revf1 = option('robot_variant') == 'revf1'
    scan = option('scan_topic')
    if hardware:
        if not revf1:
            raise ValueError('The STM32 backend requires robot_variant:=revf1.')
        actions = [
            include('smartdrive_control', 'hardware.launch.py',
                    serial_port=option('serial_port'),
                    left_encoder_sign=option('left_encoder_sign'),
                    right_encoder_sign=option('right_encoder_sign'),
                    left_command_sign=option('left_command_sign'),
                    right_command_sign=option('right_command_sign')),
            Node(package='robot_localization', executable='ekf_node',
                 name='ekf_filter_node', output='screen',
                 parameters=[str(Path(get_package_share_directory('smartdrive_simulation')) /
                                 'config' / 'ekf.yaml'), {'use_sim_time': False,
                                                        'imu0': option('imu_topic')}]),
        ]
    else:
        actions = [
            include('smartdrive_simulation', 'simulation.launch.py', sensor_fusion='true',
                    headless=option('headless'), evaluation=option('evaluation'), rviz='false',
                    robot_variant=option('robot_variant'),
                    gui_render_engine=option('gui_render_engine'),
                    world_file=str(share / 'worlds' / 'smartdrive_factory.sdf')),
        ]
    if mapping:
        actions += [
            Node(
                package='slam_toolbox', executable='async_slam_toolbox_node',
                name='slam_toolbox', output='screen',
                parameters=[str(share / 'config' / 'slam.yaml'),
                            {'scan_topic': scan, 'use_lifecycle_manager': True,
                             'use_sim_time': sim_time}],
            ),
            manager('localization', ['slam_toolbox']),
        ]
    else:
        map_path = Path(option('map')).expanduser()
        if not map_path.is_file():
            raise ValueError('Navigation requires map:=/absolute/path/to/factory.yaml.')
        footprint_path = (Path(option('footprint_file')).expanduser()
                          if option('footprint_file') else
                          share / 'config' / ('revf1_footprint.yaml' if revf1 else 'footprint.yaml'))
        footprint = footprint_parameters(footprint_path)
        initial = {axis: float(option(f'initial_{axis}')) for axis in ('x', 'y', 'yaw')}
        if not all(map(math.isfinite, initial.values())):
            raise ValueError('Initial pose values must be finite.')
        overrides = {
            'map_server': {'yaml_filename': str(map_path.resolve())},
            'amcl': {'scan_topic': scan, 'set_initial_pose': option('auto_initial_pose') == 'true',
                     'initial_pose': {**initial, 'z': 0.0}},
            'bt_navigator': {'default_nav_to_pose_bt_xml': str(share / 'behavior_trees' / 'navigate.xml')},
            'collision_monitor': {'scan.topic': scan},
        }
        # The planner and controller instantiate the namespaced costmaps in
        # their own processes. All nodes receive the same rewritten YAML file.
        rewrites = {}
        for name in ('global_costmap', 'local_costmap'):
            prefix = f'{name}.{name}.ros__parameters'
            for param, value in {**footprint, 'obstacle_layer.scan.topic': scan,
                                 'use_sim_time': sim_time}.items():
                rewrites[f'{prefix}.{param}'] = str(value)
        params = ParameterFile(RewrittenYaml(
            source_file=str(share / 'config' / 'nav2.yaml'),
            param_rewrites=rewrites, convert_types=True,
        ))
        for package, name in NAV_NODES:
            remaps = [('cmd_vel', '/navigation/cmd_vel')] if name in (
                'controller_server', 'behavior_server',
            ) else []
            actions.append(Node(
                package=package, executable=name, name=name, output='screen',
                parameters=[params, {'use_sim_time': sim_time},
                            overrides.get(name, {})],
                remappings=remaps,
            ))
        actions += [
            manager('localization', ['map_server', 'amcl']),
            # Let Gazebo, EKF and AMCL establish TF before costmaps and the
            # collision monitor enter their lifecycle transitions.
            TimerAction(period=8.0, actions=[
                manager('navigation', [name for _, name in NAV_NODES[2:]]),
            ]),
        ]

    if option('evaluation') == 'true' and not hardware:
        actions.append(Node(
            package='ros_gz_bridge', executable='parameter_bridge', name='factory_contact_bridge',
            arguments=['/smartdrive/factory/contacts@ros_gz_interfaces/msg/Contacts[gz.msgs.Contacts'],
            remappings=[('/smartdrive/factory/contacts', '/navigation/contacts')],
            output='screen',
        ))
    if option('rviz') == 'true':
        actions.append(Node(
            package='rviz2', executable='rviz2', name='rviz2', output='screen',
            arguments=['-d', str(share / 'rviz' /
                                 ('revf1_factory.rviz' if revf1 else 'factory.rviz'))],
            parameters=[{'use_sim_time': sim_time}],
        ))
    return actions


def generate_launch_description():
    share = Path(get_package_share_directory('smartdrive_navigation'))

    def boolean(name, value):
        return DeclareLaunchArgument(name, default_value=value, choices=['true', 'false'])

    return LaunchDescription([
        DeclareLaunchArgument('mode', default_value='mapping', choices=['mapping', 'navigation']),
        DeclareLaunchArgument('map', default_value=str(share / 'maps' / 'factory.yaml')),
        DeclareLaunchArgument('footprint_file', default_value=''),
        DeclareLaunchArgument('robot_variant', default_value='legacy', choices=['legacy', 'revf1']),
        DeclareLaunchArgument('backend', default_value='gazebo', choices=['gazebo', 'stm32']),
        DeclareLaunchArgument('serial_port', default_value='/dev/ttyACM0'),
        DeclareLaunchArgument('left_encoder_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('right_encoder_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('left_command_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('right_command_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('imu_topic', default_value='/imu/data'),
        DeclareLaunchArgument('gui_render_engine', default_value='ogre2', choices=['ogre2', 'ogre']),
        DeclareLaunchArgument('scan_topic', default_value='/scan'),
        DeclareLaunchArgument('initial_x', default_value='0.0'),
        DeclareLaunchArgument('initial_y', default_value='0.0'),
        DeclareLaunchArgument('initial_yaw', default_value='0.0'),
        boolean('auto_initial_pose', 'true'),
        boolean('headless', 'true'),
        boolean('rviz', 'false'),
        boolean('evaluation', 'false'),
        OpaqueFunction(function=factory, args=[share]),
    ])
