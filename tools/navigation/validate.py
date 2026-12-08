"""Exercise the real Gazebo/ROS graph and write per-phase JSON and motion CSV."""
import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import subprocess
from time import monotonic

from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TwistStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry, Path as NavPath
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from rcl_interfaces.srv import GetParameters
from ros_gz_interfaces.msg import Contacts
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer, TransformException, TransformListener
import yaml


def yaw(quaternion):
    return math.atan2(2 * (quaternion.w * quaternion.z + quaternion.x * quaternion.y),
                      1 - 2 * (quaternion.y**2 + quaternion.z**2))


def angle(value):
    return math.atan2(math.sin(value), math.cos(value))


def position(pose):
    return (pose.position.x, pose.position.y, yaw(pose.orientation))


class Validator(Node):
    def __init__(self, mode, report, writer):
        super().__init__('navigation_validator', parameter_overrides=[
            rclpy.parameter.Parameter('use_sim_time', value=True),
        ])
        self.mode = mode
        self.report = report
        self.writer = writer
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self)
        self.odom = self.truth = self.amcl = self.grid = self.costmap = None
        self.transforms = defaultdict(list)
        self.ekf_samples = {}
        self.last_scan = None
        self.forward_scan = True
        self.command = None
        self.max_v = self.max_w = 0.0
        self.paths = []
        self.contacts = set()
        self.contact_messages = 0
        self.phase = 'startup'
        self.relay = self.create_publisher(LaserScan, '/navigation/test_scan', qos_profile_sensor_data)
        self.manual = self.create_publisher(TwistStamped, '/cmd_vel', 10) if mode == 'mapping' else None
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, '/odometry/filtered', self.on_odom, 10)
        self.create_subscription(Odometry, '/ground_truth/odometry', self.on_truth, 10)
        self.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', self.on_amcl, 10)
        self.create_subscription(OccupancyGrid, '/map', self.on_grid,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.create_subscription(TFMessage, '/tf', self.on_tf, 100)
        self.create_subscription(OccupancyGrid, '/global_costmap/costmap', self.on_costmap, 10)
        self.create_subscription(NavPath, '/plan', self.on_path, 10)
        if mode == 'navigation':
            self.create_subscription(TwistStamped, '/cmd_vel', self.on_command, 10)
        self.create_subscription(TwistStamped, '/drive/cmd_vel_out', self.on_limited, 10)
        self.create_subscription(Contacts, '/navigation/contacts', self.on_contacts, qos_profile_sensor_data)
        self.nav = ActionClient(self, NavigateToPose, '/navigate_to_pose')

    @property
    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def on_scan(self, msg):
        self.last_scan = msg
        if self.mode == 'navigation' and self.forward_scan:
            self.relay.publish(msg)

    def on_odom(self, msg):
        self.odom = msg
        self.ekf_samples[self.stamp(msg.header)] = position(msg.pose.pose)

    @staticmethod
    def stamp(header):
        return header.stamp.sec, header.stamp.nanosec

    def on_truth(self, msg):
        self.truth = msg
        self.writer.writerow([self.phase, self.now, *position(msg.pose.pose),
                              msg.twist.twist.linear.x, msg.twist.twist.angular.z])

    def on_amcl(self, msg):
        self.amcl = msg

    def on_grid(self, msg):
        self.grid = msg

    def on_tf(self, msg):
        for transform in msg.transforms:
            pair = (transform.header.frame_id, transform.child_frame_id)
            if pair in (('map', 'odom'), ('odom', 'base_link')):
                offset = transform.transform.translation
                self.transforms[pair].append((self.stamp(transform.header),
                                              (offset.x, offset.y, yaw(transform.transform.rotation))))

    def on_costmap(self, msg):
        self.costmap = msg

    def cell_cost(self, x, y):
        if self.costmap is None:
            return -1
        info = self.costmap.info
        cx = math.floor((x - info.origin.position.x) / info.resolution)
        cy = math.floor((y - info.origin.position.y) / info.resolution)
        if 0 <= cx < info.width and 0 <= cy < info.height:
            return self.costmap.data[cy * info.width + cx]
        return -1

    def bool_param(self, node, parameter):
        client = self.create_client(GetParameters, f'/{node}/get_parameters')
        self.until(client.service_is_ready, f'{node} parameter service missing', wall=10)
        request = GetParameters.Request(names=[parameter])
        future = client.call_async(request)
        self.until(future.done, f'{node} parameter request timed out', wall=10)
        value = future.result().values[0]
        self.destroy_client(client)
        return value.type == 1 and value.bool_value

    def verify_tf_sources(self):
        publishers = {info.node_name for info in self.get_publishers_info_by_topic('/tf')}
        map_owner, other = ('slam_toolbox', 'amcl') if self.mode == 'mapping' else ('amcl', 'slam_toolbox')
        wheel_tf = self.bool_param('drive', 'enable_odom_tf')
        edge = self.transforms[('odom', 'base_link')]
        # ROS callbacks can observe a TF before the matching odometry sample.
        # Evaluate the common interior stamp interval after both have arrived.
        low, high = min(self.ekf_samples), max(self.ekf_samples)
        candidates = [(stamp, pose) for stamp, pose in edge if low < stamp < high]
        matched = sum(stamp in self.ekf_samples and
                      math.dist(pose, self.ekf_samples[stamp]) < 1e-6
                      for stamp, pose in candidates)
        no_duplicates = len({stamp for stamp, _ in candidates}) == len(candidates)
        self.check('tf_ownership_and_ekf_pose', map_owner in publishers and other not in publishers and
                   'ekf_filter_node' in publishers and not wheel_tf and
                   bool(self.transforms[('map', 'odom')]) and no_duplicates and
                   len(candidates) > 25 and matched >= 0.98 * len(candidates),
                   map_owner=map_owner, tf_publishers=sorted(publishers), wheel_tf_enabled=wheel_tf,
                   ekf_matches=matched, odom_transforms=len(candidates), no_duplicates=no_duplicates)

    def on_path(self, msg):
        self.paths.append([(p.pose.position.x, p.pose.position.y) for p in msg.poses])

    def on_command(self, msg):
        self.command = msg

    def on_limited(self, msg):
        self.max_v = max(self.max_v, abs(msg.twist.linear.x))
        self.max_w = max(self.max_w, abs(msg.twist.angular.z))

    def on_contacts(self, msg):
        self.contact_messages += 1
        for contact in msg.contacts:
            names = (contact.collision1.name, contact.collision2.name)
            if any('smartdrive::' in name for name in names):
                self.contacts.add(tuple(sorted(names)))

    def check(self, name, passed, **details):
        result = 'PASS' if passed else 'FAIL'
        self.report['checks'][name] = {'result': result, **details}
        print(f'{result} {name} {details}', flush=True)

    def until(self, condition, label, wall=90.0):
        end = monotonic() + wall
        while monotonic() < end:
            if condition():
                return
            rclpy.spin_once(self, timeout_sec=0.05)
        raise TimeoutError(label)

    def sim_wait(self, seconds):
        end = self.now + seconds
        self.until(lambda: self.now >= end, 'simulation clock did not advance', wall=40)

    def lookup(self, target, source):
        try:
            return self.tf.lookup_transform(target, source, Time()).transform
        except TransformException:
            return None

    def ready(self):
        self.until(lambda: self.now > 0 and self.odom and self.truth and self.last_scan,
                   'Gazebo clock, EKF, ground truth or scan missing')
        self.until(lambda: self.grid and self.lookup('map', 'odom') and
                   self.lookup('odom', 'base_link') and self.lookup('map', 'base_link'),
                   'map, map→odom or odom→base_link missing', wall=80)
        transform = self.lookup('map', 'base_link')
        xy = (transform.translation.x, transform.translation.y)
        truth = position(self.truth.pose.pose)
        self.check('startup_tf_chain', self.grid.header.frame_id == 'map',
                   simulated_s=round(self.now, 3), map_pose=xy, truth_pose=truth)

    def active(self, name):
        client = self.create_client(GetState, f'/{name}/get_state')
        self.until(client.service_is_ready, f'{name} lifecycle service missing')
        for _ in range(45):
            future = client.call_async(GetState.Request())
            self.until(future.done, f'{name} lifecycle state was not returned')
            if future.result().current_state.label == 'active':
                self.destroy_client(client)
                return
            self.sim_wait(0.25)
        raise RuntimeError(f'{name} did not activate')

    def publish(self, linear=0.0, angular=0.0):
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'
        msg.twist.linear.x, msg.twist.angular.z = linear, angular
        self.manual.publish(msg)

    def drive_to(self, target):
        start = self.now
        while self.now - start < 40:
            x, y, heading = position(self.odom.pose.pose)
            dx, dy = target[0] - x, target[1] - y
            distance = math.hypot(dx, dy)
            if distance < 0.10:
                self.publish()
                return
            error = angle(math.atan2(dy, dx) - heading)
            v = min(0.43, distance * 1.8) if abs(error) < 0.30 else 0.0
            self.publish(v, max(-0.85, min(0.85, 2.0 * error)))
            self.sim_wait(0.10)
        self.publish()
        raise RuntimeError(f'mapping waypoint did not complete: {target}, at {(x, y)}')

    def mapping(self, output):
        self.ready()
        self.active('slam_toolbox')
        self.phase = 'mapping'
        route = [(0., -2.), (3.6, -2.), (3.6, 2.7), (-2.80, 2.7),
                 (-1.55, 1.95), (-1.55, -1.9), (-3.55, -1.9),
                 (-3.55, 0.7), (-3.45, -1.90), (0., -1.9), (0., 0.)]
        history = []
        for target in route:
            self.drive_to(target)
            history.append(position(self.truth.pose.pose))
            print(f'mapping waypoint {target}: {history[-1]}', flush=True)
        self.sim_wait(2.0)
        occupied = sum(value >= 65 for value in self.grid.data)
        free = sum(value == 0 for value in self.grid.data)
        self.check('mapped_factory', occupied >= 150 and free >= 4000,
                   occupied=occupied, free=free, route=history)
        self.verify_tf_sources()
        path = output / 'factory'
        subprocess.run(['ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', str(path),
                        '--ros-args', '-p', 'use_sim_time:=true',
                        '-p', 'map_subscribe_transient_local:=true',
                        '-p', 'save_map_timeout:=8.0'], check=True, timeout=35)
        info = yaml.safe_load(path.with_suffix('.yaml').read_text())
        image = path.parent / info['image']
        self.check('saved_map', image.is_file() and abs(info['resolution'] - 0.05) < 1e-5,
                   image=image.name, origin=info['origin'], resolution=info['resolution'])


    def start_goal(self, target):
        goal = NavigateToPose.Goal()
        goal.pose = PoseStamped()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = target[:2]
        goal.pose.pose.orientation.z = math.sin(target[2] / 2)
        goal.pose.pose.orientation.w = math.cos(target[2] / 2)
        start = self.now
        accepted = self.nav.send_goal_async(goal)
        self.until(accepted.done, 'goal acknowledgement missing')
        handle = accepted.result()
        if not handle.accepted:
            raise RuntimeError(f'goal rejected: {target}')
        return handle, handle.get_result_async(), start

    def finish_goal(self, mission, target, expected):
        _, future, start = mission
        self.until(future.done, f'{self.phase} navigation task timed out', wall=150)
        result = future.result()
        pose = position(self.truth.pose.pose)
        error_m = math.dist(pose[:2], target[:2])
        yaw_error = abs(angle(pose[2] - target[2]))
        map_pose = self.lookup('map', 'base_link')
        localization_error = math.dist(
            (map_pose.translation.x, map_pose.translation.y), pose[:2],
        ) if map_pose else None
        passed = result.status == expected
        if expected == GoalStatus.STATUS_SUCCEEDED:
            passed = passed and error_m <= 0.35 and yaw_error <= 0.35
        self.check(self.phase, passed, status=result.status, nav2_error=result.result.error_code,
                   sim_duration_s=round(self.now - start, 3), target=target, truth=pose,
                   goal_error_m=round(error_m, 4), goal_yaw_error_rad=round(yaw_error, 4),
                   localization_error_m=localization_error)

    def stop_speed(self):
        twist = self.truth.twist.twist
        return abs(twist.linear.x) < 0.025 and abs(twist.angular.z) < 0.07

    def close_velocity(self, start, label):
        self.until(self.stop_speed, f'{label} did not stop', wall=25.0)
        return round(self.now - start, 3)

    def spawn_box(self, name, x, y, size):
        width, depth = size
        xml = f"""<sdf version="1.9"><model name="{name}"><static>true</static>
          <pose>{x} {y} 0.43 0 0 0</pose><link name="body">
          <collision name="collision"><geometry><box><size>{width} {depth} 0.86</size>
          </box></geometry></collision>
          <visual name="visual"><geometry><box><size>{width} {depth} 0.86</size>
          </box></geometry></visual>
          <sensor name="contact" type="contact"><always_on>true</always_on>
            <contact><collision>collision</collision><topic>/smartdrive/factory/contacts</topic></contact>
          </sensor></link></model></sdf>"""
        result = subprocess.run([
            'gz', 'service', '-s', '/world/smartdrive_world/create',
            '--reqtype', 'gz.msgs.EntityFactory', '--reptype', 'gz.msgs.Boolean',
            '--timeout', '6000', '--req', 'sdf: ' + json.dumps(xml),
        ], check=True, capture_output=True, text=True, timeout=12)
        if 'data: true' not in result.stdout:
            raise RuntimeError(f'Gazebo obstacle insertion failed: {result.stdout} {result.stderr}')

    def navigation(self, _output):
        self.ready()
        for name in ('map_server', 'amcl', 'planner_server', 'controller_server',
                     'collision_monitor', 'bt_navigator'):
            self.active(name)
        self.until(self.nav.server_is_ready, 'NavigateToPose action missing')
        self.until(lambda: self.amcl is not None, 'AMCL pose missing')
        initial = position(self.amcl.pose.pose)
        truth = position(self.truth.pose.pose)
        error = math.dist(initial[:2], truth[:2])
        headings = abs(angle(initial[2] - truth[2]))
        self.check('amcl_initial_pose', error < 0.20 and headings < 0.20,
                   estimate=initial, truth=truth, error_m=error, heading_error_rad=headings)

        self.phase = 'nominal_goal'
        target = (-2.65, -1.65, 0.0)
        self.finish_goal(self.start_goal(target), target, GoalStatus.STATUS_SUCCEEDED)

        self.phase = 'replanned_goal'
        self.paths.clear()
        target = (3.15, -1.65, 0.0)
        mission = self.start_goal(target)
        self.until(lambda: self.paths and len(self.paths[0]) > 15, 'initial path missing')
        # Place the box on the active route, ahead of the current robot.
        start_xy = position(self.truth.pose.pose)[:2]
        baseline = self.paths[0]
        box_xy = min(baseline, key=lambda p: abs(math.dist(p, start_xy) - 2.25))
        self.spawn_box('inserted_pallet', *box_xy, (0.60, 0.82))
        before = len(self.paths)

        # Lidar marks the visible faces of the box, not its unobserved interior.
        def obstacle_cost():
            return max(self.cell_cost(box_xy[0] + ix * 0.05, box_xy[1] + iy * 0.05)
                       for ix in range(-8, 9) for iy in range(-10, 11))

        def detours():
            return [min(math.dist(point, box_xy) for point in path)
                    for path in self.paths[before:] if path and
                    path[0][0] < box_xy[0] - 0.30 < box_xy[0] + 0.30 < path[-1][0]]

        self.until(lambda: mission[1].done() or
                   (obstacle_cost() >= 99 and max(detours(), default=0.0) >= 0.48),
                   'no route cleared the inserted obstacle', wall=90.0)
        cost, clearance = obstacle_cost(), max(detours(), default=0.0)
        self.check('obstacle_detected_and_route_changed', cost >= 99 and clearance >= 0.48,
                   inserted_xy=box_xy, global_cost=cost, initial_clearance_m=0.0,
                   new_path_clearance_m=clearance, new_plans=len(self.paths) - before)
        self.finish_goal(mission, target, GoalStatus.STATUS_SUCCEEDED)

        self.phase = 'unreachable_goal'
        target = (0.95, 0.75, 0.0)
        self.finish_goal(self.start_goal(target), target, GoalStatus.STATUS_ABORTED)

        self.phase = 'cancelled_goal'
        target = (3.60, 2.55, math.pi / 2)
        mission = self.start_goal(target)
        self.until(lambda: mission[1].done() or abs(self.truth.twist.twist.linear.x) > 0.16,
                   'robot did not move before cancellation')
        moving = not mission[1].done() and abs(self.truth.twist.twist.linear.x) > 0.16
        cancel_start = self.now
        cancel = mission[0].cancel_goal_async()
        self.until(cancel.done, 'cancel response missing')
        self.check('cancel_accepted', moving and bool(cancel.result().goals_canceling), moving_before_cancel=moving)
        self.finish_goal(mission, target, GoalStatus.STATUS_CANCELED)
        stopped = self.close_velocity(cancel_start, 'cancelled goal')
        self.check('cancel_stops', stopped <= 1.5, stop_delay_sim_s=stopped)

        self.phase = 'scan_dropout_goal'
        mission = self.start_goal(target)
        self.until(lambda: mission[1].done() or abs(self.truth.twist.twist.linear.x) > 0.16,
                   'robot did not move before scan interruption')
        moving = not mission[1].done() and abs(self.truth.twist.twist.linear.x) > 0.16
        outage_start = self.now
        self.forward_scan = False
        stopped = self.close_velocity(outage_start, 'scan interruption')
        self.sim_wait(max(0.0, 2.0 - (self.now - outage_start)))
        source_still_live = self.now - (
            self.last_scan.header.stamp.sec + self.last_scan.header.stamp.nanosec / 1e9
        ) < 0.3
        command_stopped = self.command is not None and abs(self.command.twist.linear.x) < 0.01
        self.check('scan_dropout_stops', moving and stopped <= 1.6 and self.stop_speed() and
                   source_still_live and command_stopped,
                   stop_delay_sim_s=stopped, sim_outage_s=self.now - outage_start, moving_before_outage=moving)
        self.forward_scan = True
        self.finish_goal(mission, target, GoalStatus.STATUS_SUCCEEDED)

        info = self.get_topic_names_and_types()
        command_types = dict(info).get('/cmd_vel', [])
        self.check('stamped_velocity_and_limits',
                   command_types == ['geometry_msgs/msg/TwistStamped'] and
                   0.15 < self.max_v <= 0.501 and 0.15 < self.max_w <= 1.001,
                   types=command_types, max_linear_m_s=self.max_v, max_angular_rad_s=self.max_w)
        self.verify_tf_sources()
        self.check('no_factory_collisions', not self.contacts, contacts=sorted(self.contacts),
                   contact_messages=self.contact_messages)

        # Positive control for the contact subscription, after all mission metrics.
        self.phase = 'collision_probe'
        x, y, heading = position(self.truth.pose.pose)
        self.spawn_box('contact_probe', x + 0.29 * math.cos(heading),
                       y + 0.29 * math.sin(heading), (0.18, 0.18))
        self.until(lambda: any('contact_probe' in name for pair in self.contacts for name in pair),
                   'Gazebo contact probe did not reach the ROS verifier', wall=15)
        self.check('contact_instrumentation', True, contacts=sorted(self.contacts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['mapping', 'navigation'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    required = {
        'mapping': {'startup_tf_chain', 'mapped_factory',
                    'tf_ownership_and_ekf_pose', 'saved_map'},
        'navigation': {'startup_tf_chain', 'amcl_initial_pose', 'nominal_goal',
                       'obstacle_detected_and_route_changed', 'replanned_goal',
                       'unreachable_goal', 'cancel_accepted', 'cancelled_goal',
                       'cancel_stops', 'scan_dropout_stops', 'scan_dropout_goal',
                       'stamped_velocity_and_limits', 'tf_ownership_and_ekf_pose',
                       'no_factory_collisions', 'contact_instrumentation'},
    }[args.mode]
    report = {'mode': args.mode, 'checks': {}, 'required_checks': sorted(required)}
    rclpy.init()
    with (args.output / f'{args.mode}.motion.csv').open('w', newline='') as stream:
        motion = csv.writer(stream)
        motion.writerow(['phase', 'sim_s', 'x_m', 'y_m', 'yaw_rad', 'vx_m_s', 'wz_rad_s'])
        node = Validator(args.mode, report, motion)
        try:
            getattr(node, args.mode)(args.output)
        except Exception as error:
            report['error'] = f'{type(error).__name__}: {error}'
            print(report['error'], flush=True)
        finally:
            node.destroy_node()
            rclpy.try_shutdown()
            report['passed'] = ('error' not in report and
                                set(report['checks']) == required and
                                all(result['result'] == 'PASS'
                                    for result in report['checks'].values()))
            (args.output / f'{args.mode}.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
