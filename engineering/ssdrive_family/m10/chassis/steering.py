"""Replay both pivot channels. No change to the 90 Nm experimental controller."""

import json
import math

import numpy as np

from .. import validation as m
from .departure import HERE

# Harmonic Drive CSG/CSF Gear Units, tables pp. 126 and 129, conventional 2UH.
URL = "https://www.harmonicdrive.net/_hd/content/documents/CSG-CSF_GearUnits.pdf"
OPTIONS = [("CSG-25-100-2UH", 107, 52, 87, 204), ("CSG-32-100-2UH", 138, 62, 178, 433)]


def measure(s):
    if (
        s.ndim != 2
        or s.shape[1] != 9
        or not np.isfinite(s).all()
        or not np.allclose(np.diff(s[:, 0]), 0.001)
    ):
        raise ValueError("Incomplete pivot log")
    rates = np.gradient(s[:, 1:3], 0.001, axis=0)
    moment = s[:, 3:5]
    idx = np.unravel_index(abs(moment).argmax(), moment.shape)
    return {
        "max_Nm": abs(moment[idx]),
        "time_s": s[idx[0], 0],
        "pivot": ("front", "rear")[idx[1]],
        "max_rms_Nm": np.sqrt(np.mean(moment**2, axis=0)).max(),
        "max_rad_s": abs(rates).max(),
        "peak_output_W": abs(moment * rates).max(),
    }


def evaluate():
    runs = {}
    before = json.loads((m.HERE / "gazebo.json").read_text())["results"]
    for name in m.CASES:
        data = np.loadtxt(m.OUT / name / "steering.csv", delimiter=",", skiprows=1)
        r = measure(data)
        if len(data) != before[name]["samples"] or not math.isclose(
            r["max_Nm"], before[name]["steer_peak_Nm"]
        ):
            raise ValueError(name)
        runs[name] = r
    peak = max(v["max_Nm"] for v in runs.values()) * 1.5
    rms = max(v["max_rms_Nm"] for v in runs.values()) * 1.5
    speed = max(v["max_rad_s"] for v in runs.values()) * 100 * 60 / math.tau
    options = [
        {
            "part": name,
            "outside_mm": diam,
            "length_mm": length,
            "rated_Nm_at_2000rpm": rated,
            "repeated_peak_Nm": repeat,
            "reserve_radial_side_mm": (115 - diam) / 2,
            "reserve_axial_remaining_mm": 94 - length,
            "rated_minus_peak_Nm": rated - peak,
            "rated_minus_rms_Nm": rated - rms,
            "repeated_minus_peak_Nm": repeat - peak,
        }
        for name, diam, length, rated, repeat in OPTIONS
    ]
    return {
        "data_sheet": URL,
        "factor": 1.5,
        "cases": runs,
        "peak_design_Nm": peak,
        "rms_design_Nm": rms,
        "input_rpm": speed,
        "input_Nm_75pct": peak / (100 * 0.75),
        "actuator_margin_Nm": m.STEER_NM - peak,
        "candidates": options,
    }


if __name__ == "__main__":
    result = evaluate()
    (HERE / "steering.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print({k: round(v, 4) for k, v in result.items() if isinstance(v, float)})
