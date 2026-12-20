"""Isolated, simulation-clocked V1 localization and Nav2 for the V2 chassis."""
import math
import os
from pathlib import Path
import subprocess
import time

from ament_index_python.packages import get_package_prefix, get_package_share_path
from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped, TwistStamped
from gz.msgs10.imu_pb2 import IMU as GzImu
from gz.msgs10.laserscan_pb2 import LaserScan as GzScan
from gz.transport13 import Node as Transport
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState
from nav2_msgs.action import ComputePathToPose, FollowPath
from nav_msgs.msg import OccupancyGrid, Odometry
import numpy as np
import rclpy
from rclpy.action import ActionClient
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu, LaserScan
from tf2_ros import StaticTransformBroadcaster
import yaml

import docking
from station_nav import Approach, stop_server


def factory_map(obstacles):
    grid = OccupancyGrid()
    grid.header.frame_id = 'map'
    grid.info.resolution = .025
    grid.info.width, grid.info.height = 400, 320
    origin = grid.info.origin
    origin.position.x, origin.position.y, origin.orientation.w = -5., -4., 1.
    y, x = np.ogrid[:320, :400]
    cells = np.zeros((320, 400), np.int8)
    for u, v, w, h in obstacles:
        cells[(abs((x+.5)*.025-5-u) <= w/2) & (abs((y+.5)*.025-4-v) <= h/2)] = 100
    grid.data = cells.flatten().tolist()
    return grid


def parameters(out, ns):
    config = get_package_share_path('smartdrive_navigation') / 'config'
    v1 = yaml.safe_load((config/'nav2.yaml').read_text())
    footprint = yaml.safe_load((config/'revf1_footprint.yaml').read_text())
    names = ('amcl', 'controller_server', 'planner_server', 'global_costmap', 'local_costmap')
    values = {k: v1[k] for k in names}
    ekf = get_package_share_path('smartdrive_simulation') / 'config/ekf.yaml'
    values.update(yaml.safe_load(ekf.read_text()))
    values['ekf_filter_node']['ros__parameters'].update(odom0=ns+'/odometry/wheel', imu0=ns+'/imu/data')
    amcl = values['amcl']['ros__parameters']
    amcl.update(use_sim_time=True, scan_topic=ns+'/scan', map_topic=ns+'/map',
                update_min_d=.025, update_min_a=.025, alpha1=.004, alpha2=.004,
                alpha3=.004, alpha4=.004, sigma_hit=.045, max_beams=180, z_hit=.9, z_rand=.1)
    controller = values['controller_server']['ros__parameters']
    controller.update(use_sim_time=True, failure_tolerance=4., odom_topic=ns+'/odometry/filtered')
    controller['goal_checker'].update(xy_goal_tolerance=.04, yaw_goal_tolerance=.035)
    controller['FollowPath'].update(desired_linear_vel=.34, min_approach_linear_velocity=.055,
                                    approach_velocity_scaling_dist=.45,
                                    rotate_to_heading_angular_vel=.65)
    planner = values['planner_server']['ros__parameters']
    planner.update(use_sim_time=True)
    planner['GridBased']['tolerance'] = 0.
    for key in ('global_costmap', 'local_costmap'):
        cost = values[key][key]['ros__parameters']
        cost.update(use_sim_time=True, resolution=.025, footprint=str(footprint['footprint']),
                    footprint_padding=footprint['footprint_padding'])
        cost['obstacle_layer']['scan']['topic'] = ns+'/scan'
        if 'static_layer' in cost:
            cost['static_layer']['map_topic'] = ns+'/map'
    path = out/'nav2.yaml'
    path.write_text(yaml.safe_dump({ns.lstrip('/'): values}, sort_keys=False))
    return path


def forward_clearance(scan):
    """Range from base origin to the third closest return in the forward corridor."""
    r = np.array(scan.ranges)
    angle = scan.angle_min + scan.angle_increment*np.arange(len(r))
    valid = (r >= scan.range_min) & (r <= scan.range_max) & (abs(angle) < math.pi/2)
    r, angle = r[valid], angle[valid]
    x = .211 + r*np.cos(angle)
    x = x[np.abs(r*np.sin(angle)) <= .32]
    return float(np.partition(x, 2)[2]) if len(x) >= 3 else math.inf


def stamp(msg):
    return msg.header.stamp.sec*1_000_000_000 + msg.header.stamp.nsec


