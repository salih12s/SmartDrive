"""M-10 mechanical study. Reuse the M-09 rack, lift, reference and evaluator."""

import json
import math
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from ..m02.model import joint, link, solid, tag
from ..m09 import validation as prev
from ..study import ROOT

OUT = ROOT / "build/ssdrive_family/m10_validation"
HERE = Path(__file__).resolve().parent
CASES = dict(
    prev.CASES, left_rigid=(0, 0, 0, 0.4, 0.25, 0), right_slow=(80, 40, 0, -0.4, 0.125)
)
BASE = 0.400
HALF_TRACK = 0.190
BEAM = 15.0
WHEELS = [(i * BASE, j * HALF_TRACK) for i in (1, -1) for j in (1, -1)]
STEER_NM = 90.0


def world(dx, dy, grade, curve, speed, compliance=3):
    xml, cfg = prev.world(dx, dy, grade, curve, speed, compliance)
    root = ET.fromstring(xml)
    w = root.find("world")
    w.set("name", "m10")
    b = w.find("model[@name='m02']")
    b.set("name", "m10")
    body = b.find("link[@name='body']")
    m = prev.d.FIXED - 4 * prev.WHEEL_KG - 2 * BEAM
    z = (prev.d.FIXED * 0.180 - 4 * prev.WHEEL_KG * prev.RADIUS - 2 * BEAM * 0.100) / m
    body.find("pose").text = f"0 0 {z} 0 0 0"
    body.find("inertial/mass").text = str(m)
    size = np.array([0.86, 0.4, 0.39])
    for axis, value in zip(("ixx", "iyy", "izz"), m * (size @ size - size**2) / 12):
        body.find("inertial/inertia/" + axis).text = str(value)
    for kind in ("visual", "collision"):
        chassis = body.find(f"{kind}[@name='chassis_{kind}']")
        chassis.find("pose").text = f"0 0 {0.125 - z} 0 0 0"
        chassis.find("geometry/box/size").text = ".54 .45 .19"
        body.find(
            f"{kind}[@name='lift_frame_{kind}']/pose"
        ).text = f"0 0 {0.360 - z} 0 0 0"
    for i, name in enumerate(("front", "rear")):
        axle = "axle" + str(i)
        x = BASE if not i else -BASE
        beam = link(b, axle, (x, 0, 0.10), BEAM, (0.12, 0.32, 0.12))
        solid(beam, "bridge", (0, 0, 0), (0.12, 0.312, 0.12), ".35 .42 .45")
        joint(b, name, axle, "revolute", "0 0 1", STEER_NM)
        limit = b.find(f"joint[@name='{name}']/axis/limit")
        tag(limit, "lower", -0.19)
        tag(limit, "upper", 0.19)
    for i, (x, y) in enumerate(WHEELS):
        b.find(f"link[@name='wheel{i}']/pose").text = f"{x} {y} .1 0 0 0"
        b.find(f"joint[@name='drive{i}']/parent").text = "axle" + str(i // 2)
    cfg.update(
        effective_mass_kg=prev.MASS + 4 * 0.02589 / prev.RADIUS**2,
        half_base_m=BASE,
        steer_limit_nm=STEER_NM,
        track_m=2 * HALF_TRACK,
    )
    ET.indent(root)
    return ET.tostring(root, encoding="unicode"), cfg


def run(name):
    folder = OUT / name
    folder.mkdir(exist_ok=True, parents=True)
    sdf, cfg = world(*CASES[name])
    (folder / "world.sdf").write_text(sdf)
    (folder / "control.json").write_text(json.dumps(cfg, indent=2))
    subprocess.run(
        [OUT / "fixture", folder],
        check=True,
        timeout=300,
        env=dict(
            os.environ, GZ_PARTITION=f"m10_{os.getpid()}_{name}", GZ_IP="127.0.0.1"
        ),
    )
    show(name)


def measure(name):
    path = OUT / name
    sdf, cfg = world(*CASES[name])
    if sdf != (path / "world.sdf").read_text() or cfg != json.loads(
        (path / "control.json").read_text()
    ):
        raise ValueError("Stale scene")
    data = np.loadtxt(path / "trace.csv", delimiter=",", skiprows=1)
    result = prev.measure(data, cfg)
    pivots = np.loadtxt(path / "steering.csv", delimiter=",", skiprows=1)
    if (
        not np.isfinite(pivots).all()
        or pivots.shape != (len(data), 9)
        or not np.array_equal(pivots[:, 0], data[:, 0])
    ):
        raise ValueError("Incomplete steering data")
    moving = pivots[:, 0] >= cfg["drive_start_s"]
    error = pivots[moving, 1:3] - pivots[moving, 5, None] * [1, -1]
    result.update(
        steer_peak_Nm=abs(pivots[:, 3:5]).max(),
        steer_peak_deg=np.degrees(abs(pivots[:, 1:3]).max()),
        max_steer_error_deg=np.degrees(abs(error).max()),
        steer_speed_rad_s=abs(np.diff(pivots[:, 1:3], axis=0)).max() / cfg["dt"],
        wheel_rpm=float((path / "wheel_rad_s.txt").read_text()) * 60 / math.tau,
        start_angle_deg=np.degrees(pivots[moving][0, 1]),
    )
    if result["steer_peak_Nm"] >= STEER_NM or result["steer_peak_deg"] >= math.degrees(
        0.19
    ):
        result["failed"].append("steering")
    result["steer_factored_Nm"] = prev.FACTOR * result["steer_peak_Nm"]
    result["steer_margin_Nm"] = STEER_NM - result["steer_factored_Nm"]
    return result


def show(name):
    r = measure(name)
    print(
        name,
        *[
            round(r[k], 4)
            for k in (
                "placed_error_mm",
                "yaw_error_deg",
                "factored_vertical_N",
                "drive_torque_Nm",
                "steer_peak_Nm",
                "max_steer_error_deg",
                "start_angle_deg",
            )
        ],
        r["failed"],
        flush=True,
    )
    return r


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--report-only", action="store_true")
    opts = parser.parse_args()
    if not opts.report_only:
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(run, CASES))
    results = {k: show(k) for k in CASES}
    baseline = json.loads((prev.d.HERE / "validation-results.json").read_text())[
        "gazebo"
    ]
    comparison = {
        k: {
            "M09_mm": v["placed_error_mm"],
            "M10_mm": results[k]["placed_error_mm"],
            "M09_failed": v["failed"],
            "M10_failed": results[k]["failed"],
        }
        for k, v in baseline.items()
    }
    (HERE / "gazebo.json").write_text(
        json.dumps(
            {"cases": CASES, "results": results, "comparison": comparison},
            indent=2,
            allow_nan=False,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
