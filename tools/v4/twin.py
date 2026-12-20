"""Bake an audited lane trace into a read-only USD animation of the RevF1 fleet."""

import json
import math


def export(directory):
    from pxr import Gf, Usd, UsdGeom as G, UsdPhysics as P

    data = json.loads((directory / 'trace.json').read_text())
    frames = data['frames']
    pitch = data['pitch_m']
    stage = Usd.Stage.Open(str(directory / 'revf1-fleet.usdc'))
    stage.SetTimeCodesPerSecond(24)
    interval = 24 * data['tick_seconds']
    duration = (len(frames) - 1) * interval
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(duration)
    # The timeline visualizes measured scheduler states. Leave the source articulation intact.
    for prim in stage.Traverse():
        if prim.HasAPI(P.RigidBodyAPI):
            P.RigidBodyAPI(prim).CreateRigidBodyEnabledAttr(False)

    def box(name, xyz, size, color):
        b = G.Cube.Define(stage, '/World/' + name)
        b.CreateSizeAttr(1.0)
        b.CreateDisplayColorAttr([color])
        b.AddTranslateOp().Set(Gf.Vec3d(*xyz))
        b.AddScaleOp().Set(Gf.Vec3f(*size))
        return b

    def xyz(pos):
        return ((pos[0] - 3) * pitch, (2 - pos[1]) * pitch, 0.08)

    for x in [-pitch, pitch]:
        for n in range(3):
            box(f'Rack{int(x + 2)}_{n}', (x, 0, 0.21 + 0.41 * n), (0.80, 1.38, 0.39), (0.18, 0.33, 0.52))
    for i in range(3):
        for side in (0, 4):
            x, y, _ = xyz((1 + 2 * i, side))
            box(
                f'Station{i}_{side}',
                (x, y, 0.003),
                (0.92, 0.92, 0.006),
                (0.09, 0.5, 0.44) if side else (0.23, 0.47, 0.78),
            )
    for i in range(3):
        root = f'/World/AMR{i + 1}'
        base = G.Xformable(stage.GetPrimAtPath(root))
        pos = base.GetOrderedXformOps()[0]
        yaw = base.AddRotateZOp()
        wheels = [
            stage.GetPrimAtPath(root + '/Geometry/' + 'base_link/' + side + '_wheel_link').GetAttribute(
                'xformOp:orient'
            )
            for side in ('left', 'right')
        ]
        marker = box(f'AMR{i + 1}/LoadIndicator', (0, 0.123, 0.74), (0.048,) * 3, (1.0, 0.48, 0.04))
        visibility = marker.CreateVisibilityAttr()
        heading = 0.0
        spin = [0.0, 0.0]
        pos.Set(Gf.Vec3d(*xyz(frames[0][i])), 0)
        yaw.Set(0.0, 0)
        visibility.Set('invisible', 0)
        for tick, (a, b) in enumerate(zip(frames, frames[1:])):
            start = tick * interval
            turn = start + interval * 0.35
            end = start + interval
            a, b = a[i], b[i]
            if a[3] != b[3]:
                visibility.Set('inherited' if b[3] else 'invisible', end)
            if a[:2] == b[:2]:
                continue
            angle = math.atan2(a[1] - b[1], b[0] - a[0])
            change = math.remainder(angle - heading, math.tau)
            yaw.Set(math.degrees(heading), start)
            heading += change
            yaw.Set(math.degrees(heading), turn)
            pos.Set(Gf.Vec3d(*xyz(a)), turn)
            pos.Set(Gf.Vec3d(*xyz(b)), end)
            for w, op in enumerate(wheels):
                for t0, t1, dist in [(start, turn, change * (w - 0.5) * 0.52), (turn, end, pitch)]:
                    # Sample below half a turn to avoid quaternion aliasing.
                    for k in range(9):
                        phi = spin[w] + k / 8 * dist / 0.08
                        op.Set(Gf.Quatf(math.cos(phi / 2), 0, math.sin(phi / 2), 0), t0 + (t1 - t0) * k / 8)
                    spin[w] += dist / 0.08
    dest = directory / 'factory-replay.usdc'
    stage.Flatten().Export(str(dest))
    # Reopen the exported layer and check every recorded center and load indicator.
    check = Usd.Stage.Open(str(dest))
    for i in range(3):
        root = f'/World/AMR{i + 1}'
        position = check.GetPrimAtPath(root).GetAttribute('xformOp:translate')
        visible = check.GetPrimAtPath(root + '/LoadIndicator').GetAttribute('visibility')
        for tick, frame in enumerate(frames):
            t = tick * interval
            if (
                math.dist(position.Get(t), xyz(frame[i])) > 1e-6
                or (visible.Get(t) == 'inherited') != frame[i][3]
            ):
                raise RuntimeError(f'USD mismatch at {root}, tick {tick}')
    report = dict(poses_checked=len(frames) * 3, seconds=duration / 24, passed=True)
    (directory / 'replay.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report, flush=True)