class FactoryNav(Approach):
    """Keep the same EKF, AMCL particle cloud and costmaps for the whole shift."""

    def __init__(self, stack, out, physics, start, obstacles):
        self.physics, self.out = physics, out
        self.cmd = self.scan = self.gyro = self.filtered = self.localized = None
        self.scan_ns = self.gyro_ns = self.stale_stops = 0
        self.counts = {'lidar': 0, 'imu': 0, 'ekf': 0, 'amcl': 0}
        self.procs = []
        self.holds = []
        self.clearance = math.inf
        self.deadline = time.monotonic()+60
        os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
        os.environ['ROS_DOMAIN_ID'] = str(100+os.getpid() % 10)
        ns = f'/factory_{os.getpid()}'
        rclpy.init(args=[])
        stack.callback(rclpy.try_shutdown)
        node = self.node = rclpy.create_node('shift', namespace=ns,
            cli_args=['--ros-args', '-r', '/clock:='+ns+'/clock', '-r', '/tf_static:='+ns+'/tf_static'],
            parameter_overrides=[Parameter('use_sim_time', value=True)])
        stack.callback(node.destroy_node)
        self.clock = node.create_publisher(Clock, 'clock', 10)
        self.wheels = node.create_publisher(Odometry, 'odometry/wheel', 10)
        self.laser = node.create_publisher(LaserScan, 'scan', 5)
        self.imu = node.create_publisher(Imu, 'imu/data', 10)
        node.create_subscription(TwistStamped, 'cmd_vel', self.command, 1)
        node.create_subscription(Odometry, 'odometry/filtered', self.odometry, 5)
        node.create_subscription(PoseWithCovarianceStamped, 'amcl_pose', self.localization, 5)
        self.map_pub = node.create_publisher(OccupancyGrid, 'map', QoSProfile(
            depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.map_pub.publish(factory_map(obstacles))
        self.static = StaticTransformBroadcaster(node)
        laser = TransformStamped()
        laser.header.frame_id, laser.child_frame_id = 'base_link', 'laser_link'
        laser.transform.translation.x, laser.transform.translation.z = .211, .305
        laser.transform.rotation.w = 1.
        self.static.sendTransform(laser)
        self.transport = Transport()
        for cls, topic, attr in ((GzScan, '/smartdrive/sim/scan', 'scan'),
                                 (GzImu, '/smartdrive/sim/imu', 'gyro')):
            self.transport.subscribe(cls, topic, lambda msg, key=attr: setattr(self, key, msg))
            stack.callback(self.transport.unsubscribe, topic)
        self.state = docking.step(physics, 'brake')
        params = parameters(out, ns)
        log = stack.enter_context((out/'nav2.log').open('w'))
        servers = [('robot_localization', 'ekf_node', 'ekf_filter_node'),
                   ('nav2_amcl', 'amcl', 'amcl'), ('nav2_planner', 'planner_server', 'planner_server'),
                   ('nav2_controller', 'controller_server', 'controller_server')]
        for package, binary, name in servers:
            exe = Path(get_package_prefix(package))/'lib'/package/binary
            proc = subprocess.Popen([exe, '--ros-args', '--params-file', params, '-r', '__ns:='+ns,
                                     '-r', '__node:='+name, '-r', '/clock:='+ns+'/clock',
                                     '-r', '/tf:='+ns+'/tf', '-r', '/tf_static:='+ns+'/tf_static'],
                                    stdout=log, stderr=subprocess.STDOUT)
            stack.callback(stop_server, proc)
            self.procs.append(proc)
        self.wait(lambda: self.filtered and self.scan_ns and self.gyro_ns)
        for _, _, name in servers[1:]:
            client = node.create_client(ChangeState, name+'/change_state')
            self.wait(client.service_is_ready)
            for transition in (Transition.TRANSITION_CONFIGURE, Transition.TRANSITION_ACTIVATE):
                req = ChangeState.Request()
                req.transition.id = transition
                if not self.result(client.call_async(req)).success:
                    raise RuntimeError(f'Nav2 transition failed: {name} {transition}')
            if name == 'amcl':
                self.initial = node.create_publisher(PoseWithCovarianceStamped, 'initialpose', 1)
                self.wait(lambda: self.initial.get_subscription_count() > 0)
                self.seed(*start, 0.)
        self.compute = ActionClient(node, ComputePathToPose, 'compute_path_to_pose')
        self.follow = ActionClient(node, FollowPath, 'follow_path')
        self.wait(lambda: self.compute.server_is_ready() and self.follow.server_is_ready())

    def seed(self, x, y, yaw):
        """Anchor the particle cloud at a known start or a verified optical stop."""
        initial = PoseWithCovarianceStamped()
        initial.header.frame_id = 'map'
        pose = initial.pose.pose
        pose.position.x, pose.position.y = x, y
        pose.orientation.z, pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
        for i in (0, 7, 35):
            initial.pose.covariance[i] = .005**2
        self.deadline = time.monotonic()+15
        count = self.counts['amcl']
        # Discovery may report a subscriber before AMCL accepts its first message.
        while self.counts['amcl'] == count:
            self.initial.publish(initial)
            retry = self.state.tick + 500
            self.wait(lambda: self.counts['amcl'] > count or self.state.tick >= retry)

    def odometry(self, msg):
        self.filtered = msg
        self.counts['ekf'] += 1

    def localization(self, msg):
        self.localized = msg
        self.counts['amcl'] += 1

    def fresh(self):
        now = self.state.tick*1e6
        return (self.filtered is not None and 0 <= now-Time.from_msg(self.filtered.header.stamp).nanoseconds <= 200e6
                and 0 <= now-self.scan_ns <= 350e6 and 0 <= now-self.gyro_ns <= 160e6)

    def tick(self, v=0., w=0.):
        previous = self.state
        if (v or w) and not self.fresh():
            v = w = 0.
            self.stale_stops += 1
        if v > 0 and self.clearance < .40+.95*v:
            if not self.holds or previous.tick-self.holds[-1]['end_ms'] > 200:
                self.holds.append({'start_ms': int(previous.tick), 'range_m': self.clearance})
            self.holds[-1]['end_ms'] = int(previous.tick)+20
            # Block translation. Nav2 checks the swept footprint for rotation
            # so it can finish turning away from a nearby station support.
            v = 0.
            if abs(w) < .25:
                w = 0.
        state = self.state = docking.step(self.physics, 'drive' if v or w else 'brake', v, w)
        now = Time(nanoseconds=int(state.tick)*1_000_000).to_msg()
        self.clock.publish(Clock(clock=now))
        dl, dr = .08*(state.left-previous.left), .08*(state.right-previous.right)
        dt = (state.tick-previous.tick)*.001
        if hasattr(self, 'observe'):
            self.observe(state, dt)
        wheels = Odometry()
        wheels.header.stamp = now
        wheels.header.frame_id, wheels.child_frame_id = 'odom', 'base_link'
        wheels.twist.twist.linear.x = (dl+dr)/2/dt
        wheels.twist.twist.angular.z = (dr-dl)/.52/dt
        wheels.twist.covariance[0] = wheels.twist.covariance[7] = .0001
        wheels.twist.covariance[35] = .0025
        self.wheels.publish(wheels)
        gyro, scan = self.gyro, self.scan
        if gyro and stamp(gyro) > self.gyro_ns:
            self.gyro_ns = stamp(gyro)
            imu = Imu()
            imu.header.stamp = Time(nanoseconds=self.gyro_ns).to_msg()
            imu.header.frame_id = 'base_link'
            imu.angular_velocity.z = gyro.angular_velocity.z
            imu.angular_velocity_covariance[8] = .0001
            imu.orientation_covariance[0] = imu.linear_acceleration_covariance[0] = -1.
            self.imu.publish(imu)
            self.counts['imu'] += 1
        if scan and stamp(scan) > self.scan_ns:
            self.scan_ns = stamp(scan)
            laser = LaserScan()
            laser.header.stamp = Time(nanoseconds=self.scan_ns).to_msg()
            laser.header.frame_id = 'laser_link'
            laser.angle_min, laser.angle_max = scan.angle_min, scan.angle_max
            laser.angle_increment, laser.scan_time = scan.angle_step, .1
            laser.range_min, laser.range_max = scan.range_min, scan.range_max
            laser.ranges = list(scan.ranges)
            self.clearance = forward_clearance(laser)
            self.laser.publish(laser)
            self.counts['lidar'] += 1
        for _ in range(6):
            rclpy.spin_once(self.node, timeout_sec=.0003)
        return state

    def brake(self):
        return self.tick()

    def wait(self, ready, drive=False):
        while not ready():
            if time.monotonic() > self.deadline or any(p.poll() is not None for p in self.procs):
                raise RuntimeError(f'Nav2 timeout or server exit {self.counts}. See nav2.log')
            if drive:
                v, w = self.velocity()
                scale = max(1., (abs(v)+.26*abs(w))/.58, abs(w)/.8)
                self.tick(v/scale, w/scale)
            else:
                self.brake()

    def go(self, x, y, yaw=0.):
        self.deadline = time.monotonic()+100
        self.wait(self.fresh)
        # The arm runs synchronously while parked. Refill the transform buffer
        # after that interval before asking Nav2 for another trajectory.
        for _ in range(40):
            self.brake()
        target = ComputePathToPose.Goal()
        target.planner_id = 'GridBased'
        target.goal.header.frame_id = 'map'
        pose = target.goal.pose
        pose.position.x, pose.position.y = x, y
        pose.orientation.z, pose.orientation.w = math.sin(yaw/2), math.cos(yaw/2)
        path = self.action(self.compute, target).path
        if len(path.poses) < 2 or path.header.frame_id != 'map':
            raise RuntimeError('invalid Nav2 path')
        goal = FollowPath.Goal()
        goal.path, goal.controller_id = path, 'FollowPath'
        goal.goal_checker_id, goal.progress_checker_id = 'goal_checker', 'progress_checker'
        self.cmd = None
        self.action(self.follow, goal, drive=True)
        self.brake()
        return [[p.pose.position.x, p.pose.position.y] for p in path.poses]
