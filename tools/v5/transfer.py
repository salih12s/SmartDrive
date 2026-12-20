"""Simultaneous friction-grasp deliveries on three articulated RevF1 robots."""

import json
import math
from pathlib import Path
import sys
import time
import traceback

HZ = 240
RADIUS = 0.54
HEIGHT = 0.704
START = -1.0
END = 0.50
OPEN = 0.042
GRIP = 0.018


def posture(z, gap):
    # Fixed overhead approach with the arm extending toward the left of the base.
    h = z + 0.150 - 0.785
    a, b = 0.36, 0.32
    elbow = math.acos((RADIUS**2 + h**2 - a * a - b * b) / (2 * a * b))
    shoulder = -math.atan2(h, RADIUS) - math.atan2(b * math.sin(elbow), a + b * math.cos(elbow))
    return [math.pi / 2, shoulder, elbow, 0.0, math.pi / 2 - shoulder - elbow, math.pi / 2, gap, gap]


def run(app, local, out, mirror):
    import omni.physx
    from pxr import UsdGeom as G, UsdPhysics as P, Gf, UsdShade
    import mechanics

    stage, robots = mechanics.assemble(app, local)
    rubber = UsdShade.Material.Define(stage, '/World/Materials/Pad')
    surface = P.MaterialAPI.Apply(rubber.GetPrim())
    surface.CreateStaticFrictionAttr(1.20)
    surface.CreateDynamicFrictionAttr(1.05)

    def bind(prim):
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(rubber, materialPurpose='physics')

    def box(path, center, size, color):
        shape = G.Cube.Define(stage, '/World/' + path)
        shape.CreateSizeAttr(1.0)
        shape.AddTranslateOp().Set(Gf.Vec3d(*center))
        shape.AddOrientOp().Set(Gf.Quatf(1.0))
        shape.AddScaleOp().Set(Gf.Vec3f(*size))
        shape.CreateDisplayColorAttr([color])
        P.CollisionAPI.Apply(shape.GetPrim())
        return shape.GetPrim()

    targets = []
    for i, (root, _, _) in enumerate(robots):
        y = 2.0 * i - 2.0 + RADIUS
        for label, x in [('Source', START), ('Target', END)]:
            box(label + str(i), (x, y, 0.66), (0.60, 0.30, 0.04), (0.25, 0.4, 0.6))
            box(label + str(i) + 'Foot', (x, y, 0.32), (0.28, 0.24, 0.64), (0.22, 0.24, 0.32))
        part = box('Part' + str(i), (START, y, HEIGHT), (0.048,) * 3, (1.0, 0.52, 0.07))
        P.RigidBodyAPI.Apply(part)
        P.MassAPI.Apply(part).CreateMassAttr(0.08)
        bind(part)
        for side in ('left', 'right'):
            bind(stage.GetPrimAtPath(root + '/Arm/' + side + '_pad/shape1'))
        targets.append((END, y, HEIGHT))
    app.update()
    physics = omni.physx.get_physx_interface()
    physics.start_simulation()
    tick = 0
    min_height = [10.0] * 3
    distances = [0.0] * 3
    errors = [0.0] * 3
    last = [None] * 3
    min_spacing = 10.0
    q = mechanics.STOW
    snapshots = []

    def sample(phase):
        nonlocal min_spacing
        cache = G.XformCache()

        def pos(path):
            return list(cache.GetLocalToWorldTransform(stage.GetPrimAtPath(path)).ExtractTranslation())

        rows = []
        for i, (root, _, _) in enumerate(robots):
            p = pos('/World/Part' + str(i))
            base = pos(root + '/Geometry/base_link')
            tool = pos(root + '/Arm/gripper_link/tool0')
            gap = math.dist(pos(root + '/Arm/left_pad'), pos(root + '/Arm/right_pad')) - 0.012
            if not all(map(math.isfinite, base + tool + p + [gap])) or abs(base[2] - 0.08) > 0.025:
                raise RuntimeError(f'Unstable chassis {i} at {tick}: {base}')
            if phase == 'drive':
                min_height[i] = min(min_height[i], p[2] - HEIGHT)
                if p[2] < HEIGHT + 0.10 or math.dist(p, tool) > 0.025 or not 0.042 < gap < 0.053:
                    raise RuntimeError(f'Grip lost on robot {i} at {tick}: {p}, {tool}, {gap}')
                if last[i]:
                    distances[i] += math.dist(last[i][:2], p[:2])
                last[i] = p
            if phase == 'verify':
                errors[i] = max(errors[i], math.dist(targets[i], p))
                if gap < 0.075:
                    raise RuntimeError('gripper not open')
            for other in rows:
                min_spacing = min(min_spacing, math.dist(base[:2], other['base'][:2]))
            rows.append(dict(base=base, tool=tool, part=p, gap=gap))
        return rows

    def motion(phase, seconds, goal=None):
        nonlocal tick, q
        count = round(seconds * HZ)
        goal = q if goal is None else goal
        for n in range(1, count + 1):
            u = n / count
            a = u * u * (3 - 2 * u)
            for i, (_, drives, wheels) in enumerate(robots):
                if phase == 'drive':
                    # Trapezoidal profile, with equal acceleration and braking ramps.
                    v = (END - START) / (seconds - 1) * min(1.0, n / HZ, (count - n) / HZ)
                    # Close the final approach loop on each simulated load at 20 Hz.
                    remaining = (count - n) / HZ
                    if remaining < 1 and last[i] is not None:
                        error = END - last[i][0] - 0.5 * v * remaining
                        v = max(-0.04, min(0.20, v + 3 * error)) * min(1.0, remaining / 0.10)
                    for wheel in wheels:
                        wheel.Set(math.degrees(v / 0.08))
                elif goal != q:
                    for (attr, scale), x, y in zip(drives, q, goal):
                        attr.Set((x + (y - x) * a) * scale)
            physics.update_simulation(1 / HZ, tick / HZ)
            physics.update_transformations(False, True, False)
            tick += 1
            if n % 12 == 0 or n == count:
                rows = sample(phase)
                frame = dict(tick=tick, phase=phase, robots=rows)
                snapshots.append(frame)
                if n % 48 == 0 or n == count:
                    tmp = mirror / 'latest.tmp'
                    tmp.write_text(
                        json.dumps(
                            dict(**frame, source='transfer', at=time.time(), stamp=tick / HZ), allow_nan=False
                        )
                    )
                    # Windows may temporarily deny rename while WSL has the file open.
                    for attempt in range(20):
                        try:
                            tmp.replace(mirror / 'latest.json')
                            break
                        except PermissionError:
                            if attempt == 19:
                                raise
                            time.sleep(0.01)
        q = goal
        print(
            phase,
            [[round(x, 4) for x in (*r['base'], *r['part'], *r['tool'], r['gap'])] for r in rows],
            flush=True,
        )

    motion('settle', 0.6)
    motion('approach', 2.0, posture(0.85, OPEN))
    motion('down', 1.5, posture(0.701, OPEN))
    motion('close', 0.6, posture(0.701, GRIP))
    motion('lift', 1.6, posture(0.86, GRIP))
    motion('drive', 10.0)
    motion('stop', 0.5)
    motion('lower', 1.6, posture(0.704, GRIP))
    motion('release', 0.6, posture(0.704, OPEN))
    motion('clear', 1.5, posture(0.85, OPEN))
    motion('stow', 2.0, mechanics.STOW)
    motion('verify', 0.6)
    result = dict(
        engine='Isaac Sim PhysX',
        hz=HZ,
        seconds=tick / HZ,
        min_spacing_m=min_spacing,
        loaded_m=distances,
        min_lift_m=min_height,
        max_error_m=errors,
        passed=min(distances) > 1.4 and max(errors) < 0.010 and min_spacing > 0.90,
    )
    print(result, flush=True)
    (out / 'transfer.json').write_text(json.dumps(result, indent=2) + '\n')
    (out / 'physics.json').write_text(json.dumps(snapshots, separators=(',', ':')))
    if not result['passed']:
        raise RuntimeError('Delivery checks failed')


if __name__ == '__main__':
    from isaacsim import SimulationApp

    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    mirror = Path(sys.argv[1])
    app = SimulationApp({'headless': True, 'multi_gpu': False, 'limit_cpu_threads': 6})
    try:
        run(app, here, here, mirror)
    except Exception:
        traceback.print_exc()
        raise
    finally:
        app.close()
