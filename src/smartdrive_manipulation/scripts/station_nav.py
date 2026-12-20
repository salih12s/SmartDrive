"""Isolated Nav2 NavFn + regulated pure pursuit for the short V2 approach."""
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

from action_msgs.msg import GoalStatus
from ament_index_python.packages import get_package_prefix, get_package_share_path
from geometry_msgs.msg import TransformStamped, TwistStamped
from lifecycle_msgs.msg import Transition
from lifecycle_msgs.srv import ChangeState
from nav2_msgs.action import ComputePathToPose, FollowPath
from nav_msgs.msg import OccupancyGrid, Odometry
import rclpy
from rclpy.action import ActionClient
from rclpy.qos import DurabilityPolicy, QoSProfile
from tf2_msgs.msg import TFMessage
import yaml

from docking import START_X, step


def station_map(out):
    # Rasterize the real obstacle at chassis height, in the odometry frame.
    obstacles = []
    for shape in ET.parse(out / 'scene.sdf').findall("world/model[@name='station']/link/collision"):
        if not shape.get('name').startswith('pedestal'):
            continue
        x, y, _ = map(float, shape.findtext('pose').split()[:3])
        dx, dy, _ = map(float, shape.findtext('geometry/box/size').split())
        obstacles.append((x, y, dx/2, dy/2))
    if not obstacles:
        raise ValueError('Missing station geometry')
    grid = OccupancyGrid()
    grid.header.frame_id = 'odom'
    grid.info.resolution = .02
    grid.info.width, grid.info.height = 270, 150
    origin = grid.info.origin
    origin.position.x, origin.position.y, origin.orientation.w = -2.5, -1.5, 1.
    grid.data = [
        100 if any(abs(origin.position.x + .02*(i+.5) - x) <= hx and
                   abs(origin.position.y + .02*(j+.5) - y) <= hy
                   for x, y, hx, hy in obstacles) else 0
        for j in range(grid.info.height) for i in range(grid.info.width)]
    return grid


def parameters(out, ns):
    config = get_package_share_path('smartdrive_navigation') / 'config'
    v1 = yaml.safe_load((config / 'nav2.yaml').read_text())
    footprint = yaml.safe_load((config / 'revf1_footprint.yaml').read_text())
    names = ('controller_server', 'planner_server', 'global_costmap', 'local_costmap')
    values = {k: v1[k] for k in names}
    controller = values['controller_server']['ros__parameters']
    controller.update(odom_topic=ns + '/odom', controller_frequency=20.)
    controller['goal_checker'].update(xy_goal_tolerance=.008, yaw_goal_tolerance=.008)
    controller['FollowPath'].update(desired_linear_vel=.3, min_approach_linear_velocity=.025,
                                    approach_velocity_scaling_dist=.4,
                                    rotate_to_heading_angular_vel=.22)
    values['planner_server']['ros__parameters']['GridBased']['tolerance'] = 0.
    for key in ('global_costmap', 'local_costmap'):
        cost = values[key][key]['ros__parameters']
        cost.pop('obstacle_layer')
        cost.update(global_frame='odom', rolling_window=False, resolution=.02,
                    footprint=str(footprint['footprint']), footprint_padding=footprint['footprint_padding'],
                    plugins=['static_layer', 'inflation_layer'],
                    static_layer={'plugin': 'nav2_costmap_2d::StaticLayer', 'map_topic': ns + '/map',
                                  'map_subscribe_transient_local': True})
        cost['inflation_layer'].update(inflation_radius=.49, cost_scaling_factor=5.)
    path = out / 'nav2.yaml'
    path.write_text(yaml.safe_dump({ns.lstrip('/'): values}, sort_keys=False))
    return path


def stop_server(proc):
    if proc.poll() is None:
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


