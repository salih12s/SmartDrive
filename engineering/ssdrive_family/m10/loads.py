"""Equal spring support and corner-height sensitivity. SI unless noted."""

import json
import math
from itertools import product

import numpy as np

from .validation import BASE, HALF_TRACK, HERE, WHEELS, prev


def reaction(dx_mm, dy_mm, grade, ax, ay, k=0.0, height_mm=0.0, stiffness_N_mm=200.0):
    # The lift, contents and combined mass centres are shared with the M-09.
    point = prev.d.reaction(dx_mm, dy_mm, grade, ax, ay)["centre_mm"]
    weight = prev.MASS * prev.G * math.cos(math.radians(grade))
    angle = math.atan(BASE * k)
    coords = np.array(
        [
            (x - math.copysign(1, x) * y * math.sin(angle), y * math.cos(angle))
            for x, y in WHEELS
        ]
    )
    A = np.vstack((np.ones(4), coords.T))
    rhs = weight * np.array([1, point[0] / 1000, point[1] / 1000])
    # Positive displacement raises front left. Residual in the null space of
    # the equilibrium equations models an unlevel floor with small deflections.
    preload = np.array([height_mm * stiffness_N_mm, 0.0, 0.0, 0.0])
    forces = preload + A.T @ np.linalg.solve(A @ A.T, rhs - A @ preload)
    if not np.allclose(A @ forces, rhs, rtol=1e-10, atol=1e-7):
        raise ValueError("Inconsistent equilibrium")
    return forces


def envelope(x, height=0.0, rate=200.0):
    samples = []
    y = x / 2
    for inputs in product(
        sorted({x, -x}), sorted({y, -y}), (-5, 0, 5), (-0.35, 0, 0.35), (-0.1, 0, 0.1)
    ):
        samples.append(reaction(*inputs, height_mm=height, stiffness_N_mm=rate))
    return {
        "offset_mm": [x, y],
        "samples": len(samples),
        "one_corner_mm": height,
        "N_per_mm": rate,
        "min_N": np.min(samples),
        "peak_N": np.max(samples),
        "factored_N": prev.FACTOR * np.max(samples),
        "margin_N": prev.LIMIT - prev.FACTOR * np.max(samples),
    }


def evaluate():
    yaw = np.radians([0.0, 1.0, 2.0, 3.0])
    # Use rectangular outer dimensions, no benefit from curved corners.
    gap = (520 - 450 * np.cos(yaw) - 1098 * np.sin(yaw)) / 2 - 15
    turn = [
        reaction(x, y, 0, ax, k * speed**2, k)
        for x, y, ax, k, speed in product(
            (-80, 80), (-40, 40), (-0.35, 0.0, 0.35), (-0.4, 0.4), (0.125, 0.25)
        )
    ]
    return {
        "pivot_spacing_mm": BASE * 2000,
        "track_mm": HALF_TRACK * 2000,
        "approach_gap_mm_0_to_3_deg": gap.tolist(),
        "turn_angle_deg": math.degrees(math.atan(0.4 * BASE)),
        "straight": [envelope(x) for x in (0, 30, 40, 50, 60, 80)],
        "flat_curve": {
            "samples": len(turn),
            "min_N": np.min(turn),
            "factored_N": prev.FACTOR * np.max(turn),
        },
        "uneven": [
            envelope(x, h, k)
            for x, h, k in product((40, 80), (1.0, 2.0), (100.0, 200.0, 400.0))
        ],
    }


if __name__ == "__main__":
    (HERE / "loads.json").write_text(
        json.dumps(evaluate(), indent=2, allow_nan=False) + "\n"
    )
