"""Kinematic Mission Control replay in Isaac Sim. No PhysX actuation."""

import asyncio
import json
import math
import time
from pathlib import Path

from isaacsim import SimulationApp

app = SimulationApp(
    {"headless": True, "width": 1280, "height": 800, "multi_gpu": False, "limit_cpu_threads": 6}
)
import omni.kit.app
import omni.timeline
from isaacsim.core.experimental.utils import stage as stage_utils
from omni.kit.viewport.utility import get_active_viewport
from pxr import Gf, Usd, UsdLux
from pxr import UsdGeom as G

HERE = Path(__file__).parent
ROOT = "/World/"
STEP = 24


def color(mesh, hexcode):
    mesh.CreateDisplayColorAttr([tuple((v / 255) ** 2.2 for v in bytes.fromhex(hexcode))])


def geometry(stage, parent, parts):
    for i, (code, x, h, z, w, a, d, kind) in enumerate(parts):
        path = f"{parent}/part{i}"
        if kind == "box":
            shape = G.Cube.Define(stage, path)
            shape.CreateSizeAttr(1)
        else:
            shape = G.Cylinder.Define(stage, path)
            shape.CreateAxisAttr({"X": "X", "Y": "Z", "Z": "Y"}[kind])
            shape.CreateHeightAttr(1)
            shape.CreateRadiusAttr(0.5)
        shape.AddTranslateOp().Set(Gf.Vec3d(x, -z, h))
        shape.AddScaleOp().Set(Gf.Vec3f(w, d, a))
        color(shape, code)


def build(frames):
    parts = json.loads((HERE / "scene.json").read_text())
    stage = Usd.Stage.CreateNew(str(HERE / "M07.usdc"))
    stage.SetDefaultPrim(G.Xform.Define(stage, "/World").GetPrim())
    G.SetStageMetersPerUnit(stage, 1)
    G.SetStageUpAxis(stage, G.Tokens.z)
    stage.SetTimeCodesPerSecond(24)
    stage.SetEndTimeCode((len(frames) - 1) * STEP)
    geometry(stage, ROOT + "Factory", parts["floor"])
    actors = {}
    for name in frames[0]["traffic"]:
        path = ROOT + name
        node = G.Xform.Define(stage, path)
        actors[name] = node.AddTranslateOp()
        if name.startswith("fork"):
            node.AddRotateZOp().Set(0 if name == "fork1" else 180)
            geometry(stage, path, parts["fork"])
        else:
            geometry(stage, path, parts["worker"])
            for sign in (-1, 1):
                for limb, h, dx in (("leg", 0.875, 0.103), ("arm", 1.36, 0.267)):
                    anchor = path + "/" + limb + ("L" if sign == 1 else "R")
                    G.Xform.Define(stage, anchor).AddTranslateOp().Set((sign * dx, 0, h))
                    geometry(stage, anchor, parts[limb])
    robot = G.Xform.Define(stage, ROOT + "SSDriveM")
    pos = robot.AddTranslateOp()
    rot = robot.AddRotateZOp()
    lift = G.Xform.Define(stage, ROOT + "SSDriveM/Deck").AddTranslateOp()
    rack = G.Xform.Define(stage, ROOT + "Rack")
    rpos = rack.AddTranslateOp()
    rack.AddRotateZOp().Set(90.0)
    geometry(
        stage,
        ROOT + "Rack",
        [
            ("b88650", 0, 0.56, 0, 0.60, 0.50, 0.48, "box"),
            ("f2c967", 0, 0.56, 0, 0.086, 0.501, 0.481, "box"),
        ],
    )
    meshes = json.loads((HERE / "lifted.json").read_text())
    spins = []
    for i, (label, code, points, faces) in enumerate(meshes):
        if label in ("Foot", "Leg", "Slat", "Rail"):
            parent = "Rack"
        elif label in ("Grip", "Lift deck"):
            parent = "SSDriveM/Deck"
        else:
            parent = "SSDriveM"
        mesh = G.Mesh.Define(stage, f"{ROOT}{parent}/mesh{i}")
        if label in ("Tire", "Rim", "Hub", "Cap", "Center"):
            origin = (270 if points[0][0] > 0 else -270, 0, 70)
            mesh.AddTranslateOp().Set(tuple(v / 1000 for v in origin))
            spins.append(mesh.AddRotateYOp())
            points = [tuple(a - b for a, b in zip(pt, origin)) for pt in points]
        if label == "Post":
            mesh.AddTranslateOp().Set((0, 0, 0.202))
            post = mesh.AddScaleOp()
            for k, frame in enumerate(frames):
                post.Set((1, 1, 1 if frame["loaded"] else 7 / 62), k * STEP)
            points = [(x, y, z - 202) for x, y, z in points]
        mesh.CreatePointsAttr([tuple(v / 1000 for v in p) for p in points])
        mesh.CreateFaceVertexCountsAttr([3] * len(faces))
        mesh.CreateFaceVertexIndicesAttr([v for f in faces for v in f])
        mesh.CreateSubdivisionSchemeAttr("none")
        color(mesh, code)
    previous = 0.0
    spin = 0.0
    for i, f in enumerate(frames):
        t = i * STEP
        pos.Set((f["x"], f["y"], 0.023), t)
        # Back out of B and drive along the longitudinal axis under the rack.
        heading = 90.0 if f["loaded"] or f["state"] == "completed" and f["x"] == 0 else f["yaw"]
        if i:
            dx = f["x"] - frames[i - 1]["x"]
            dy = f["y"] - frames[i - 1]["y"]
            if math.isclose(abs(math.remainder(heading - previous, 360)), 180):
                heading = previous
            spin += math.degrees(
                (dx * math.cos(math.radians(heading)) + dy * math.sin(math.radians(heading))) / 0.07
            )
        for op in spins:
            op.Set(spin, t)
        previous += math.remainder(heading - previous, 360)
        rot.Set(previous, t)
        lift.Set((0, 0, 0 if f["loaded"] else -0.055), t)
        ry = f["y"] if f["loaded"] else (-3.75 if f["state"] == "completed" else 3.75)
        rpos.Set((0, ry, 0.023 if f["loaded"] else -0.007), t)
        for name, (x, y) in f["traffic"].items():
            actors[name].Set((x, -y, 0.02), t)
    UsdLux.DomeLight.Define(stage, ROOT + "Light").CreateIntensityAttr(550)
    sun = UsdLux.DistantLight.Define(stage, ROOT + "Sun")
    sun.CreateIntensityAttr(1800)
    sun.AddRotateXYZOp().Set(Gf.Vec3f(25, -32, 0))
    camera = G.Camera.Define(stage, ROOT + "Pilot")
    camera.AddTransformOp().Set(
        Gf.Matrix4d()
        .SetLookAt(Gf.Vec3d(-1.65, 2.10, 1.25), Gf.Vec3d(0, 0, 0.38), Gf.Vec3d(0, 0, 1))
        .GetInverse()
    )
    camera.CreateFocalLengthAttr(31)
    camera.CreateClippingRangeAttr((0.01, 100))
    stage.GetRootLayer().Save()
    return len(meshes)


