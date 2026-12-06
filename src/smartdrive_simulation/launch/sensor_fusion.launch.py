"""Start SmartDrive with simulated LiDAR, IMU and fused odometry."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description():
    """Enable sensor fusion on the shared simulation launch."""
    source = os.path.join(
        get_package_share_directory('smartdrive_simulation'), 'launch', 'simulation.launch.py',
    )
    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(source),
            launch_arguments={'sensor_fusion': 'true'}.items(),
        ),
    ])
