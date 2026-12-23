"""ROS 2 Jazzy SLAM and Nav2 software-in-the-loop, on a private ROS domain."""

import ctypes
import json
import math
import os
import subprocess
import time
from contextlib import ExitStack

import numpy as np
import rclpy
import yaml
from ament_index_python.packages import get_package_prefix
from geometry_msgs.msg import PoseStamped, TransformStamped, TwistStamped
from nav2_msgs.action import ComputePathToPose, FollowPath
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.action import ActionClient
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster

from ..study import FAMILY, M01, ROOT, cycle

OUT = ROOT / "build/ssdrive_family/m06"
CONFIG = ROOT / "src/smartdrive_navigation/config"
SERVERS = [
    ("slam_toolbox", "async_slam_toolbox_node", "slam_toolbox"),
    ("nav2_planner", "planner_server", "planner_server"),
    ("nav2_controller", "controller_server", "controller_server"),
]


def parameters():
    cfg = yaml.safe_load((CONFIG / "nav2.yaml").read_text())
    cfg.update(yaml.safe_load((CONFIG / "slam.yaml").read_text()))
    cfg["slam_toolbox"]["ros__parameters"].update(
        use_sim_time=False,
        use_lifecycle_manager=True,
        minimum_time_interval=0.07,
        map_update_interval=0.5,
        transform_timeout=0.5,
    )
    a, b = [max(c, r) / 2000 for c, r in zip(M01["chassis_mm"][:2], FAMILY["M"]["carrier_mm"])]
    for k in ("local_costmap", "global_costmap"):
        cfg[k][k]["ros__parameters"].update(
            footprint=str([[a, b], [-a, b], [-a, -b], [a, -b]]),
            footprint_padding=0.03,
            initial_transform_timeout=20.0,
        )
    ctrl = cfg["controller_server"]["ros__parameters"]
    ctrl["goal_checker"].update(xy_goal_tolerance=0.03, yaw_goal_tolerance=0.04)
    ctrl["progress_checker"]["movement_time_allowance"] = 20.0
    ctrl["FollowPath"].update(desired_linear_vel=0.45, rotate_to_heading_angular_vel=0.5)
    cfg["lifecycle_manager"] = {
        "ros__parameters": {"autostart": True, "node_names": [s[2] for s in SERVERS]}
    }
    return cfg


def start(stack):
    OUT.mkdir(exist_ok=True, parents=True)
    params = OUT / "nav.yaml"
    params.write_text(yaml.safe_dump(parameters()))
    for pkg, exe, name in [
        *SERVERS,
        ("nav2_lifecycle_manager", "lifecycle_manager", "lifecycle_manager"),
    ]:
        log = stack.enter_context((OUT / f"{name}.log").open("w"))
        cmd = [
            f"{get_package_prefix(pkg)}/lib/{pkg}/{exe}",
            "--ros-args",
            "-r",
            f"__node:={name}",
            "--params-file",
            str(params),
        ]
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        stack.callback(stop, proc)


def stop(proc):
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


