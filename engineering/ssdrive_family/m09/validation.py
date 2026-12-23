"""M-09. Equal-stiffness wheel envelope and Gazebo free-rack experiments (SI)."""

import json
import math
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from ..m02.model import joint, link, pose, solid, tag
from ..study import ROOT
from . import drive as d

OUT = ROOT / "build/ssdrive_family/m09_validation"
G, P = d.G, d.P
MASS = d.FIXED + d.MOVING + d.TARGET
RADIUS, Z, ENTRY = d.RADIUS / 1000, d.DECK / 1000, d.ENTRY / 1000
STROKE = (d.UP - d.DECK) / 1000
WHEEL_KG = 5.5  # allocation within the 180 kg fixed budget, not a measured value
LIMIT, FACTOR = 4100, P["sizing_factor"]
DIST = 6.0
# Signed offsets in mm, grade in degrees, path curvature in 1/m, speed in m/s.
CASES = {
    "flat": (0, 0, 0, 0, 0.50),
    "flat_offset": (-80, -40, 0, 0, 0.50),
    "rise": (0, 0, 5, 0, 0.50),
    "rise_reduced": (-40, -20, 5, 0, 0.50),
    "rise_tight": (-30, -15, 5, 0, 0.50),
    "fall_tight": (30, 15, -5, 0, 0.50),
    "rise_offset": (-80, -40, 5, 0, 0.50),
    "fall_offset": (80, 40, -5, 0, 0.50),
    "left": (0, 0, 0, 0.4, 0.25),
    "left_slow": (0, 0, 0, 0.4, 0.125),
    "left_soft": (0, 0, 0, 0.4, 0.25, 12),
    "right_offset": (80, 40, 0, -0.4, 0.25),
}


def sweep(dx, dy):
    peaks = []
    for case in product(
        sorted({-dx, dx}),
        sorted({-dy, dy}),
        (-5, 0, 5),
        (-0.35, 0, 0.35),
        (-0.1, 0, 0.1),
    ):
        r = d.reaction(*case)
        # Solve independent force and moment equilibrium for equal vertical spring rates.
        A = np.array([[1, x, y] for x, y in d.WHEELS], dtype=float).T
        rhs = (
            MASS * G * math.cos(math.radians(case[2])) * np.array([1, *r["centre_mm"]])
        )
        f = A.T @ np.linalg.solve(A @ A.T, rhs)
        if min(f) <= 0 or not np.allclose(f, r["wheel_n"], atol=1e-7, rtol=0):
            raise ValueError("Lost contact or inconsistent support forces")
        peaks.append((max(f), case))
    peak, worst = max(peaks, key=lambda p: p[0])
    return {
        "offset_mm": [dx, dy],
        "cases": len(peaks),
        "worst": worst,
        "factored_N": peak * FACTOR,
        "margin_N": LIMIT - peak * FACTOR,
    }


def envelope():
    rows = [sweep(x, x / 2) for x in (0, 30, 40, 50, 60, 80)]
    # Support forces are affine in each offset for every fixed acceleration and slope.
    a, b = rows[0]["margin_N"], rows[-1]["margin_N"]
    x = 80 * a / (a - b)
    if not 0 < x < 80 or abs(sweep(x, x / 2)["margin_N"]) > 1e-6:
        raise ValueError("Check offset boundary")
    return {
        "rows": rows,
        "theoretical_zero_margin_mm": [x, x / 2],
        "passage_mm": {str(yaw): d.clearance(yaw, 15) for yaw in (0, 1, 2, 3)},
    }


