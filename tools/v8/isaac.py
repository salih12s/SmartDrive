"""Create a portable, animated Z-up USD, then inspect and render it with Isaac Sim."""

import asyncio
import os
from urllib.request import urlopen
import json
import math
from pathlib import Path
import time
import traceback
from isaacsim import SimulationApp

MODE = os.environ.get('SMARTDRIVE_HALL_MODE', 'replay')
PORT = int(os.environ.get('SMARTDRIVE_HALL_PORT', '3018'))
app = SimulationApp(
    dict(
        headless=MODE != 'live',
        width=1440,
        height=900,
        renderer='RayTracedLighting',
        multi_gpu=False,
        limit_cpu_threads=6,
    )
)
from pxr import Usd, UsdGeom as G, UsdLux, Gf
import carb
import omni.kit.app
import omni.timeline
from omni.kit.viewport.utility import get_active_viewport
from isaacsim.core.experimental.utils import stage as stage_utils

HERE = Path(__file__).resolve().parent
STEP = 16  # 24 fps, 6x playback
ROOT = '/World/'
CAMERAS = {'overview': ((5, -21, 19), (0, 0, 0.5), 19, 11), 'aisle': ((-7, -4, 2.55), (1, 1, 0.6), 22, 19)}


def geometry(stage, root, parts):
    for i, (color, x, h, z, w, a, d, shape) in enumerate(parts):
        path = f'{root}/p{i}'
        if shape == 'box':
            part = G.Cube.Define(stage, path)
            part.CreateSizeAttr(1)
        else:
            part = G.Cylinder.Define(stage, path)
            part.CreateAxisAttr(dict(X='X', Y='Z', Z='Y')[shape])
            part.CreateRadiusAttr(0.5)
            part.CreateHeightAttr(1)
        part.AddTranslateOp().Set(Gf.Vec3d(x, -z, h))
        part.AddScaleOp().Set(Gf.Vec3f(w, d, a))
        part.CreateDisplayColorAttr([tuple((int(color[j : j + 2], 16) / 255) ** 2.2 for j in (0, 2, 4))])


def actor(stage, parts, name, kind):
    path = ROOT + name.replace('-', '_') + '_' + kind
    node = G.Xform.Define(stage, path)
    if kind == 'revf1':
        robot = G.Xform.Define(stage, path + '/CAD')
        robot.GetPrim().GetReferences().AddReference(str(HERE / 'robot/smartdrive_revf1.usda'))
        robot.GetPrim().GetVariantSet('Physics').SetVariantSelection('none')
        robot.AddTranslateOp().Set(Gf.Vec3d(0, 0, 0.08))
    else:
        geometry(stage, path, parts[kind])
    move = node.AddTranslateOp()
    yaw = node.AddRotateZOp()
    pitch = node.AddRotateXOp()
    vis = node.CreateVisibilityAttr()
    return move, yaw, pitch, vis


def author(data):
    frames = data['frames']
    parts = data['layout']['parts']
    stage = Usd.Stage.CreateInMemory()
    stage.SetDefaultPrim(G.Xform.Define(stage, '/World').GetPrim())
    G.SetStageUpAxis(stage, G.Tokens.z)
    G.SetStageMetersPerUnit(stage, 1)
    stage.SetTimeCodesPerSecond(24)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode((len(frames) - 1) * STEP)
    geometry(stage, ROOT + 'Factory', parts['floor'])
    # A signal changes mesh when it changes colour. Keep both meshes and sample visibility.
    for name, kind in sorted({(key, v[0]) for f in frames for key, v in f.items()}):
        move, yaw, pitch, vis = actor(stage, parts, name, kind)
        prev = None
        angle = 0
        for i, f in enumerate(frames):
            pose = f.get(name)
            show = bool(pose and pose[0] == kind)
            if prev != show:
                vis.Set('inherited' if show else 'invisible', i * STEP)
            prev = show
            if show:
                _, x, h, z, r, p = pose
                angle += math.remainder(r - angle, math.tau)
                move.Set(Gf.Vec3d(x, -z, h), i * STEP)
                yaw.Set(math.degrees(angle), i * STEP)
                pitch.Set(math.degrees(p), i * STEP)
    UsdLux.DomeLight.Define(stage, ROOT + 'Sky').CreateIntensityAttr(460)
    sun = UsdLux.DistantLight.Define(stage, ROOT + 'Sun')
    sun.CreateIntensityAttr(1650)
    sun.CreateAngleAttr(6)
    sun.AddRotateXYZOp().Set(Gf.Vec3f(26, -32, 0))
    for name, (eye, target, lens, _) in CAMERAS.items():
        cam = G.Camera.Define(stage, ROOT + name)
        cam.AddTransformOp().Set(
            Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1)).GetInverse()
        )
        cam.CreateFocalLengthAttr(lens)
        cam.CreateClippingRangeAttr(Gf.Vec2f(0.025, 150))
    if not stage.Flatten().Export(str(HERE / 'hall.usdc')):
        raise RuntimeError('USD export failed')