class Cell(Node):
    def __init__(self):
        super().__init__("m06_cell")
        self.pose = np.zeros(3)
        self.cmd = (0.0, 0.0)
        self.last = self.last_cmd = time.monotonic()
        self.angles = np.linspace(-math.pi, math.pi, 721)
        self.steps = []
        self.lib = ctypes.CDLL(str(OUT.parent / "m05/libm05.so"))
        self.supervisor = (ctypes.c_int32 * 7)()
        self.lift = 0
        self.request = 0
        self.mass = 0
        self.events = []
        self.stage = "mapping"
        self.seen = 0
        self.map = None
        self.tf = TransformBroadcaster(self)
        self.static = StaticTransformBroadcaster(self)
        sensor = TransformStamped()
        sensor.header.stamp = self.get_clock().now().to_msg()
        sensor.header.frame_id = "base_link"
        sensor.child_frame_id = "laser"
        sensor.transform.rotation.w = 1.0
        sensor.transform.translation.z = 0.16
        self.static.sendTransform(sensor)
        self.scan = self.create_publisher(LaserScan, "scan", 10)
        self.odom = self.create_publisher(Odometry, "odometry/filtered", 10)
        self.create_subscription(TwistStamped, "cmd_vel", self.velocity, 10)
        self.create_subscription(OccupancyGrid, "map", self.mapping, 10)
        self.plan = ActionClient(self, ComputePathToPose, "compute_path_to_pose")
        self.follow = ActionClient(self, FollowPath, "follow_path")
        self.create_timer(0.02, self.tick)

    def mapping(self, msg):
        self.map = msg
        self.seen += 1

    def velocity(self, msg):
        v, w = msg.twist.linear.x, msg.twist.angular.z
        ratio = max(1.0, abs(v) / 0.50, abs(w) / 0.8)
        self.cmd = (v / ratio, w / ratio)
        self.last_cmd = time.monotonic()

    def tick(self):
        now = time.monotonic()
        dt = min(0.08, now - self.last)
        self.last = now
        v, w = self.cmd if now - self.last_cmd < 0.25 else (0.0, 0.0)
        if not self.request:
            v, w = 0.0, 0.0
        else:
            flags = 1 | 2 | 4 | 8 | 64  # Synthetic link, scan, stop chain, rack and drive feedback.
            if self.request != 2:
                flags |= 16
                if v == w == 0:
                    flags |= 32
            if not self.lib.m_step(
                self.supervisor,
                self.request,
                flags,
                0,
                self.mass * 1000,
                self.lift,
                round(v * 1000),
                round(w * 1000),
            ):
                raise RuntimeError(
                    (
                        "M-05 inhibited the transfer",
                        self.stage,
                        self.request,
                        self.lift,
                        v,
                        w,
                        flags,
                    )
                )
            left, right = self.supervisor[2:4]
            v = (right + left) / 2000
            w = (right - left) / M01["track_mm"]
            self.lift = max(0, min(55000, self.lift + round(dt * 20000) * self.supervisor[6]))
        theta = self.pose[2] + w * dt / 2
        self.pose += dt * np.array([v * math.cos(theta), v * math.sin(theta), w])
        x, y, a = self.pose
        od = Odometry()
        od.header.stamp = self.get_clock().now().to_msg()
        od.header.frame_id = "odom"
        od.child_frame_id = "base_link"
        od.pose.pose.position.x = x
        od.pose.pose.position.y = y
        od.pose.pose.orientation.z = math.sin(a / 2)
        od.pose.pose.orientation.w = math.cos(a / 2)
        od.twist.twist.linear.x = v
        od.twist.twist.angular.z = w
        self.odom.publish(od)
        tf = TransformStamped()
        tf.header = od.header
        tf.child_frame_id = "base_link"
        tf.transform.translation.x = x
        tf.transform.translation.y = y
        tf.transform.rotation = od.pose.pose.orientation
        self.tf.sendTransform(tf)
        self.steps.append([self.stage, x, y, a, v, w, self.lift])
        if len(self.steps) % 4:
            return
        scan = LaserScan()
        scan.header.stamp = od.header.stamp
        scan.header.frame_id = "laser"
        scan.angle_min = -math.pi
        scan.angle_max = math.pi
        scan.angle_increment = math.pi / 360
        scan.range_min, scan.range_max = 0.12, 10.0
        # Synthetic perimeter returns in a 10 x 6 m empty cell.
        c, s = np.cos(a + self.angles), np.sin(a + self.angles)
        with np.errstate(divide="ignore"):
            scan.ranges = (
                np.minimum(np.where(c > 0, 8 - x, -2 - x) / c, np.where(s > 0, 3 - y, -3 - y) / s)
                .astype("f")
                .tolist()
            )
        self.scan.publish(scan)

    def wait(self, predicate, timeout):
        end = time.monotonic() + timeout
        while not predicate():
            rclpy.spin_once(self, timeout_sec=0.05)
            if time.monotonic() > end:
                raise TimeoutError((self.stage, self.pose, self.seen, self.cmd))

    def action(self, client, goal):
        future = client.send_goal_async(goal)
        self.wait(future.done, 5)
        handle = future.result()
        if not handle.accepted:
            raise RuntimeError("Goal rejected")
        future = handle.get_result_async()
        self.wait(future.done, 65)
        ans = future.result()
        if ans.status != 4:
            raise RuntimeError((self.stage, ans.status, ans.result, self.pose))
        return ans.result

    def travel(self, x, yaw):
        req = ComputePathToPose.Goal()
        req.goal = PoseStamped()
        req.goal.header.frame_id = "map"
        req.goal.pose.position.x = float(x)
        req.goal.pose.orientation.z = math.sin(yaw / 2)
        req.goal.pose.orientation.w = math.cos(yaw / 2)
        req.planner_id = "GridBased"
        path = self.action(self.plan, req).path
        print(self.stage, len(path.poses), flush=True)
        goal = FollowPath.Goal()
        goal.path = path
        goal.controller_id = "FollowPath"
        goal.goal_checker_id = "goal_checker"
        self.action(self.follow, goal)
        self.wait(lambda: time.monotonic() - self.last_cmd > 0.3, 3)
        print(self.pose, flush=True)
        err = math.hypot(self.pose[0] - x, self.pose[1])
        if err > 0.25:
            raise ValueError("Outside simulated station marker range")
        self.stage = "align"

        # Ideal local fiducial observation, independent of map drift.
        def aligned():
            dx, dy = x - self.pose[0], -self.pose[1]
            d = math.hypot(dx, dy)
            turn = math.remainder(
                (math.atan2(dy, dx) if d > 0.005 else yaw) - self.pose[2], math.tau
            )
            done = d <= 0.005 and abs(turn) < 0.005
            self.cmd = (
                min(0.12, 2 * d) if d > 0.005 and abs(turn) < 0.15 else 0.0,
                0.0 if done else max(-0.6, min(0.6, 3 * turn)),
            )
            self.last_cmd = time.monotonic()
            return done

        self.wait(aligned, 30)
        self.cmd = (0.0, 0.0)
        final = math.hypot(x - self.pose[0], self.pose[1])
        return {
            "points": len(path.poses),
            "pose": self.pose.tolist(),
            "nav_error_m": err,
            "error_m": final,
        }

    def service(self, request):
        self.stage = "lift" if request == 1 else "drop"
        self.request = request
        self.wait(lambda: self.lift == (55000 if request == 1 else 0), 6)
        self.events.append(
            {"action": self.stage, "kg": self.mass, "x": self.pose[0], "stroke_um": self.lift}
        )
        self.request = 2 if request == 1 else 0
        if not self.request and not self.lib.m_step(
            self.supervisor, 0, 127, 0, self.mass * 1000, 0, 0, 0
        ):
            raise RuntimeError("Stop failed")

    def save_map(self):
        info = self.map.info
        position = info.origin.position
        orientation = info.origin.orientation
        yaw = 2 * math.atan2(orientation.z, orientation.w)
        pixels = np.array(self.map.data).reshape(info.height, info.width)
        image = np.where(pixels < 0, 205, np.where(pixels >= 65, 0, 254)).astype(np.uint8)
        header = f"P5\n{info.width} {info.height}\n255\n".encode()
        (OUT / "cell.pgm").write_bytes(header + np.flipud(image).tobytes())
        meta = {
            "image": "cell.pgm",
            "mode": "trinary",
            "resolution": info.resolution,
            "origin": [position.x, position.y, yaw],
            "negate": 0,
            "occupied_thresh": 0.65,
            "free_thresh": 0.196,
        }
        (OUT / "cell.yaml").write_text(yaml.safe_dump(meta))

    def test(self):
        self.wait(
            lambda: (
                self.seen >= 2 and self.plan.server_is_ready() and self.follow.server_is_ready()
            ),
            45,
        )
        results = {}
        for name, gross, x, yaw in [("outbound", 500, 6.0, 0.0), ("return", 40, 0.0, math.pi)]:
            cycle(gross)
            self.mass = gross
            self.service(1)
            self.stage = name
            results[name] = self.travel(x, yaw)
            self.service(3)
        self.save_map()
        results["events"] = self.events
        (OUT / "trajectory.json").write_text(json.dumps(self.steps))
        results.update(
            map_count=self.seen,
            free_cells=self.map.data.count(0),
            occupied=self.map.data.count(100),
        )
        (OUT / "results.json").write_text(json.dumps(results, indent=2))
        print(results)


if __name__ == "__main__":
    if os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") != "LOCALHOST" or not os.environ.get(
        "ROS_DOMAIN_ID"
    ):
        raise SystemExit("Use run.sh on a private ROS domain")
    with ExitStack() as stack:
        rclpy.init()
        stack.callback(rclpy.shutdown)
        cell = Cell()
        stack.callback(cell.destroy_node)
        start(stack)
        cell.test()
