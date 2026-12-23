"""Generate independent M-02 worlds and run the headless Gazebo fixture."""

import json
import subprocess

from ..study import M01, M01_TARE, ROOT, check_load
from .model import P, control, sizing, world

OUTPUT = ROOT / "build/ssdrive_family/m02"


def cases():
    for gross in M01["gross_cases_kg"]:
        if check_load("M", gross):
            yield f"straight_{gross}", gross, (0, 0), 0.50, 1
    yield "offset_500", 500, (0.08, 0.04), 0.50, 1
    yield "high_500", 500, (0, 0), 0.90, 1
    yield "return_40", M01_TARE, (0, 0), 0, -1


def run():
    for name, gross, offset, height, direction in cases():
        print("Gazebo", name, flush=True)
        folder = OUTPUT / name
        folder.mkdir(parents=True, exist_ok=True)
        cfg = control(gross, direction)
        (folder / "control.json").write_text(json.dumps(cfg, indent=2))
        (folder / "world.sdf").write_text(world(gross, offset, height))
        subprocess.run([OUTPUT / "fixture", folder], check=True, timeout=120)


def report():
    from .evaluate import evaluate

    results = {}
    for name, gross, offset, height, direction in cases():
        folder = OUTPUT / name
        if json.loads((folder / "control.json").read_text()) != control(gross, direction) or (
            folder / "world.sdf"
        ).read_text() != world(gross, offset, height):
            raise ValueError(f"Simulation inputs changed for {name}, rerun the experiment")
        results[name] = {
            "direction": direction,
            "gross_kg": gross,
            "goods_offset_m": offset,
            "goods_height_m": height if gross > M01_TARE else 0,
            "sizing": sizing(gross),
            "measured": evaluate(folder / "trace.csv", gross, direction),
        }
    loaded = results["straight_500"]["measured"]["estimated_pack_wh"]
    returned = results["return_40"]["measured"]["estimated_pack_wh"]
    data = {
        "geometry": M01,
        "assumptions": P,
        "drive_options_nm": {str(watts): sizing(500, watts)["max_nm"] for watts in (200, 250)},
        "estimated_500_return_wh": round(loaded + returned, 5),
        "excluded_kg": [v for v in M01["gross_cases_kg"] if not check_load("M", v)],
        "cases": results,
    }
    path = OUTPUT / "results.json"
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(path)
    if not all(case["measured"]["passed"] for case in results.values()):
        raise SystemExit("Check failed, see results.json")


if __name__ == "__main__":
    run()
    report()
