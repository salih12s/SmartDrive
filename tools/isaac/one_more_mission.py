"""Record one additional long Nav2 mission after a repeat series."""
import argparse
import json
import math
import time
from pathlib import Path

import rclpy
from action_msgs.msg import GoalStatus

from nav_test import Probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--lane-y", type=float, default=-2.2)
    parser.add_argument("--extent", type=float, default=1.5)
    args = parser.parse_args()
    rclpy.init()
    probe = Probe()
    report = {"checks": {}, "error": None, "passed": False}
    handle = None
    try:
        probe.until(lambda: probe.clock > 0 and probe.truth is not None and
                    probe.filtered is not None and probe.scan_count > 0 and
                    ("map", "odom") in probe.frames and
                    ("odom", "base_link") in probe.frames and
                    probe.client.server_is_ready(), 90.0, "navigation startup")
        for name in ("map_server", "amcl", "planner_server", "controller_server",
                     "collision_monitor", "bt_navigator"):
            probe.wait_active(name)
        start = (probe.truth.pose.position.x, probe.truth.pose.position.y)
        target = ((-args.extent, args.lane_y, math.pi) if start[0] > 0
                  else (args.extent, args.lane_y, 0.0))
        path_start = len(probe.truth_path)
        sim_start, wall_start = probe.clock, time.monotonic()
        handle, future = probe.send(target)
        if handle is None:
            raise RuntimeError("goal rejected")
        probe.until(future.done, 100.0, "mission result", sim_timeout_s=70.0)
        result = future.result()
        end = (probe.truth.pose.position.x, probe.truth.pose.position.y)
        path = probe.truth_path[path_start:]
        report.update({"target": target, "start_truth_xy": start,
                       "end_truth_xy": end, "status": result.status,
                       "nav2_error_code": result.result.error_code,
                       "goal_error_m": math.dist(end, target[:2]),
                       "truth_displacement_m": math.dist(start, end),
                       "truth_path_m": sum(math.dist(a[1:], b[1:])
                                           for a, b in zip(path, path[1:])),
                       "elapsed_sim_s": probe.clock - sim_start,
                       "elapsed_wall_s": time.monotonic() - wall_start})
        report["checks"] = {
            "nav2_succeeded": result.status == GoalStatus.STATUS_SUCCEEDED,
            "goal_accuracy": report["goal_error_m"] < 0.35,
            "multi_metre_motion": report["truth_displacement_m"] > 1.5 and
                                  report["truth_path_m"] > 1.5,
            "amcl_seen": probe.amcl is not None,
        }
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        if handle is not None:
            try:
                cancel = handle.cancel_goal_async()
                probe.until(cancel.done, 10.0, "mission cancellation")
            except Exception as cancel_error:
                report["cancel_error"] = str(cancel_error)
    finally:
        required = {"nav2_succeeded", "goal_accuracy", "multi_metre_motion",
                    "amcl_seen"}
        report["passed"] = (report["error"] is None and
                            set(report["checks"]) == required and
                            all(report["checks"].values()))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n",
                               encoding="utf-8")
        print("MISSION_REPORT " + json.dumps(report), flush=True)
        probe.node.destroy_node()
        rclpy.try_shutdown()
    if not report["passed"]:
        raise RuntimeError("additional mission incomplete or failed")


if __name__ == "__main__":
    main()
