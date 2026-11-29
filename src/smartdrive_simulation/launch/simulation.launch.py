import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    simulation_share = get_package_share_directory('smartdrive_simulation')
    description_share = get_package_share_directory('smartdrive_description')
    ros_gz_share = get_package_share_directory('ros_gz_sim')

    world_file = os.path.join(simulation_share, 'worlds', 'smartdrive_test.sdf')
    xacro_file = os.path.join(description_share, 'urdf', 'smartdrive.urdf.xacro')

    robot_description = ParameterValue(
        Command([
            FindExecutable(name='xacro'),
            ' ',
            xacro_file,
        ]),
        value_type=str,
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_share, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': ['-r ', world_file]}.items(),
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

    clock_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='gazebo_clock_bridge',
        output='screen',
        arguments=['/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock'],
    )

    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_smartdrive',
        output='screen',
        arguments=[
            '-world', 'smartdrive_world',
            '-topic', 'robot_description',
            '-name', 'smartdrive',
            '-x', '0.0',
            '-y', '0.0',
            '-z', LaunchConfiguration('spawn_z'),
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'spawn_z',
            default_value='0.178',
            description='Initial base_link height above the floor in meters.',
        ),
        gazebo,
        robot_state_publisher,
        clock_bridge,
        # Give Gazebo time to advertise its create service and robot_state_publisher time to publish.
        TimerAction(period=3.0, actions=[spawn_robot]),
    ])