def fetch(path):
    with urlopen(f'http://127.0.0.1:{PORT}/api/{path}', timeout=3) as res:
        return json.load(res)


def mirror(stage, layout):
    # Keep the viewport read-only with respect to dispatch. Only update the local stage.
    viewport = get_active_viewport()
    viewport.camera_path = ROOT + 'overview'
    active = {}
    prev = {}
    tracks = []
    done = True
    old_tick = None
    poll = 0
    changed = 0
    interval = layout['interval']
    deadline = time.monotonic() + 45
    while app.is_running():
        now = time.monotonic()
        if MODE == 'check' and now > deadline:
            raise RuntimeError('Expected a running V8 console')
        if now >= poll:
            state = fetch('hall')
            if state.get('error'):
                raise RuntimeError(state['error'])
            poll = now + min(0.12, interval / 3)
            if state['tick'] != old_tick or state['poses'] != prev:
                poses = state['poses']
                for key in list(active):
                    if key not in poses or poses[key][0] != prev[key][0]:
                        stage.RemovePrim(active.pop(key)[0].GetAttr().GetPrim().GetPath())
                tracks = []
                for key, pose in poses.items():
                    if key not in active:
                        active[key] = actor(stage, layout['parts'], key, pose[0])
                    start = prev.get(key, pose) if old_tick == state['tick'] - 1 else pose
                    tracks.append((active[key], start, pose))
                old_tick = state['tick']
                prev = poses
                changed += 1
                started = now
                done = False
        if not done:
            a = min(1, (now - started) / interval)
            for (move, yaw, pitch, _), start, end in tracks:
                x, h, z, p = [start[i] + a * (end[i] - start[i]) for i in (1, 2, 3, 5)]
                r = start[4] + a * math.remainder(end[4] - start[4], math.tau)
                move.Set(Gf.Vec3d(x, -z, h))
                yaw.Set(math.degrees(r))
                pitch.Set(math.degrees(p))
            done = a == 1
        app.update()
        if MODE == 'check' and changed >= 12:
            if sum(key.startswith('AMR-') for key in active) != 6:
                raise RuntimeError('Missing live RevF1')
            (HERE / 'live.json').write_text(json.dumps(dict(frames=changed, robots=6, passed=True)))
            return


def main():
    data = (
        dict(frames=[{}], layout=fetch('layout'))
        if MODE != 'replay'
        else json.loads((HERE / 'trace.json').read_text())
    )
    author(data)
    opened, stage = stage_utils.open_stage(str(HERE / 'hall.usdc'))
    if not opened:
        raise RuntimeError('USD failed to open')
    if MODE != 'replay':
        return mirror(stage, data['layout'])
    samples = 0
    for i in range(1, 7):
        key = f'AMR-0{i}'
        robot = stage.GetPrimAtPath(ROOT + key.replace('-', '_') + '_revf1')
        if not any(p.IsA(G.Mesh) for p in Usd.PrimRange(robot, Usd.TraverseInstanceProxies())):
            raise RuntimeError(f'Missing CAD for {key}')
        for t, f in enumerate(data['frames']):
            _, x, h, z, *_ = f[key]
            if (
                robot.GetAttribute('xformOp:translate').Get(t * STEP) - Gf.Vec3d(x, -z, h)
            ).GetLength() > 1e-6:
                raise RuntimeError('Replay mismatch')
            samples += 1
    carb.settings.get_settings().set(
        '/persistent/app/viewport/Viewport/Viewport0/scene/cameras/visible', False
    )
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(
        'isaacsim.test.utils', True
    )
    from isaacsim.test.utils.image_capture import capture_viewport_screenshot_async

    viewport = get_active_viewport()
    viewport.set_texture_resolution((1440, 900))
    for name, (*_, tick) in CAMERAS.items():
        viewport.camera_path = ROOT + name
        omni.timeline.get_timeline_interface().set_current_time(tick * STEP / 24)
        for _ in range(28):
            app.update()
        task = asyncio.ensure_future(
            capture_viewport_screenshot_async(str(HERE / (name + '.png')), viewport_api=viewport)
        )
        deadline = time.monotonic() + 60
        while not task.done() and time.monotonic() < deadline:
            app.update()
        if not task.done() or not task.result():
            raise RuntimeError('Capture failed: ' + name)
    (HERE / 'isaac.json').write_text(
        json.dumps(
            dict(
                simulation='Isaac Sim kinematic replay',
                pose_checks=samples,
                cameras=list(CAMERAS),
                passed=True,
            )
        )
    )


try:
    main()
except BaseException:
    traceback.print_exc()
    app.close(exit_code=1)
    raise
else:
    app.close()
