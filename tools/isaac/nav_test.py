"""Exercise real Nav2 actions against the isolated Isaac Sim RevF1 backend."""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TwistStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry, Path as NavPath
from rclpy.action import ActionClient
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from tf2_msgs.msg import TFMessage


class Probe:
    def __init__(self):
        self.node = rclpy.create_node("smartdrive_isaac_nav_probe")
        self.client = ActionClient(self.node, NavigateToPose, "/navigate_to_pose")
        self.clock = 0.0
        self.truth = None
        self.truth_path = []
        self.filtered = None
        self.amcl = None
        self.paths = 0
        self.scan_count = 0
        self.commands = []
        self.speed_samples = []
        self.frames = set()
        self.subs = [
            self.node.create_subscription(Clock, "/clock", self.on_clock, 10),
            self.node.create_subscription(PoseStamped, "/isaac/ground_truth", self.on_truth, 10),
            self.node.create_subscription(Odometry, "/odometry/filtered", self.on_odom, 10),
            self.node.create_subscription(PoseWithCovarianceStamped, "/amcl_pose", self.on_amcl, 10),
            self.node.create_subscription(NavPath, "/plan", self.on_path, 10),
            self.node.create_subscription(LaserScan, "/scan", self.on_scan,
                                          qos_profile_sensor_data),
            self.node.create_subscription(TwistStamped, "/isaac/cmd_vel", self.on_command, 10),
            self.node.create_subscription(TwistStamped, "/isaac/ground_truth_twist",
                                          self.on_speed, 10),
            self.node.create_subscription(TFMessage, "/tf", self.on_tf, 10),
        ]
        self.dropout = self.node.create_publisher(Bool, "/isaac/control/drop_scan", 10)

    def on_clock(self, msg):
        self.clock = msg.clock.sec + msg.clock.nanosec * 1e-9

    def on_truth(self, msg):
        self.truth = msg
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        self.truth_path.append((stamp, msg.pose.position.x, msg.pose.position.y))

    def on_odom(self, msg):
        self.filtered = msg

    def on_amcl(self, msg):
        self.amcl = msg

    def on_path(self, _msg):
        self.paths += 1

    def on_scan(self, _msg):
        self.scan_count += 1

    def on_command(self, msg):
        self.commands.append((self.clock, msg.twist.linear.x, msg.twist.angular.z))

    def on_speed(self, msg):
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        linear = math.hypot(msg.twist.linear.x, msg.twist.linear.y)
        self.speed_samples.append((stamp, linear, abs(msg.twist.angular.z)))

    def on_tf(self, msg):
        self.frames.update((item.header.frame_id, item.child_frame_id)
                           for item in msg.transforms)

    def until(self, predicate, timeout_s, label, sim_timeout_s=None):
        deadline = time.monotonic() + timeout_s
        start_sim = self.clock
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
            if predicate():
                return
            if sim_timeout_s is not None and self.clock - start_sim > sim_timeout_s:
                raise TimeoutError(label + " simulation-time limit")
        raise TimeoutError(label)

    def wait_stopped(self, since_sim, label):
        def stopped():
            recent = [sample for sample in self.speed_samples
                      if sample[0] > since_sim]
            return (len(recent) >= 3 and
                    all(v < 0.035 and w < 0.08 for _, v, w in recent[-3:]))
        self.until(stopped, 30.0, label + " actual-speed stop", sim_timeout_s=6.0)
        recent = [sample for sample in self.speed_samples if sample[0] > since_sim]
        return {"stop_delay_sim_s": recent[-1][0] - since_sim,
                "last_truth_speeds": recent[-3:]}

    def pump(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)

    def send(self, target):
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.header.stamp.sec = int(self.clock)
        goal.pose.header.stamp.nanosec = int((self.clock % 1.0) * 1e9)
        goal.pose.pose.position.x, goal.pose.pose.position.y = target[:2]
        goal.pose.pose.orientation.z = math.sin(target[2] / 2)
        goal.pose.pose.orientation.w = math.cos(target[2] / 2)
        future = self.client.send_goal_async(goal)
        self.until(future.done, 20.0, "goal acknowledgement timeout")
        handle = future.result()
        if not handle.accepted:
            return None, None
        return handle, handle.get_result_async()

    def wait_active(self, name, timeout_s=90.0):
        client = self.node.create_client(GetState, f"/{name}/get_state")
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if client.wait_for_service(timeout_sec=0.2):
                future = client.call_async(GetState.Request())
                self.until(future.done, 4.0, name + " lifecycle response")
                if future.result().current_state.label == "active":
                    return
            self.pump(0.5)
        raise TimeoutError(name + " did not become active")

    def result(self, name, handle, future, target, timeout_s,
               sim_timeout_s):
        if handle is None:
            return {"name": name, "accepted": False, "status": None}
        start_sim = self.clock
        start_wall = time.monotonic()
        try:
            self.until(future.done, timeout_s, name + " result timeout",
                       sim_timeout_s=sim_timeout_s)
            status = future.result().status
            error_code = future.result().result.error_code
        except TimeoutError:
            cancel = handle.cancel_goal_async()
            self.until(cancel.done, 10.0, name + " timeout cancel failed")
            status, error_code = None, None
        truth = self.truth.pose.position if self.truth else None
        error = (math.dist((truth.x, truth.y), target[:2]) if truth else None)
        return {"name": name, "accepted": True, "status": status,
                "nav2_error_code": error_code, "goal_error_m": error,
                "elapsed_wall_s": time.monotonic() - start_wall,
                "elapsed_sim_s": self.clock - start_sim,
                "paths_seen": self.paths, "truth_xy":
                    [truth.x, truth.y] if truth else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rclpy.init()
    probe = Probe()
    required = {"startup", "tf_chain", "nominal_goal", "cancel",
                "cancel_actual_stop", "unreachable", "scan_dropout_stop",
                "scan_dropout_actual_stop", "map_to_odom_to_base"}
    report = {"checks": {}, "missions": [], "required_checks": sorted(required)}
    try:
        probe.until(lambda: probe.clock > 0 and probe.truth is not None and
                    probe.filtered is not None and
                    ("map", "odom") in probe.frames and
                    ("odom", "base_link") in probe.frames and
                    probe.client.server_is_ready(), 90.0, "Nav2/AMCL/EKF startup")
        for name in ("map_server", "amcl", "planner_server",
                     "controller_server", "collision_monitor", "bt_navigator"):
            probe.wait_active(name)
        report["checks"]["startup"] = True
        report["checks"]["tf_chain"] = (("map", "odom") in probe.frames and
                                        ("odom", "base_link") in probe.frames)
        report["initial_truth_xy"] = [probe.truth.pose.position.x,
                                      probe.truth.pose.position.y]
        report["initial_amcl_xy"] = ([probe.amcl.pose.pose.position.x,
                                      probe.amcl.pose.pose.position.y]
                                     if probe.amcl else None)
        print("NAV_READY " + json.dumps(report), flush=True)
        pose = probe.truth.pose
        q = pose.orientation
        initial_yaw = math.atan2(2 * (q.w * q.z + q.x * q.y),
                                 1 - 2 * (q.y * q.y + q.z * q.z))
        target = (pose.position.x, pose.position.y, initial_yaw)
        handle, future = probe.send(target)
        nominal = probe.result("nominal", handle, future, target, 100.0, 75.0)
        report["missions"].append(nominal)
        report["checks"]["nominal_goal"] = (nominal["status"] ==
            GoalStatus.STATUS_SUCCEEDED and nominal["goal_error_m"] is not None and
            nominal["goal_error_m"] < 0.25)
        print("NOMINAL " + json.dumps(nominal), flush=True)
        # Stop after an unsuccessful nominal mission; later scenarios require a
        # known pose and healthy planner/controller state.
        if report["checks"]["nominal_goal"]:
            # A reachable position with a large heading change keeps the
            # controller active long enough to exercise action cancellation.
            target = (target[0], target[1], initial_yaw + math.pi)
            cancel_speed_start = len(probe.speed_samples)
            handle, future = probe.send(target)
            if handle is not None:
                probe.until(lambda: any(v > 0.04 or w > 0.08
                                        for _, v, w in
                                        probe.speed_samples[cancel_speed_start:]),
                            25.0, "cancel goal did not physically move")
                cancel_clock = probe.clock
                cancel = handle.cancel_goal_async()
                probe.until(cancel.done, 10.0, "cancel acknowledgement")
                cancelled = probe.result("cancel", handle, future, target,
                                         20.0, 15.0)
                cancelled["cancel_accepted"] = bool(cancel.result().goals_canceling)
                report["missions"].append(cancelled)
                report["checks"]["cancel"] = (cancelled["cancel_accepted"] and
                                                cancelled["status"] ==
                                                GoalStatus.STATUS_CANCELED)
                report["cancel_stop"] = probe.wait_stopped(cancel_clock, "cancel")
                report["checks"]["cancel_actual_stop"] = True
                print("CANCEL " + json.dumps(cancelled), flush=True)
            target = (0.95, 0.75, 0.0)
            handle, future = probe.send(target)
            blocked = probe.result("unreachable", handle, future, target,
                                   35.0, 25.0)
            report["missions"].append(blocked)
            report["checks"]["unreachable"] = (blocked["status"] ==
                                                GoalStatus.STATUS_ABORTED)
            print("UNREACHABLE " + json.dumps(blocked), flush=True)
            target = (report["initial_truth_xy"][0],
                      report["initial_truth_xy"][1], initial_yaw + math.pi)
            command_start = len(probe.commands)
            speed_start = len(probe.speed_samples)
            handle, future = probe.send(target)
            if handle is not None:
                probe.until(lambda: any(abs(v) > 0.04 or abs(w) > 0.08
                                        for _, v, w in probe.commands[command_start:]),
                            20.0, "dropout goal did not command motion")
                probe.until(lambda: any(v > 0.04 or w > 0.08
                                        for _, v, w in
                                        probe.speed_samples[speed_start:]),
                            20.0, "dropout goal did not physically move")
                drop_clock = probe.clock
                message = Bool(data=True)
                for _ in range(10):
                    probe.dropout.publish(message)
                    probe.pump(0.1)
                probe.pump(1.0)
                before_scans = probe.scan_count
                probe.pump(4.0)
                during_scans = probe.scan_count
                latest = probe.commands[-3:]
                # Collision monitor can publish one zero and then remain
                # silent. Its final output must be zero after scans stop.
                stopped = bool(latest) and latest[-1][0] > drop_clock and \
                    abs(latest[-1][1]) < 0.02 and \
                    abs(latest[-1][2]) < 0.05
                report["checks"]["scan_dropout_stop"] = (during_scans == before_scans and
                                                           stopped)
                report["dropout_stop"] = probe.wait_stopped(drop_clock, "scan dropout")
                report["checks"]["scan_dropout_actual_stop"] = True
                report["scan_dropout"] = {"scans_before": before_scans,
                                           "scans_after": during_scans,
                                           "drop_clock": drop_clock,
                                           "last_commands": latest}
                probe.dropout.publish(Bool(data=False))
                cancel = handle.cancel_goal_async()
                probe.until(cancel.done, 10.0, "dropout task cancel")
                probe.result("dropout", handle, future, target, 20.0, 15.0)
                print("DROPOUT " + json.dumps(report["scan_dropout"]), flush=True)
        report["checks"]["map_to_odom_to_base"] = report["checks"]["tf_chain"]
    except Exception as exc:
        report["error"] = str(exc)
        report["startup_snapshot"] = {
            "clock_s": probe.clock, "truth_seen": probe.truth is not None,
            "ekf_seen": probe.filtered is not None, "amcl_seen": probe.amcl is not None,
            "tf_frames": sorted([f"{a}->{b}" for a, b in probe.frames]),
            "action_ready": probe.client.server_is_ready(),
            "scan_count": probe.scan_count}
        print("NAV_ERROR " + str(exc), flush=True)
    finally:
        report["passed"] = ("error" not in report and
                            set(report["checks"]) == required and
                            all(report["checks"].values()))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("NAV_REPORT " + json.dumps(report), flush=True)
        probe.node.destroy_node()
        rclpy.try_shutdown()
    if not report["passed"]:
        raise RuntimeError("Isaac navigation validation incomplete or failed")


if __name__ == "__main__":
    main()
