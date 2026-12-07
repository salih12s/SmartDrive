#!/usr/bin/env python3
"""Exercise the actual ros2_control STM32 plugin against the PTY emulator.

Start stm32_emulator.py and hardware.launch.py first. Uses ROS_DOMAIN_ID from
the environment, publishes fresh TwistStamped commands, and writes JSON proof.
"""

import argparse
import json
import socket
import time
from pathlib import Path

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from std_srvs.srv import Trigger


class Probe:
    def __init__(self, control):
        rclpy.init()
        self.node = rclpy.create_node('smartdrive_hardware_validation')
        self.control = str(control)
        self.publisher = self.node.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.node.create_subscription(DiagnosticArray, '/diagnostics', self.diag, 10)
        self.node.create_subscription(Odometry, '/odometry/wheel', self.odom, 10)
        self.node.create_subscription(JointState, '/joint_states', self.joints, 10)
        self.latest = None
        self.latest_odom = None
        self.latest_joints = None
        self.history = []

    def diag(self, message):
        for status in message.status:
            if status.name == 'smartdrive/stm32':
                level = status.level[0] if isinstance(status.level, bytes) else int(status.level)
                self.latest = {'state': status.message,
                               'level': level,
                               **{value.key: value.value for value in status.values}}
                self.history.append(self.latest.copy())

    def odom(self, message):
        self.latest_odom = message

    def joints(self, message):
        self.latest_joints = message

    def wait(self, predicate, seconds=6):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.05)
            if predicate(): return
        raise AssertionError(f'timeout; last diagnostic: {self.latest}')

    def state(self, expected, seconds=6):
        self.wait(lambda: self.latest and self.latest['state'] == expected, seconds)

    def service(self, name, success=True):
        client = self.node.create_client(Trigger, '/smartdrive/hardware/' + name)
        assert client.wait_for_service(timeout_sec=5), name
        future = client.call_async(Trigger.Request())
        self.wait(lambda: future.done(), 6)
        result = future.result()
        assert result.success == success, (name, result)
        return result.message

    def inject(self, command):
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as target:
            target.sendto(command.encode(), self.control)

    def publish(self, linear, angular, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            message = TwistStamped()
            message.header.stamp = self.node.get_clock().now().to_msg()
            message.header.frame_id = 'base_link'
            message.twist.linear.x = linear
            message.twist.angular.z = angular
            self.publisher.publish(message)
            rclpy.spin_once(self.node, timeout_sec=0.045)

    def number(self, key):
        assert self.latest, key
        return float(self.latest[key])

    def close(self):
        self.node.destroy_node()
        rclpy.shutdown()


def run(probe, results):
    probe.state('STANDBY')
    assert probe.number('firmware_faults') == 0
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['startup_standby'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}

    probe.service('enable')
    probe.state('ENABLED')
    before = probe.latest_odom.pose.pose.position.x if probe.latest_odom else 0.0
    probe.publish(0.25, 0.0, 2.0)
    assert probe.number('target_left_rpm') > 20 and probe.number('target_right_rpm') > 20
    assert probe.number('measured_left_rpm') > 15 and probe.number('measured_right_rpm') > 15
    assert probe.latest_odom and probe.latest_odom.pose.pose.position.x > before + 0.15
    assert probe.latest_joints and 'left_wheel_joint' in probe.latest_joints.name
    results['forward_feedback_odom'] = {'result': 'PASS', 'diagnostic': probe.latest.copy(),
        'wheel_odom_x_m': probe.latest_odom.pose.pose.position.x}

    probe.publish(-0.20, 0.0, 1.8)
    assert probe.number('target_left_rpm') < -15 and probe.number('target_right_rpm') < -15
    assert probe.number('measured_left_rpm') < -10 and probe.number('measured_right_rpm') < -10
    results['reverse_feedback'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}

    probe.publish(0.4, 0.9, 1.8)
    assert abs(probe.number('target_left_rpm')) <= 80
    assert abs(probe.number('target_right_rpm')) <= 80
    results['revf1_velocity_limits'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.publish(0.0, 0.0, 0.7)

    # A damaged status frame must be rejected. The host drops the session and
    # HELLO leaves the firmware disabled; there is no automatic re-arm.
    previous = probe.number('crc_errors')
    probe.inject('corrupt_next')
    probe.wait(lambda: probe.latest and probe.number('crc_errors') > previous, 5)
    probe.wait(lambda: probe.latest and probe.latest['state'] in ('STANDBY', 'FAULT'), 5)
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['crc_and_reconnect_safe_stop'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    if probe.latest['state'] == 'FAULT':
        probe.service('reset')
        probe.state('STOPPED')

    for injection, counter, name in (
        ('drop_next', 'disconnects', 'packet_loss'),
        ('wrong_sequence_next', 'sequence_errors', 'sequence_rejection')):
        previous = probe.number(counter)
        probe.inject(injection)
        probe.wait(lambda: probe.latest and probe.number(counter) > previous, 6)
        probe.wait(lambda: probe.latest and probe.latest['state'] in ('STANDBY', 'STOPPED', 'FAULT'), 5)
        results[name] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
        if probe.latest['state'] == 'FAULT':
            probe.service('reset')
            probe.state('STOPPED')

    probe.inject('invalid_speed_next')
    probe.state('FAULT', 5)
    assert probe.number('firmware_faults') == 0
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['invalid_speed_host_fault'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.service('reset')
    probe.state('STOPPED')

    probe.service('enable')
    probe.state('ENABLED')
    probe.inject('freeze_left')
    probe.publish(0.40, 0.0, 1.8)
    probe.state('FAULT', 5)
    assert int(probe.number('left_motor_faults')) & 64
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['encoder_stuck_or_stall'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.publish(0.0, 0.0, 0.7)
    probe.service('enable', success=False)
    probe.inject('restore')
    probe.service('reset')
    probe.state('STOPPED')
    assert probe.number('firmware_faults') == 0
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    probe.service('enable')
    probe.state('ENABLED')
    probe.publish(0.0, 0.0, 0.8)
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['reset_no_automatic_motion'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}

    probe.inject('jam_left')
    probe.publish(0.40, 0.0, 1.8)
    probe.state('FAULT', 5)
    assert int(probe.number('left_motor_faults')) & 64
    results['motor_jam_same_symptom'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.publish(0.0, 0.0, 0.7)
    probe.inject('restore')
    probe.service('reset')
    probe.state('STOPPED')
    probe.service('enable')
    probe.state('ENABLED')

    probe.inject('reverse_left')
    probe.publish(0.25, 0.0, 1.6)
    probe.state('FAULT', 5)
    assert int(probe.number('left_motor_faults')) & 128
    results['unexpected_direction'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.publish(0.0, 0.0, 0.7)
    probe.inject('restore')
    probe.service('reset')
    probe.state('STOPPED')
    probe.service('enable')
    probe.state('ENABLED')
    probe.publish(0.25, 0.0, 0.8)
    probe.inject('disconnect')
    probe.state('DISCONNECTED', 5)
    time.sleep(0.4)  # Let the emulated firmware's 300 ms link watchdog expire.
    probe.inject('reconnect')
    probe.state('FAULT', 7)
    assert int(probe.number('firmware_faults')) & 32
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['link_loss_latches_fault'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.service('reset')
    probe.state('STOPPED')
    probe.publish(0.0, 0.0, 0.7)
    assert probe.number('pwm1000_left') == probe.number('pwm1000_right') == 0
    results['link_recovery_no_motion'] = {'result': 'PASS', 'diagnostic': probe.latest.copy()}
    probe.service('disable')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control-socket', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {'category': 'PTY firmware emulator + live ROS 2 hardware plugin', 'checks': {}}
    probe = Probe(args.control_socket)
    try:
        run(probe, report['checks'])
        report['passed'] = True
    except Exception as error:
        report['passed'] = False
        report['error'] = str(error)
        if probe.latest: report['last_diagnostic'] = probe.latest
    finally:
        probe.publish(0.0, 0.0, 0.6)
        probe.close()
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
