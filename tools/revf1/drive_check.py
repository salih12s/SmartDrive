"""Real Gazebo RevF1 basic-motion, odometry and four-contact check."""
import json
import math
import sys
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from ros_gz_interfaces.msg import Contacts
from sensor_msgs.msg import JointState


def pose(msg):
    p = msg.pose.pose.position
    q = msg.pose.pose.orientation
    yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
    return [p.x, p.y, yaw]


def delta(a, b):
    return (b-a+math.pi)%(2*math.pi)-math.pi


class Check(Node):
    def __init__(self):
        super().__init__('revf1_drive_check', parameter_overrides=[Parameter(
            'use_sim_time', Parameter.Type.BOOL, True)])
        self.truth = self.ekf = self.joints = None
        self.contact_count = {side: 0 for side in ('left', 'right', 'front', 'rear')}
        self.contact_messages = {side: 0 for side in self.contact_count}
        self.contact_pairs = {side: [] for side in self.contact_count}
        self.samples = []
        self.create_subscription(Odometry, '/ground_truth/odometry', self.on_truth, 20)
        self.create_subscription(Odometry, '/odometry/filtered', self.on_ekf, 20)
        self.create_subscription(JointState, '/joint_states', self.on_joints, 20)
        for side in self.contact_count:
            self.create_subscription(Contacts, f'/revf1/{side}_contact',
                                     lambda msg, side=side: self.on_contact(msg, side), 10)
        self.pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)

    def on_truth(self, msg):
        self.truth = msg
        self.samples.append([self.sim_time(), *pose(msg)])

    def on_ekf(self, msg): self.ekf = msg
    def on_joints(self, msg): self.joints = msg
    def on_contact(self, msg, side):
        self.contact_messages[side] += 1
        for c in msg.contacts[:3]:
            pair = [c.collision1.name, c.collision2.name]
            if pair not in self.contact_pairs[side] and len(self.contact_pairs[side]) < 3:
                self.contact_pairs[side].append(pair)
        if any('ground_plane' in c.collision1.name or 'ground_plane' in c.collision2.name
               for c in msg.contacts):
            self.contact_count[side] += 1

    def sim_time(self):
        return self.get_clock().now().nanoseconds/1e9

    def wait(self, predicate, seconds=90):
        start = time.monotonic()
        while time.monotonic()-start < seconds:
            rclpy.spin_once(self, timeout_sec=.05)
            if predicate(): return
        raise TimeoutError('Gazebo data not available')

    def command(self, v, w, duration):
        start = self.sim_time()
        while self.sim_time()-start < duration:
            msg = TwistStamped()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.twist.linear.x = float(v); msg.twist.angular.z = float(w)
            self.pub.publish(msg)
            rclpy.spin_once(self, timeout_sec=.02)
        for _ in range(20):
            msg = TwistStamped(); msg.header.stamp = self.get_clock().now().to_msg()
            self.pub.publish(msg); rclpy.spin_once(self, timeout_sec=.02)


def main():
    output = Path(sys.argv[1]); output.mkdir(parents=True, exist_ok=True)
    rclpy.init(); node = Check(); report = {'checks': {}}
    try:
        node.wait(lambda: node.truth and node.ekf and node.joints and node.sim_time() > 0.5)
        node.command(0, 0, 1.0)
        initial = pose(node.truth)
        node.command(.25, 0, 2.0)
        forward = pose(node.truth)
        node.command(-.25, 0, 2.0)
        reverse = pose(node.truth)
        node.command(0, .7, 2.0)
        turned = pose(node.truth)
        node.command(0, 0, 1.0)
        final = pose(node.truth); estimate = pose(node.ekf)
        metrics = {
            'forward_m': math.dist(initial[:2], forward[:2]),
            'return_error_m': math.dist(initial[:2], reverse[:2]),
            'turn_rad': abs(delta(reverse[2], turned[2])),
            'turn_translation_m': math.dist(reverse[:2], turned[:2]),
            'ekf_final_error_m': math.dist(final[:2], estimate[:2]),
            'ekf_final_yaw_error_rad': abs(delta(final[2], estimate[2])),
            'contact_messages_by_wheel': node.contact_count,
            'contact_topic_messages': node.contact_messages,
            'contact_pairs': node.contact_pairs,
        }
        checks = {
            'forward': metrics['forward_m'] > .25,
            'reverse': metrics['return_error_m'] < .25,
            'turn_in_place': metrics['turn_rad'] > .65 and metrics['turn_translation_m'] < .25,
            'ekf': metrics['ekf_final_error_m'] < .20 and metrics['ekf_final_yaw_error_rad'] < .20,
            'four_ground_contacts': all(v > 0 for v in node.contact_count.values()),
        }
        report.update(metrics=metrics, checks={k: 'PASS' if v else 'FAIL' for k,v in checks.items()},
                      passed=all(checks.values()))
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'; report['passed'] = False
    finally:
        node.destroy_node(); rclpy.shutdown()
        (output/'drive.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps(report, indent=2), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