def run():
    frames = json.loads((HERE / "mission.json").read_text())["frames"]
    count = build(frames)
    opened, stage = stage_utils.open_stage(str(HERE / "M07.usdc"))
    if not opened:
        raise RuntimeError("Cannot open replay")
    for i, f in enumerate(frames):
        xyz = stage.GetPrimAtPath(ROOT + "SSDriveM").GetAttribute("xformOp:translate").Get(i * STEP)
        if abs(xyz[0] - f["x"]) + abs(xyz[1] - f["y"]) > 1e-6:
            raise RuntimeError("Playback mismatch")
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(
        "isaacsim.test.utils", True
    )
    from isaacsim.test.utils.image_capture import capture_viewport_screenshot_async

    view = get_active_viewport()
    view.set_texture_resolution((1280, 800))
    view.camera_path = ROOT + "Pilot"
    middle = next(i for i, f in enumerate(frames) if f["loaded"] and f["y"] == 0)
    omni.timeline.get_timeline_interface().set_current_time(middle * STEP / 24)
    for _ in range(40):
        app.update()
    job = asyncio.ensure_future(
        capture_viewport_screenshot_async(str(HERE / "factory.png"), viewport_api=view)
    )
    deadline = time.monotonic() + 60
    while not job.done() and time.monotonic() < deadline:
        app.update()
    if not job.done() or not job.result():
        raise RuntimeError("Capture failed")
    (HERE / "isaac.json").write_text(
        json.dumps(
            {
                "poses": len(frames),
                "cad_meshes": count,
                "mode": "Isaac Sim kinematic replay",
                "frame": middle,
            },
            indent=2,
        )
    )


try:
    run()
except BaseException:
    import traceback

    traceback.print_exc()
    app.close(exit_code=1)
    raise
else:
    app.close()
