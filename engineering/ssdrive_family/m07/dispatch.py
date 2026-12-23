"""An isolated V8 Mission Control session for the M pilot, with the V8 traffic reservations."""

import json
import math
import sys

from ..study import FAMILY, M01, ROOT, cycle

sys.path.insert(0, str(ROOT / "mission-control/fleet"))
import engine
import hall_layout as hall
import hall_scene

OUT = ROOT / "build/ssdrive_family/m07"


def dispatch(gross):
    cycle(gross)
    size = [max(x, y) + 60 for x, y in zip(FAMILY["M"]["carrier_mm"], M01["chassis_mm"])]
    sweep = math.hypot(*size) / 1000
    if sweep > hall.DIAMETER:
        raise ValueError("M footprint exceeds V8 reservations")
    state = engine.initial(hall=True)
    robot = state["robots"][0]
    state.update(robots=[robot], running=True)
    robot["name"] = "SSDrive-M"
    job = engine.submit(state, "B", "Y")
    job["gross_kg"] = gross
    frames = []
    for i in range(90):
        x, y = hall.world(robot["pos"])
        dx, dy = robot.get("heading", (1, 0))
        traffic = {k: hall.world(pos) for k, pos in hall.traffic(i)}
        frames.append(
            {
                "x": x,
                "y": -y,
                "yaw": math.degrees(math.atan2(-dy, dx)),
                "loaded": robot["loaded"],
                "state": job["state"],
                "traffic": traffic,
            }
        )
        if robot["job"] is None and job["state"] == "completed":
            break
        engine.step(state, traffic=hall.reservations(i))
    else:
        raise RuntimeError("Dispatch timed out")
    if robot["pos"] != robot["home"] or robot["loaded"] or robot["delivered"] != 1:
        raise ValueError("Incomplete transfer")
    return {
        "gross_kg": gross,
        "sweep_m": sweep,
        "traffic_gap_m": state["traffic_gap"],
        "frames": frames,
        "events": state["events"],
        "loaded_m": robot["loaded_m"],
        "total_m": robot["distance"],
    }


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    data = dispatch(500)
    (OUT / "mission.json").write_text(json.dumps(data, indent=2) + "\n")
    (OUT / "scene.json").write_text(json.dumps(hall_scene.layout()["parts"]))
    print(data["events"], data["loaded_m"], data["traffic_gap_m"])
