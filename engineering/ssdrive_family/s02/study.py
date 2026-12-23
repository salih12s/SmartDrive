"""Check FreeCAD adapter mass, projected support, wheel and scan limits."""

import json
import math
from itertools import product

if __package__:
    from . import spec as s
else:
    import spec as s


def area(w, h, r):
    return w * h - (4 - math.pi) * r**2


def pose(offset, degrees):
    gaps, angles = [], []
    for dx, dy, a, i, j in product((-1, 1), repeat=5):
        a *= math.radians(degrees)
        x0, y0 = i * s.CARRIER[0] / 2, j * s.CARRIER[1] / 2
        x = x0 * math.cos(a) - y0 * math.sin(a) + dx * offset
        y = x0 * math.sin(a) + y0 * math.cos(a) + dy * offset
        qx = abs(x) - s.WELL[0] / 2 + s.POCKET_RADIUS
        qy = abs(y) - s.WELL[1] / 2 + s.POCKET_RADIUS
        gaps.append(s.POCKET_RADIUS - math.hypot(max(qx, 0), max(qy, 0)) - min(max(qx, qy), 0))
        angles.append(math.degrees(math.atan2(abs(y), s.X + x - s.ROBOT["lidar_x_mm"])) - 135)
    return {
        "offset_mm": offset,
        "yaw_deg": degrees,
        "min_pocket_mm": round(min(gaps), 3),
        "scan_margin_deg": round(min(angles), 3),
    }


def reaction(parts, ax=0, ay=0):
    mass = sum(part[0] for part in parts)
    x, y, z = [sum(p[0] * p[n] for p in parts) / mass for n in (1, 2, 3)]
    f = (x - z * ax / s.G) / s.ROBOT["wheelbase_mm"]
    l = (y - z * ay / s.G) / s.ROBOT["track_mm"]
    force = mass * s.G
    wheels = [force * (0.25 + i * f / 2 + j * l / 2) for i, j in product((1, -1), repeat=2)]
    if min(wheels) < 0 or not math.isclose(sum(wheels), force):
        raise ValueError(wheels)
    return {
        "mass_kg": round(mass, 3),
        "cg_mm": [round(v, 2) for v in (x, y, z)],
        "accel_m_s2": [ax, ay],
        "front_rear_N": [round((0.5 + i * f) * force, 2) for i in (1, -1)],
        "FL_FR_RL_RR_N": [round(v, 2) for v in wheels],
    }


def calculate():
    geom = json.loads((s.HERE / "geometry.json").read_text())
    h = s.OUTER[-1]
    volume = area(*s.OUTER[:2], s.RIM_RADIUS) * h - area(*s.WELL, s.POCKET_RADIUS) * (h - s.BASE)
    volume -= (
        math.pi
        / 4
        * (
            len(s.BOLTS) * (s.THROUGH**2 * (h - s.DEPTH) + s.BORE**2 * s.DEPTH)
            + len(s.RELIEFS) * s.RELIEF_D**2 * s.RELIEF_Z
        )
    )
    if not math.isclose(volume, geom["volume_mm3"], abs_tol=0.01):
        raise ValueError(volume)
    adapter = volume * s.DENSITY * 1e-9
    bare = [(48, -25, 0, 150), (4 * 1.2, 0, 0, 80), (adapter, *geom["centre_mm"])]
    height = geom["plate_z_mm"] + s.BASE + s.CARRIER[-1] / 2
    sample = s.FAMILY["example"]["unit_kg"]
    carrier = bare + [(s.TARE, s.X, 0, height)]
    full = carrier + [(sample, s.X, 0, height)]
    poses = [pose(0, 0), pose(2, 0.2), pose(3, 0.2)]
    if not (
        poses[-1]["min_pocket_mm"] < 0 < poses[1]["min_pocket_mm"]
        and poses[1]["scan_margin_deg"] > 0
        and sample <= s.LIMIT < s.FAMILY["target_kg"] - s.TARE
    ):
        raise ValueError(poses)
    margins = [min((s.INNER[k] - s.PACK[k]) / 2 - abs(pos[k]) for pos in s.SLOTS) for k in (0, 1)]
    margins.append(s.INNER[2] - s.PACK[2])
    mass = len(s.SLOTS) * s.UNIT_KG
    if min(margins) < 0 or mass > s.FAMILY["target_kg"]:
        raise ValueError((mass, margins))
    return {
        "BITO_43_19031": {
            "sample_kg": mass,
            "tare_and_dividers_max_kg": s.FAMILY["target_kg"] - mass,
            "min_side_and_top_mm": margins,
            "AKL_kg": 50,
            "EN13117_kg": 100,
        },
        "adapter_kg": round(adapter, 4),
        "example_gross_kg": sample + s.TARE,
        "candidate_series_max_kg": s.LIMIT,
        "target_gross_kg": s.FAMILY["target_kg"],
        "scan_vertical_gap_mm": round(385 - geom["plate_z_mm"] - h, 3),
        "poses": poses,
        "empty": reaction(bare),
        "sample": reaction(full),
        "offset_start": reaction(carrier + [(sample, s.X - 80, 80, height)], 1, -0.5),
        "target_alternate_carrier": reaction(bare + [(s.FAMILY["target_kg"], s.X, 0, height)]),
        "hub_plus_cap_excess_mm": 60 + 7 - (368 - 306),
    }


if __name__ == "__main__":
    (s.HERE / "results.json").write_text(json.dumps(calculate(), indent=2) + "\n")
