"""Start the physical STM32 backend without Gazebo or simulated sensors."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    control = Path(get_package_share_directory('smartdrive_control'))
    description = Path(get_package_share_directory('smartdrive_description'))
    model = control / 'urdf' / 'smartdrive_revf1_hardware.urdf.xacro'
    robot_description = ParameterValue(Command([
        FindExecutable(name='xacro'), ' ', str(model),
        ' serial_port:=', LaunchConfiguration('serial_port'),
        ' left_encoder_sign:=', LaunchConfiguration('left_encoder_sign'),
        ' right_encoder_sign:=', LaunchConfiguration('right_encoder_sign'),
        ' left_command_sign:=', LaunchConfiguration('left_command_sign'),
        ' right_command_sign:=', LaunchConfiguration('right_command_sign'),
    ]), value_type=str)
    return LaunchDescription([
        DeclareLaunchArgument('serial_port', default_value='/dev/ttyACM0'),
        DeclareLaunchArgument('left_encoder_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('right_encoder_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('left_command_sign', default_value='1', choices=['1', '-1']),
        DeclareLaunchArgument('right_command_sign', default_value='1', choices=['1', '-1']),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             name='robot_state_publisher', output='screen',
             parameters=[{'robot_description': robot_description, 'use_sim_time': False}]),
        Node(package='controller_manager', executable='ros2_control_node',
             name='controller_manager', output='screen',
             parameters=[str(control / 'config' / 'controllers_hardware.yaml')],
             remappings=[('~/robot_description', '/robot_description')]),
        Node(package='controller_manager', executable='spawner', output='screen',
             arguments=['joint_state_broadcaster', '--controller-manager-timeout', '60']),
        Node(package='controller_manager', executable='spawner', output='screen',
             arguments=['drive', '--controller-manager-timeout', '60',
                        '--param-file', str(description / 'config' / 'revf1_wheel_geometry.yaml'),
                        '--param-file', str(control / 'config' / 'drive.yaml'),
                        '--param-file', str(control / 'config' / 'revf1_drive.yaml'),
                        '--param-file', str(control / 'config' / 'drive_hardware.yaml'),
                        '--controller-ros-args',
                        '-r ~/cmd_vel:=/cmd_vel -r ~/odom:=/odometry/wheel']),
    ])
