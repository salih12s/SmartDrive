"""Linearised vertical translation and two tilts. SI in model, mm in summaries."""

import json
import math
from itertools import product

import numpy as np
from scipy.signal import lsim

from .. import validation as m
from .departure import HERE, OUT

B = np.column_stack([np.ones(4), m.WHEELS])
KG = m.prev.MASS
G = m.prev.G
# Translational mass and estimated pitch/roll inertias around the sprung centre.
# Fixed assembly, moving lift, rack legs, rack top, goods. Sizing model only.
PARTS = np.array(
    [
        [180, 0.180, 1.098, 0.45, 0.30],
        [40, 0.554, 0.64, 0.40, 0.07],
        [12, 0.3095, 0.80, 0.60, 0.559],
        [28, 0.604, 0.80, 0.60, 0.03],
        [460, 1.069, 0.60, 0.48, 0.9],
    ]
)
H = np.average(PARTS[:, 1], weights=PARTS[:, 0])
M = np.diag(
    [
        KG,
        *[
            sum(
                mass * ((z - H) ** 2 + (size[j] ** 2 + size[2] ** 2) / 12)
                for mass, z, *size in PARTS
            )
            for j in range(2)
        ],
    ]
)


def run(
    rate=200,
    offset=40,
    height_mm=2,
    speed=0.5,
    span=0.08,
    dt=0.0005,
    save=False,
    warp=None,
):
    # At the peak of an uphill acceleration, one rear wheel meets a raised patch.
    # Superpose a fixed load transfer and a local raised-cosine input.
    theta = math.radians(5)
    W = KG * G * math.cos(theta)
    point = m.prev.d.reaction(-offset, -offset / 2, 5, 0.35, 0.1)
    weight = W * np.r_[1, np.array(point["centre_mm"]) / 1000]
    k = rate * 1000.0
    damping = 0.3 * 2 * math.sqrt(k * KG / 4)
    stiffness = k * B.T @ B - np.diag([0, W * H, W * H])
    if np.linalg.eigvalsh(stiffness).min() <= 0:
        raise ValueError("Static instability")
    equilibrium = np.linalg.solve(stiffness, weight)
    # q = downward heave plus downward slopes in X,Y. Positive road height
    # compresses the suspension. Damping is relative to each local road input.
    A = np.block(
        [
            [np.zeros((3, 3)), np.eye(3)],
            [-np.linalg.solve(M, stiffness), -np.linalg.solve(M, damping * B.T @ B)],
        ]
    )
    F = np.vstack([np.zeros((3, 4)), -np.linalg.solve(M, B.T)])
    t = np.arange(round(1.6 / dt) + 1) * dt
    u = np.clip((t - 0.2) * speed / span, 0, 1)
    z = np.zeros((len(t), 4))
    z[:, 3] = height_mm * 0.0005 * (1 - np.cos(math.tau * u))
    dz = np.zeros_like(z)
    dz[:, 3] = height_mm * 0.001 * math.pi * speed / span * np.sin(math.tau * u)
    # Orthogonal diagonal-warp mode has no net force or rigid body moment.
    # An ideal interconnection changes only that differential spring and damper.
    # B.T @ diagonal = 0. Rigid-body responses therefore stay unchanged.
    diagonal = np.array([1.0, -1.0, -1.0, 1.0]) / 2
    _, response, _ = lsim(
        (A, F, np.eye(6), np.zeros((6, 4))), U=k * z + damping * dz, T=t
    )
    q = response[:, :3] + equilibrium
    x = q @ B.T + z
    loads = k * x + damping * (response[:, 3:] @ B.T + dz)
    if warp is not None:
        if not 0 < warp <= rate:
            raise ValueError("Invalid diagonal stiffness")
        delta = (warp * 1000 - k) * z + (np.sqrt(warp / rate) - 1) * damping * dz
        loads += np.outer(delta @ diagonal, diagonal)
    if not np.isfinite(loads).all():
        raise ValueError("Non-finite wheel reaction")
    if save:
        OUT.mkdir(exist_ok=True, parents=True)
        np.savetxt(
            OUT / f"bump_{rate}_{offset}_{warp}.csv",
            np.c_[t, z[:, 3], q, loads],
            delimiter=",",
            header="time_s,bump_m,down_m,slope_x,slope_y,FL_N,FR_N,RL_N,RR_N",
            comments="",
            fmt="%.10g",
        )
    return {
        "stiffness_N_mm": rate,
        "diagonal_N_mm": rate if warp is None else warp,
        "offset_mm": [offset, offset / 2],
        "height_mm": height_mm,
        "speed_m_s": speed,
        "span_m": span,
        "dt_s": dt,
        "damping_Ns_m": damping,
        "initial_N": loads[0].tolist(),
        "static_factored_N": 1.5 * loads[0].max(),
        "dynamic_factored_N": 1.5 * loads.max(),
        "min_N": loads.min(),
        "peak_compression_mm": 1000 * x.max(),
        "peak_tilt_deg": np.degrees(np.linalg.norm(q[:, 1:], axis=1)).max(),
        "time_of_peak_s": t[np.argmax(loads.max(axis=1))],
        "contact_retained": bool(loads.min() > 0),
        "below_reference": bool(loads.min() > 0 and loads.max() * 1.5 <= 4100),
        "empty_to_gross_sag_mm": 500 * G / (4 * rate),
        "crate_delta_mm": 15 * G / (4 * rate),
    }


def evaluate():
    rows = []
    for k, x, h, v in product((100, 200, 400), (0, 40, 80), (1.0, 2.0), (0.25, 0.50)):
        rows.append(run(k, x, h, v, save=h == 2 and v == 0.5))
    linked = [
        run(200, x, h, v, save=h == 2 and v == 0.5, warp=40)
        for x, h, v in product((0, 40, 80), (1.0, 2.0), (0.25, 0.50))
    ]
    checks = [run(200, 40, 2, 0.5, dt=dt) for dt in (0.001, 0.0005, 0.00025)]
    return {
        "assumed_inertias_kgm2": M.diagonal()[1:].tolist(),
        "cg_m": H,
        "cases": rows,
        "linked": linked,
        "convergence": checks,
    }


if __name__ == "__main__":
    result = evaluate()
    (HERE / "suspension.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    for r in result["cases"]:
        if r["height_mm"] == 2 and r["speed_m_s"] == 0.5:
            print(
                r["stiffness_N_mm"],
                r["offset_mm"],
                *[
                    round(r[k], 2)
                    for k in (
                        "static_factored_N",
                        "dynamic_factored_N",
                        "peak_compression_mm",
                        "peak_tilt_deg",
                        "min_N",
                    )
                ],
            )