def world(dx, dy, grade, curve, speed, compliance=3):
    theta = math.radians(grade)
    root = ET.Element("sdf", version="1.10")
    w = ET.SubElement(root, "world", name="m09")
    tag(w, "gravity", f"{-G * math.sin(theta)} 0 {-G * math.cos(theta)}")
    physics = ET.SubElement(w, "physics", name="step", type="ignored")
    tag(physics, "max_step_size", 0.001)
    tag(physics, "real_time_factor", 0)
    ET.SubElement(
        w, "plugin", filename="gz-sim-physics-system", name="gz::sim::systems::Physics"
    )
    floor = ET.SubElement(w, "model", name="floor")
    tag(floor, "static", "true")
    solid(
        ET.SubElement(floor, "link", name="ground"),
        "floor",
        (0, 0, -0.05),
        (20, 20, 0.1),
        ".3 .3 .3",
    )
    # The fixture uses the model identifier m02. No M-02 dimensions or masses are imported.
    bot = ET.SubElement(w, "model", name="m02")
    body_mass = d.FIXED - 4 * WHEEL_KG
    body_z = (d.FIXED * 0.180 - 4 * WHEEL_KG * RADIUS) / body_mass
    size = (d.LENGTH / 1000, d.WIDTH / 1000, 0.19)
    body = link(bot, "body", (0, 0, body_z), body_mass, (size[0], size[1], 0.39))
    solid(body, "chassis", (0, 0, 0.125 - body_z), size, ".6 0 0")
    solid(body, "lift_frame", (0, 0, 0.360 - body_z), (0.64, 0.4, 0.28), ".4 .4 .4")
    spec = d.calculate()
    for i, (x, y) in enumerate(d.WHEELS):
        wheel = link(
            bot, f"wheel{i}", (x / 1000, y / 1000, RADIUS), WHEEL_KG, (0.2, 0.060, 0.2)
        )
        inertia = wheel.find("inertial/inertia")
        side = WHEEL_KG * (3 * RADIUS**2 + 0.060**2) / 12
        for key, val in zip(("ixx", "iyy", "izz"), (side, 0.02589, side)):
            inertia.find(key).text = str(val)
        for kind in ("collision", "visual"):
            shape = ET.SubElement(wheel, kind, name=f"tire_{kind}")
            pose(shape, (0, 0, 0), math.pi / 2)
            cyl = tag(tag(shape, "geometry"), "cylinder")
            tag(cyl, "radius", RADIUS)
            tag(cyl, "length", 0.060)
            if kind == "collision":
                friction = tag(tag(tag(shape, "surface"), "friction"), "ode")
                for k in ("mu", "mu2"):
                    tag(friction, k, P["friction"])
                if curve:
                    tag(friction, "fdir1", "0 0 1")
        joint(bot, f"drive{i}", f"wheel{i}", "revolute", "0 1 0", spec["torque_nm"])
    if curve:
        plugin = ET.SubElement(
            bot,
            "plugin",
            name="gz::sim::systems::WheelSlip",
            filename="gz-sim-wheel-slip-system",
        )
        for i in range(4):
            tire = ET.SubElement(plugin, "wheel", link_name=f"wheel{i}")
            tag(tire, "slip_compliance_lateral", compliance)
            tag(tire, "slip_compliance_longitudinal", 0)
            tag(tire, "wheel_normal_force", MASS * G / 4)
            tag(tire, "wheel_radius", RADIUS)
    deck = link(bot, "deck", (0, 0, Z - 0.035), d.MOVING, (0.64, 0.40, 0.07))
    solid(deck, "plate", (0, 0, 0.021), (0.64, 0.40, 0.020), ".9 .65 .05")
    solid(deck, "pad", (0, 0, 0.033), (0.622, 0.382, 0.004), ".2 .2 .2")
    joint(bot, "lift", "deck", "prismatic", "0 0 1", 10000)
    bot.find("joint[@name='lift']/axis/limit/upper").text = str(STROKE)
    rack = ET.SubElement(w, "model", name="rack")
    parts = []
    for s in (-1, 1):
        for k in (-1, 1):
            parts.append((3, (k * 0.38, s * 0.28, ENTRY / 2), (0.04, 0.04, ENTRY)))
        parts.append((5, (0, s * 0.28, ENTRY + 0.015), (0.8, 0.04, 0.03)))
    for n in range(-4, 5):
        parts.append((2, (n * 0.095, 0, ENTRY + 0.015), (0.04, 0.52, 0.03)))
    parts.append(
        (d.TARGET - d.RACK, (dx / 1000, dy / 1000, ENTRY + 0.480), (0.6, 0.48, 0.90))
    )
    frame = link(rack, "frame", (0, 0, 0), d.TARGET, None, parts=parts)
    for i, (_, loc, dim) in enumerate(parts):
        solid(frame, f"rack{i}", loc, dim, ".5 .6 .7")
    acc = P["accel_m_s2"]
    start = 1 + STROKE / 0.02
    brake = start + DIST / speed
    down = brake + speed / acc + 1
    control = {
        "dt": 0.001,
        "radius_m": RADIUS,
        "stroke_m": STROKE,
        "deck_weight_n": d.MOVING * G,
        "direction": 1,
        "speed_m_s": speed,
        "accel_m_s2": acc,
        "lift_speed_m_s": 0.02,
        "drive_start_s": start,
        "brake_start_s": brake,
        "down_start_s": down,
        "end_s": down + STROKE / 0.02 + 0.75,
        "rolling_n": MASS * G * P["rolling_coefficient"],
        "max_nm": spec["torque_nm"],
        "max_n": 10000,
        "grade_rad": theta,
        "curvature": curve,
        "track_m": 0.38,
        "empty_kg": d.FIXED + d.MOVING,
        "gravity": G,
        "yaw_feedback": bool(curve),
    }
    ET.indent(root)
    return ET.tostring(root, encoding="unicode"), control


