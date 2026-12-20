"""Read-only ROS 2 mirror. Timestamps for link freshness use wall time even with paused /clock."""

import argparse
import json
import math
from pathlib import Path
import time

import rclpy
from rclpy.signals import SignalHandlerOptions
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan, Imu


class Mirror(Node):
    def __init__(self, profile, out):
        super().__init__('smartdrive_twin', enable_rosout=False)
        self.profile = profile
        self.data = {}
        self.updated = {}
        self.out = out
        self.frames = (out / 'frames.jsonl').open('w')
        self.history = []
        self.last_stamp = None
        gazebo = profile == 'gazebo'
        topic = '/odometry/filtered' if gazebo else '/odometry/wheel'
        self.create_subscription(Odometry, topic, self.pose, qos_profile_sensor_data)
        if gazebo:
            self.create_subscription(LaserScan, '/scan', self.scan, qos_profile_sensor_data)
            self.create_subscription(
                Imu,
                '/imu/data',
                lambda m: self.put('gyro', round(m.angular_velocity.z, 4)),
                qos_profile_sensor_data,
            )
        else:
            self.create_subscription(DiagnosticArray, '/diagnostics', self.diagnostics, 10)
        self.create_timer(0.2, self.capture)

    def put(self, key, value):
        try:
            json.dumps(value, allow_nan=False)
        except ValueError:
            return
        self.updated[key] = time.monotonic()
        self.data[key] = value

    def pose(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        v = msg.twist.twist
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if self.last_stamp is not None and stamp < self.last_stamp:
            self.history.clear()
            self.updated.clear()
        self.last_stamp = stamp
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.z * q.z + q.y * q.y))
        self.put('pose', [round(a, 4) for a in (p.x, p.y, yaw, v.linear.x, v.angular.z)])

    def scan(self, msg):
        stride = max(1, math.ceil(len(msg.ranges) / 180))
        points = []
        for i in range(0, len(msg.ranges), stride):
            r = msg.ranges[i]
            if math.isfinite(r) and msg.range_min <= r <= msg.range_max:
                a = msg.angle_min + i * msg.angle_increment
                points.append([round(r * math.cos(a), 3), round(r * math.sin(a), 3)])
        if points:
            self.put('scan', points)

    def diagnostics(self, msg):
        for item in msg.status:
            if item.name == 'smartdrive/stm32':
                values = {v.key: v.value for v in item.values}
                self.put('motor', dict(state=item.message, **values))

    def capture(self):
        now = time.monotonic()
        frame = {k: self.data[k] for k, t in self.updated.items() if now - t < (2.5 if k == 'motor' else 1.0)}
        if 'pose' not in frame:
            return
        xy = frame['pose'][:2]
        if not self.history or math.dist(self.history[-1], xy) > 0.04:
            self.history.append(xy)
            self.history = self.history[-200:]
        frame.update(source=self.profile, at=time.time(), stamp=self.last_stamp)
        self.frames.write(json.dumps(frame, separators=(',', ':'), allow_nan=False) + '\n')
        self.frames.flush()
        tmp = self.out / 'latest.tmp'
        tmp.write_text(json.dumps(dict(**frame, path=self.history), allow_nan=False))
        tmp.replace(self.out / 'latest.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=('gazebo', 'stm32-pty'))
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = Mirror(args.profile, args.out)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.frames.close()
        node.destroy_node()
        rclpy.try_shutdown()
