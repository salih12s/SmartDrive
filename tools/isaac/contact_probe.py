"""Measure RevF1 four-wheel contact and a controlled PhysX collision."""
import argparse
import json
import math
import time
from pathlib import Path

from isaacsim import SimulationApp

app = SimulationApp({"headless": True, "width": 320, "height": 180,
                     "multi_gpu": False, "limit_cpu_threads": 12})

import isaacsim.core.experimental.utils.app as app_utils
from isaacsim.core.experimental.utils import stage as stage_utils
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.robot.experimental.wheeled_robots.controllers import DifferentialController
from isaacsim.robot.experimental.wheeled_robots.robots import WheeledRobot
from isaacsim.sensors.experimental.physics import Contact, ContactSensor
from pxr import Gf, UsdGeom, UsdPhysics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    opened, stage = stage_utils.open_stage(args.scene)
    if not opened:
        raise RuntimeError("factory stage did not open")
    paths = {
        "left": "/World/Robot/Geometry/base_link/left_wheel_link",
        "right": "/World/Robot/Geometry/base_link/right_wheel_link",
        "front": "/World/Robot/Geometry/base_link/front_caster_link/front_support_wheel_link",
        "rear": "/World/Robot/Geometry/base_link/rear_caster_link/rear_support_wheel_link",
        "body": "/World/Robot/Geometry/base_link",
    }
    sensors = {}
    for name, parent in paths.items():
        if not stage.GetPrimAtPath(parent).IsValid():
            raise RuntimeError(f"missing rigid body: {parent}")
        sensors[name] = ContactSensor(Contact.create(
            parent + "/SmartDriveContact", min_threshold=0.0001,
            max_threshold=100000.0, radius=-1.0,
            translations=[[0.0, 0.0, 0.0]]))
    # Insert a test-only block directly ahead of the robot. It is never saved
    # to the reusable factory USD, and only simulates deliberate contact.
    block = UsdGeom.Cube.Define(stage, "/World/TestCollisionBlock")
    block.CreateSizeAttr(1.0)
    form = UsdGeom.Xformable(block.GetPrim())
    form.AddTranslateOp().Set(Gf.Vec3d(0.75, 0.0, 0.25))
    form.AddScaleOp().Set(Gf.Vec3f(0.30, 0.60, 0.50))
    UsdPhysics.CollisionAPI.Apply(block.GetPrim())
    robot = WheeledRobot(paths="/World/Robot", wheel_dof_names=[
        "left_wheel_joint", "right_wheel_joint"])
    drive = DifferentialController(wheel_radius=0.08, wheel_base=0.52)
    SimulationManager.setup_simulation(dt=1 / 60, device="cpu")
    SimulationManager.get_physics_scenes()[0].set_enabled_gpu_dynamics(False)
    app_utils.play()
    app_utils.update_app(steps=10)
    stats = {name: {"samples": 0, "contact_samples": 0,
                    "peak_force_n": 0.0, "peak_contacts": 0}
             for name in sensors}
    first_body_contact = None
    samples = []
    for frame in range(420):
        linear = 0.0 if frame < 60 or frame >= 300 else 0.18
        robot.apply_wheel_actions(drive.forward([linear, 0.0]))
        app.update()
        if frame % 5:
            continue
        now = SimulationManager.get_simulation_time()
        row = {"sim_s": now}
        for name, sensor in sensors.items():
            data = sensor.get_data()
            in_contact = bool(data.get("in_contact", False))
            force = float(data.get("force", 0.0))
            count = int(data.get("number_of_contacts", 0))
            item = stats[name]
            item["samples"] += 1
            item["contact_samples"] += int(in_contact)
            item["peak_force_n"] = max(item["peak_force_n"], force)
            item["peak_contacts"] = max(item["peak_contacts"], count)
            row[name] = {"contact": in_contact, "force_n": force,
                         "contacts": count}
            if name == "body" and in_contact and first_body_contact is None:
                first_body_contact = now
        samples.append(row)
    contact_rates = {
        name: {"static": sum(row[name]["contact"] for row in samples[:12]) / 12,
               "moving": sum(row[name]["contact"] for row in samples[12:60]) / 48}
        for name in ("left", "right", "front", "rear")}
    report = {"checks": {
        "four_wheel_ground_contact": all(
            contact_rates[n]["static"] >= 0.9 and
            contact_rates[n]["moving"] >= 0.7
            for n in ("left", "right", "front", "rear")),
        "measured_wheel_forces": all(stats[n]["peak_force_n"] > 0
                                     for n in ("left", "right", "front", "rear")),
        "deliberate_body_collision": first_body_contact is not None,
    }, "stats": stats, "contact_rates": contact_rates,
       "first_body_contact_sim_s": first_body_contact,
       "samples": samples}
    report["passed"] = all(report["checks"].values())
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("CONTACT_REPORT " + json.dumps({key: value for key, value in report.items()
                                           if key != "samples"}), flush=True)
    app_utils.stop()
    if not report["passed"]:
        raise RuntimeError("PhysX contact validation failed")


if __name__ == "__main__":
    try:
        main()
    finally:
        app.close()
