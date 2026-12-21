from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import Command, FindExecutable, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def display_nodes(context):
    description_share = get_package_share_directory('smartdrive_description')
    variant = LaunchConfiguration('robot_variant').perform(context)
    cad = variant != 'legacy'
    xacro_file = [description_share, 'urdf',
                  f'smartdrive_{variant}.urdf.xacro' if cad else 'smartdrive.urdf.xacro']
    rviz_file = [description_share, 'rviz', 'revf1.rviz' if cad else 'smartdrive.rviz']

    robot_description = ParameterValue(
        Command([
            FindExecutable(name='xacro'),
            ' ',
            PathJoinSubstitution(xacro_file),
        ]),
        value_type=str,
    )

    use_sim_time = LaunchConfiguration('use_sim_time')
    start_robot_state_publisher = LaunchConfiguration('start_robot_state_publisher')
    return [
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            condition=IfCondition(start_robot_state_publisher),
            parameters=[{
                'robot_description': robot_description,
                'use_sim_time': use_sim_time,
            }],
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
            name='joint_state_publisher_gui',
            condition=IfCondition(start_robot_state_publisher),
            output='screen',
            parameters=[{'use_sim_time': use_sim_time}],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', PathJoinSubstitution(rviz_file)],
            parameters=[{'use_sim_time': use_sim_time}],
        ),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('robot_variant', default_value='revf2',
                              choices=['legacy', 'revf1', 'revf2']),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use Gazebo simulation time when the simulator is running.',
        ),
        DeclareLaunchArgument(
            'start_robot_state_publisher',
            default_value='true',
            description='Start a robot_state_publisher when one is not already running.',
        ),
        OpaqueFunction(function=display_nodes),
    ])