def run(name):
    folder = OUT / name
    folder.mkdir(exist_ok=True, parents=True)
    sdf, control = world(*CASES[name])
    (folder / "world.sdf").write_text(sdf)
    (folder / "control.json").write_text(json.dumps(control, indent=2))
    subprocess.run(
        [OUT / "fixture", folder],
        check=True,
        timeout=150,
        env=dict(
            os.environ, GZ_PARTITION=f"m09_{os.getpid()}_{name}", GZ_IP="127.0.0.1"
        ),
    )
    print(name, flush=True)


def measure(a, cfg):
    dt = cfg["dt"]
    n = math.ceil(cfg["end_s"] / dt) - 1
    if (
        a.shape != (n, 23)
        or not np.isfinite(a).all()
        or not np.allclose(a[:, 0], np.arange(2, n + 2) * dt, atol=1e-7, rtol=0)
    ):
        raise ValueError("Incomplete, mis-timed or non-finite simulation")
    rows = a[(a[:, 0] >= cfg["drive_start_s"]) & (a[:, 0] < cfg["down_start_s"])]
    feet = (
        rows[:, 9]
        - 0.4 * abs(np.sin(rows[:, 11]))
        - 0.3 * abs(np.cos(rows[:, 11]) * np.sin(rows[:, 10]))
    )
    xy = rows[:, 2:4]
    slip = np.linalg.norm(rows[:, 7:9] - xy, axis=1)
    ang = cfg["curvature"] * DIST
    goal = (
        np.array([math.sin(ang), 1 - math.cos(ang)]) / cfg["curvature"]
        if ang
        else np.array([DIST, 0])
    )
    cg = G * math.cos(cfg["grade_rad"])
    loads = rows[:, 19:] + WHEEL_KG * cg
    balance = loads.sum(1).mean() / (MASS * cg)
    if abs(balance - 1) > 0.01:
        raise ValueError("Unexpected total support force")
    yaw = math.degrees(np.unwrap(rows[:, 5])[-1] - rows[0, 5])
    error = 1000 * np.linalg.norm(xy[-1] - xy[0] - goal)
    stopping = np.linalg.norm(np.diff(xy[-101:], axis=0), axis=1).sum() / (dt * 100)
    placed_error = 1000 * np.linalg.norm(a[-1, 7:9] - goal)
    # Normal commanded deceleration only. This fixture has no emergency brake.
    path_steps = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    decel = rows[:-1, 0] >= cfg["brake_start_s"]
    slip_yaw = abs(np.unwrap(rows[:, 12] - rows[:, 5])).max()
    if abs(rows[:, 1].sum() * dt - DIST) > 0.001:
        raise ValueError("Wrong reference distance")
    checks = {
        "route": error <= (250 if ang else 10) and abs(yaw - math.degrees(ang)) <= 1,
        "placed_xy": placed_error <= (250 if ang else 10),
        "vertical_proxy": loads.max() * FACTOR <= LIMIT,
        "positive_support": loads.min() > 0,
        "clearance": feet.min() >= 0.020,
        "transfer": slip.max() <= 0.005
        and slip_yaw <= 0.01
        and abs(a[-1, 9]) <= 0.001
        and abs(a[-1, 13]) <= 0.001,
        "stopped": stopping < 0.01,
        "drive_torque": rows[:, 15].max() * FACTOR <= cfg["max_nm"],
    }
    values = {
        "distance_m": path_steps.sum(),
        "deceleration_travel_m": path_steps[decel].sum(),
        "max_slip_yaw_rad": slip_yaw,
        "vertical_over_reference_s": dt
        * np.count_nonzero(loads.max(axis=1) * FACTOR > LIMIT),
        "goal_x_m": goal[0],
        "goal_y_m": goal[1],
        "x_m": xy[-1, 0],
        "y_m": xy[-1, 1],
        "ref_yaw_deg": math.degrees(ang),
        "yaw_deg": yaw,
        "yaw_error_deg": yaw - math.degrees(ang),
        "travel_error_mm": error,
        "placed_error_mm": placed_error,
        "placed_x_m": a[-1, 7],
        "placed_y_m": a[-1, 8],
        "min_foot_mm": feet.min() * 1000,
        "max_slip_mm": slip.max() * 1000,
        "final_rack_z_mm": a[-1, 9] * 1000,
        "min_support_N": loads.min(),
        "peak_axle_N": rows[:, 19:].max(),
        "peak_vertical_N": loads.max(),
        "factored_vertical_N": loads.max() * FACTOR,
        "mean_support_ratio": balance,
        "drive_torque_Nm": rows[:, 15].max(),
        "max_lift_N": a[:, 14].max(),
        "end_speed_m_s": stopping,
        "before_drive_x_mm": 1000 * xy[0, 0],
        "before_lower_x_mm": 1000 * xy[-1, 0],
    }
    return {
        "samples": len(a),
        **{k: round(float(v), 7) for k, v in values.items()},
        "failed": [k for k, v in checks.items() if not v],
    }


def replay(name):
    path = OUT / name
    sdf, control = world(*CASES[name])
    if sdf != (path / "world.sdf").read_text() or control != json.loads(
        (path / "control.json").read_text()
    ):
        raise ValueError(f"Regenerate stale {name} scene")
    return measure(np.loadtxt(path / "trace.csv", delimiter=",", skiprows=1), control)


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not args.report_only:
        with ThreadPoolExecutor(3) as runner:
            list(runner.map(run, CASES))
    runs = {name: replay(name) for name in CASES}
    output = {
        "total_kg": MASS,
        "factor": FACTOR,
        "reference_N": LIMIT,
        "analytic": envelope(),
        "gazebo": runs,
    }
    Path(__file__).with_name("validation-results.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n"
    )
    for name, r in runs.items():
        print(
            name,
            *[
                round(r[k], 3)
                for k in (
                    "yaw_deg",
                    "travel_error_mm",
                    "placed_error_mm",
                    "factored_vertical_N",
                    "min_foot_mm",
                    "max_slip_mm",
                    "drive_torque_Nm",
                    "before_drive_x_mm",
                )
            ],
            r["failed"],
        )


if __name__ == "__main__":
    main()