class Approach:
    def __init__(self, stack, out, physics, start):
        self.out, self.physics = out, physics
        self.state = step(physics, 'brake')
        self.x, self.y, self.yaw = start
        self.linear, self.angular = 0., 0.
        self.suffix = '_b' if start[0] > -1 else ''
        self.cmd = None
        self.stale_stops = 0
        ns = f'/v2_dock_{os.getpid()}{self.suffix}'
        # No ROS velocity publisher is exposed to V1, its gateway or hardware.
        os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'LOCALHOST'
        os.environ['ROS_DOMAIN_ID'] = str(90 + os.getpid() % 10)
        rclpy.init(args=[])
        stack.callback(rclpy.try_shutdown)
        node = self.node = rclpy.create_node('station', namespace=ns)
        stack.callback(node.destroy_node)
        self.tf = node.create_publisher(TFMessage, 'tf', 10)
        self.odom = node.create_publisher(Odometry, 'odom', 10)
        node.create_subscription(TwistStamped, 'cmd_vel', self.command, 1)
        self.grid = station_map(out)
        self.grid.header.stamp = node.get_clock().now().to_msg()
        self.map_pub = node.create_publisher(OccupancyGrid, 'map', QoSProfile(
            depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.map_pub.publish(self.grid)
        params = parameters(out, ns)
        log = stack.enter_context((out / f'nav2{self.suffix}.log').open('w'))
        self.procs = []
        for package, name in [('nav2_planner', 'planner_server'), ('nav2_controller', 'controller_server')]:
            binary = Path(get_package_prefix(package)) / 'lib' / package / name
            proc = subprocess.Popen([binary, '--ros-args', '--params-file', params, '-r', '__ns:=' + ns,
                                     '-r', '/tf:=' + ns + '/tf', '-r', '/tf_static:=' + ns + '/tf_static'],
                                    stdout=log, stderr=subprocess.STDOUT)
            stack.callback(stop_server, proc)
            self.procs.append(proc)
        self.deadline = time.monotonic() + 35
        for name in ('planner_server', 'controller_server'):
            client = node.create_client(ChangeState, name + '/change_state')
            self.wait(client.service_is_ready)
            for transition in (Transition.TRANSITION_CONFIGURE, Transition.TRANSITION_ACTIVATE):
                req = ChangeState.Request()
                req.transition.id = transition
                if not self.result(client.call_async(req)).success:
                    raise RuntimeError(f'Nav2 transition failed: {name} {transition}')
        self.compute = ActionClient(node, ComputePathToPose, 'compute_path_to_pose')
        self.follow = ActionClient(node, FollowPath, 'follow_path')
        self.wait(lambda: self.compute.server_is_ready() and self.follow.server_is_ready())

    def command(self, msg):
        self.cmd = (msg, time.monotonic())

    def velocity(self):
        if self.cmd is None:
            return 0., 0.
        msg, received = self.cmd
        stamp = rclpy.time.Time.from_msg(msg.header.stamp).nanoseconds
        age = (self.node.get_clock().now().nanoseconds - stamp) * 1e-9
        if 0 <= age <= .25 and time.monotonic() - received <= .25:
            return msg.twist.linear.x, msg.twist.angular.z
        # Drop the cached message, including readings from before a clock
        # correction. Only a new callback can resume the simulated drive.
        self.cmd = None
        self.stale_stops += 1
        return 0., 0.

    def publish(self):
        odom = Odometry()
        odom.header.stamp = self.node.get_clock().now().to_msg()
        odom.header.frame_id, odom.child_frame_id = 'odom', 'base_link'
        pose = odom.pose.pose
        pose.position.x, pose.position.y = self.x, self.y
        pose.orientation.z, pose.orientation.w = math.sin(self.yaw / 2), math.cos(self.yaw / 2)
        odom.twist.twist.linear.x = self.linear
        odom.twist.twist.angular.z = self.angular
        self.odom.publish(odom)
        tf = TransformStamped()
        tf.header, tf.child_frame_id = odom.header, odom.child_frame_id
        tf.transform.translation.x, tf.transform.translation.y = self.x, self.y
        tf.transform.rotation = pose.orientation
        self.tf.publish(TFMessage(transforms=[tf]))

    def wait(self, ready, drive=False):
        while not ready():
            if time.monotonic() > self.deadline or any(p.poll() is not None for p in self.procs):
                raise RuntimeError('Nav2 timeout or server exit. See nav2.log')
            self.publish()
            until = time.monotonic() + .02
            while (remaining := until - time.monotonic()) > 0:
                rclpy.spin_once(self.node, timeout_sec=remaining)
            if drive and not ready():
                current = step(self.physics, 'drive', *self.velocity())
                # Use wheel odometry only. The independent station check uses
                # the measured Gazebo pose after the Nav2 action finishes.
                dl = .08 * (current.left - self.state.left)
                dr = .08 * (current.right - self.state.right)
                distance, rotation = (dl + dr)/2, (dr - dl)/.52
                self.x += distance * math.cos(self.yaw + rotation/2)
                self.y += distance * math.sin(self.yaw + rotation/2)
                self.yaw += rotation
                self.linear, self.angular = distance/.02, rotation/.02
                self.state = current

    def result(self, future, drive=False):
        self.wait(future.done, drive)
        return future.result()

    def action(self, client, goal, drive=False):
        handle = self.result(client.send_goal_async(goal))
        if not handle.accepted:
            raise RuntimeError('Nav2 rejected goal')
        response = self.result(handle.get_result_async(), drive)
        if response.status != GoalStatus.STATUS_SUCCEEDED or response.result.error_code:
            raise RuntimeError(f'Nav2 error {response.result.error_code}: {response.result.error_msg}')
        return response.result

    def run(self, goal_x):
        target = ComputePathToPose.Goal()
        target.planner_id = 'GridBased'
        target.goal.header.frame_id = 'odom'
        target.goal.pose.position.x = goal_x
        target.goal.pose.orientation.w = 1.
        path = self.action(self.compute, target).path
        points = [[p.pose.position.x, p.pose.position.y] for p in path.poses]
        if len(points) < 2 or path.header.frame_id != 'odom':
            raise RuntimeError('empty or invalid Nav2 path')
        (self.out / f'approach{self.suffix}.json').write_text(json.dumps(points) + '\n')
        goal = FollowPath.Goal()
        goal.path, goal.controller_id = path, 'FollowPath'
        goal.goal_checker_id, goal.progress_checker_id = 'goal_checker', 'progress_checker'
        self.deadline = time.monotonic() + 45
        self.action(self.follow, goal, drive=True)
        return {'planner': 'Nav2 NavFn', 'controller': 'Nav2 Regulated Pure Pursuit',
                'path_points': len(points), 'goal_x_m': goal_x, 'nav2_succeeded': True,
                'wheel_odom': [self.x, self.y, self.yaw], 'stale_stop_samples': self.stale_stops}


def navigate(out, physics, goal_x, start=(START_X, 0., 0.)):
    with ExitStack() as stack:
        return Approach(stack, out, physics, start).run(goal_x)
