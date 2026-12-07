"""Run a short real PhysX RevF1 drive check with Isaac Sim 6.2 Python."""
import argparse
import json
import math
import time

from isaacsim import SimulationApp

simulation_app = SimulationApp({"headless": True, "width": 640, "height": 360,
                                "multi_gpu": False})

import isaacsim.core.experimental.utils.app as app_utils
from isaacsim.core.experimental.utils import stage as stage_utils
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.robot.experimental.wheeled_robots.controllers import DifferentialController
from isaacsim.robot.experimental.wheeled_robots.robots import WheeledRobot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    opened, stage = stage_utils.open_stage(args.scene)
    if not opened or not stage:
        raise RuntimeError(f"Isaac Sim failed to open scene: {args.scene}")
    robot = WheeledRobot(paths="/World/Robot", wheel_dof_names=[
        "left_wheel_joint", "right_wheel_joint"])
    drive = DifferentialController(wheel_radius=0.08, wheel_base=0.52)
    SimulationManager.setup_simulation(dt=1.0 / 60.0, device="cpu")
    SimulationManager.get_physics_scenes()[0].set_enabled_gpu_dynamics(False)
    app_utils.play()
    app_utils.update_app(steps=10)
    phases = (("forward", 0.15, 0.0, 90),
              ("reverse", -0.15, 0.0, 90),
              ("turn", 0.0, 0.4, 90),
              ("stop", 0.0, 0.0, 30))
    report = {"scene": args.scene, "phases": []}
    for name, linear, angular, steps in phases:
        start = time.perf_counter()
        trajectory = []
        for step in range(steps):
            ramp = min((step + 1) / 20.0, 1.0)
            wheel = drive.forward([linear * ramp, angular * ramp])
            robot.apply_wheel_actions(wheel)
            simulation_app.update()
            if step % 10 == 9:
                sample, rotation = robot.get_world_poses()
                trajectory.append({"step": step + 1,
                                   "position_m": sample.numpy()[0].tolist(),
                                   "orientation_wxyz": rotation.numpy()[0].tolist()})
        position, orientation = robot.get_world_poses()
        record = {"name": name, "requested_linear_mps": linear,
                  "requested_angular_radps": angular, "steps": steps,
                  "wall_seconds": time.perf_counter() - start,
                  "position_m": position.numpy().tolist(),
                  "orientation_wxyz": orientation.numpy().tolist(),
                  "trajectory": trajectory}
        record["fps"] = steps / record["wall_seconds"]
        record["real_time_factor"] = steps / 60.0 / record["wall_seconds"]
        report["phases"].append(record)
        print("PHASE " + json.dumps(record), flush=True)
    phases_by_name = {item["name"]: item for item in report["phases"]}
    forward, reverse, turn, stopped = [phases_by_name[name] for name in
                                       ("forward", "reverse", "turn", "stop")]
    def yaw(item):
        w, x, y, z = item["orientation_wxyz"][0]
        return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    checks = {
        "forward_displacement": forward["position_m"][0][0] > 0.15,
        "reverse_displacement": forward["position_m"][0][0] - reverse["position_m"][0][0] > 0.10,
        "turn_yaw": yaw(turn) - yaw(reverse) > 0.20,
        "stop_translation": math.dist(turn["position_m"][0], stopped["position_m"][0]) < 0.02,
        "stop_yaw": abs(yaw(stopped) - yaw(turn)) < 0.05,
        "ground_contact": all(0.06 < sample["position_m"][2] < 0.12
                              for item in report["phases"] for sample in item["trajectory"]),
    }
    report["checks"] = checks
    report["passed"] = all(checks.values())
    with open(args.report, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print("VALIDATION " + json.dumps(checks), flush=True)
    app_utils.stop()
    if not report["passed"]:
        raise RuntimeError("RevF1 PhysX drive validation failed")


if __name__ == "__main__":
    try:
        main()
    finally:
        simulation_app.close()
