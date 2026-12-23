"""Direct 15 kg transfer on the lowered pad, followed by a separate Gazebo departure."""

import json
import math
import os
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from .. import validation as m

OUT = m.ROOT / "build/ssdrive_family/m10_chassis"
HERE = Path(__file__).resolve().parent
MASS = 15.0
Z = 0.534
RUN = 1.5
DT = 0.001
START = 1.0
END = 7.0
CASES = {
    "centred": (0.0, 0.0, 0.6),
    "eccentric": (0.1, 0.0, 0.6),
    "shifted": (-0.1, 0.003, 0.6),
    "slippery": (0.0, 0.0, 0.02),
    "guided": (0.0, 0.0, 0.6, True),
    "guided_slip": (0.0, 0.0, 0.02, True),
    "guided_offset": (0.10, 0.003, 0.02, True),
    "guided_reverse": (-0.10, -0.003, 0.02, True),
}


def stops():
    # Centre and dimensions in the deck frame, with z=0 at pad level.
    for i in (-1, 1):
        yield f"x{i}", (i * 0.305, 0, 0.01), (0.024, 0.16, 0.020)
        yield f"y{i}", (0, i * 0.188, 0.01), (0.16, 0.024, 0.020)


def world(cg, offset, mu, guided=False):
    xml, cfg = m.world(*m.CASES["flat"])
    root = ET.fromstring(xml)
    rack = root.find(".//model[@name='rack']")
    rack.clear()
    rack.set("name", "rack")
    frame = m.link(rack, "frame", (0, offset, Z), MASS, (0.6, 0.4, 0.32))
    frame.find("inertial/pose").text = f"{cg} 0 .16 0 0 0"
    m.solid(frame, "shell", (0, 0, 0.144), (0.578, 0.344, 0.288), ".1 .48 .44")
    for i in (-1, 1):
        m.solid(
            frame, f"lip{i}", (0, i * 0.1755, 0.304), (0.6, 0.049, 0.032), ".1 .48 .44"
        )
        m.solid(
            frame, f"end{i}", (i * 0.284, 0, 0.304), (0.032, 0.302, 0.032), ".1 .48 .44"
        )
    if guided:
        for label, (x, y, z), size in stops():
            m.solid(
                root.find(".//link[@name='deck']"),
                "stop" + label,
                (x, y, z + 0.035),
                size,
                ".8 .5 .1",
            )
    for parent in (frame, root.find(".//link[@name='deck']")):
        for ode in parent.findall("collision/surface/friction/ode"):
            for key in ("mu", "mu2"):
                ode.find(key).text = str(mu)
    # The drive fixture's rack channel now records the free crate base. The
    # prismatic deck is held against the existing bottom stop, with no lift cycle.
    total = cfg["empty_kg"] + MASS
    cfg.update(
        stroke_m=0.0,
        dt=DT,
        speed_m_s=0.4,
        accel_m_s2=0.32,
        drive_start_s=START,
        brake_start_s=START + RUN / 0.4,
        down_start_s=END,
        end_s=END,
        rolling_n=total * cfg["gravity"] * m.prev.P["rolling_coefficient"],
        effective_mass_kg=total + 4 * 0.02589 / m.prev.RADIUS**2,
    )
    ET.indent(root)
    return ET.tostring(root, encoding="unicode"), cfg


def execute(folder, sdf, cfg):
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "world.sdf").write_text(sdf)
    (folder / "control.json").write_text(json.dumps(cfg, indent=2))
    subprocess.run(
        [OUT / "fixture", folder],
        check=True,
        timeout=300,
        env=dict(
            os.environ,
            GZ_IP="127.0.0.1",
            GZ_PARTITION=f"m10e_{os.getpid()}_{folder.name}",
        ),
    )
    a = np.loadtxt(folder / "trace.csv", delimiter=",", skiprows=1)
    if (
        not np.isfinite(a).all()
        or a.shape != (math.ceil(cfg["end_s"] / cfg["dt"]) - 1, 23)
        or not np.allclose(
            a[:, 0], np.arange(2, len(a) + 2) * cfg["dt"], rtol=0, atol=1e-8
        )
    ):
        raise ValueError("Incomplete drive trace")
    return a


def trial(name):
    folder = OUT / name
    a = execute(folder, *world(*CASES[name]))
    x = a[:, 2:4]
    rel = a[:, 7:9] - x
    slip = np.linalg.norm(rel - rel[0], axis=1)
    bottom = a[:, 9] - 0.289 * abs(np.sin(a[:, 11])) - 0.172 * abs(np.sin(a[:, 10]))
    final_error = np.linalg.norm(x[-1] - [RUN, 0])
    if abs(DT * a[:, 1].sum() - RUN) > 1e-6:
        raise ValueError("Reference distance")
    result = {
        "samples": len(a),
        "travel_m": a[-1, 2],
        "endpoint_mm": 1000 * final_error,
        "max_relative_mm": 1000 * slip.max(),
        "max_abs_offset_mm": 1000 * np.linalg.norm(rel, axis=1).max(),
        "min_corner_mm": 1000 * bottom.min(),
        "max_torque_Nm": a[:, 15].max(),
        "peak_speed_m_s": abs(a[:, 6]).max(),
        "end_speed_m_s": abs(a[-1, 6]),
        "accepted": bool(
            slip.max() <= 0.005
            and bottom.min() > Z - 0.001
            and final_error < 0.01
            and abs(a[-1, 6]) < 0.01
        ),
    }
    relative = a[:, 7:9] - x
    result["peak_relative_speed_m_s"] = np.linalg.norm(
        np.gradient(relative, DT, axis=0), axis=1
    ).max()
    result["max_tilt_deg"] = np.degrees(abs(a[:, 10:12]).max())
    result["motion_only"] = result["accepted"]
    result["accepted"] = bool(
        result["motion_only"] and result["max_abs_offset_mm"] <= 5.0
    )
    if name == "centred":
        if not result["accepted"] or np.max(abs(a[:, 3])) > 0.0001:
            raise ValueError("Invalid longitudinal replay")
        moving = a[a[:, 0] >= START]
        profile = np.c_[moving[:, 0] - START, moving[:, 2] - moving[0, 2]]
        np.savetxt(
            OUT / "profile.csv",
            profile,
            delimiter=",",
            fmt="%.12g",
            header="elapsed_s,x_m",
            comments="",
        )
    print(name, result, flush=True)
    return result


if __name__ == "__main__":
    results = {name: trial(name) for name in CASES}
    (HERE / "departure.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
