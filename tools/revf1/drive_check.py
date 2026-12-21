"""Real Gazebo RevF1/RevF2 basic-motion, odometry and four-contact check."""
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
    def __init__(self, variant):
        super().__init__(f'{variant}_drive_check', parameter_overrides=[Parameter(
            'use_sim_time', Parameter.Type.BOOL, True)])
        self.truth = self.ekf = self.joints = None
        self.wheel_odom = None
        self.create_subscription(Odometry, '/odometry/wheel', self.on_wheel, 10)
        wheels = (('front_left', 'front_right', 'rear_left', 'rear_right')
                  if variant == 'revf2' else ('left', 'right', 'front', 'rear'))
        self.contact_count = dict.fromkeys(wheels, 0)
        self.contact_messages = {side: 0 for side in self.contact_count}
        self.contact_pairs = {side: [] for side in self.contact_count}
        self.samples = []
        self.create_subscription(Odometry, '/ground_truth/odometry', self.on_truth, 20)
        self.create_subscription(Odometry, '/odometry/filtered', self.on_ekf, 20)
        self.create_subscription(JointState, '/joint_states', self.on_joints, 20)
        for side in self.contact_count:
            self.create_subscription(Contacts, f'/{variant}/{side}_contact',
                                     lambda msg, side=side: self.on_contact(msg, side), 10)
        self.pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)

    def on_truth(self, msg):
        self.truth = msg
        self.samples.append([self.sim_time(), *pose(msg)])

    def on_wheel(self, msg): self.wheel_odom = msg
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
        # Publish at 50 Hz of simulated time. Contact callbacks can otherwise
        # flood the controller with thousands of copies of a stale command.
        msg = TwistStamped()
        msg.twist.linear.x = float(v)
        msg.twist.angular.z = float(w)
        end = self.sim_time() + duration
        while self.sim_time() < end:
            msg.header.stamp = self.get_clock().now().to_msg()
            self.pub.publish(msg)
            next_sample = min(end, self.sim_time() + .02)
            self.wait(lambda: self.sim_time() >= next_sample, seconds=10)
        stop = TwistStamped()
        stop.header.stamp = self.get_clock().now().to_msg()
        self.pub.publish(stop)


def main():
    output = Path(sys.argv[1]); output.mkdir(parents=True, exist_ok=True)
    variant = sys.argv[2] if len(sys.argv) > 2 else 'revf1'
    rclpy.init()
    node = Check(variant)
    report = {'variant': variant, 'checks': {}}
    try:
        node.wait(lambda: node.truth and node.ekf and node.joints and node.wheel_odom
                    and node.pub.get_subscription_count() and node.sim_time() > 0.5)
        node.command(0, 0, 1.0)
        if variant == 'revf2':
            # Rack A starts at x=0.740 m. Back into the open aisle before
            # starting the 0.5 m forward run with the 0.483 m front overhang.
            node.command(-.25, 0, 3.0)
            node.command(0, 0, 1.0)
        initial = pose(node.truth)
        node.command(.25, 0, 2.0)
        if variant == 'revf2':
            forward_joints = dict(zip(node.joints.name, node.joints.velocity))
            node.command(0, 0, .8)
        forward = pose(node.truth)
        node.command(-.25, 0, 2.0)
        if variant == 'revf2':
            node.command(0, 0, .8)
        reverse = pose(node.truth)
        node.command(0, .7, 2.0)
        if variant == 'revf2':
            turn_joints = dict(zip(node.joints.name, node.joints.velocity))
            node.command(0, 0, .8)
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
        if variant == 'revf2':
            metrics.update(poses=dict(initial=initial, forward=forward, reverse=reverse,
                                      turned=turned, final=final, estimate=estimate),
                           forward_rad_s=forward_joints, turn_rad_s=turn_joints)
            checks['forward'] = .45 < forward[0] - initial[0] < .55
            checks['reverse'] = metrics['return_error_m'] < .05
            checks['four_driven_wheels'] = all(
                forward_joints[f'{side}_wheel_joint'] > 0 and
                turn_joints[f'{side}_wheel_joint'] * (-1 if 'left' in side else 1) > 0
                for side in node.contact_count)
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
