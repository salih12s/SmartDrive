"""Sample the RevF1 Gazebo sensor bridges and validate CAD-linked frames/FOV."""
import json
import math
import sys
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image, Imu, LaserScan


class SensorCheck(Node):
    def __init__(self):
        super().__init__('revf1_sensor_check')
        self.scan = self.image = self.imu = self.info = None
        self.create_subscription(LaserScan, '/scan', lambda m: setattr(self, 'scan', m), qos_profile_sensor_data)
        self.create_subscription(Image, '/camera/image_raw', lambda m: setattr(self, 'image', m), qos_profile_sensor_data)
        self.create_subscription(CameraInfo, '/camera/camera_info', lambda m: setattr(self, 'info', m), qos_profile_sensor_data)
        self.create_subscription(Imu, '/imu/data', lambda m: setattr(self, 'imu', m), qos_profile_sensor_data)


def main():
    output = Path(sys.argv[1]); output.mkdir(parents=True, exist_ok=True)
    rclpy.init(); node = SensorCheck(); report = {}
    try:
        end = time.monotonic()+60
        while time.monotonic() < end and not (node.scan and node.image and node.imu and node.info):
            rclpy.spin_once(node, timeout_sec=.2)
        scan, image, imu, info = node.scan, node.image, node.imu, node.info
        report = {
            'scan_frame': scan.header.frame_id if scan else None,
            'scan_fov_deg': math.degrees(scan.angle_max-scan.angle_min) if scan else None,
            'scan_samples': len(scan.ranges) if scan else None,
            'scan_range_m': [scan.range_min, scan.range_max] if scan else None,
            'camera_frame': image.header.frame_id if image else None,
            'camera_resolution': [image.width,image.height] if image else None,
            'camera_hfov_deg': math.degrees(2*math.atan(info.width/(2*info.k[0]))) if info and info.k[0] else None,
            'camera_info_frame': info.header.frame_id if info else None,
            'imu_frame': imu.header.frame_id if imu else None,
        }
        report['passed'] = bool(scan and image and imu and info and
                                abs(report['scan_fov_deg']-270)<.2 and
                                report['scan_samples']==1081 and
                                report['camera_resolution']==[640,400] and
                                abs(report['camera_hfov_deg']-69)<1 and
                                report['scan_frame']=='laser_link' and
                                report['camera_frame']=='camera_optical_frame' and
                                report['camera_info_frame']=='camera_optical_frame' and
                                report['imu_frame']=='imu_link')
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'; report['passed'] = False
    finally:
        node.destroy_node(); rclpy.try_shutdown()
        (output/'sensors.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
