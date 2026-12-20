#!/usr/bin/env python3
"""Run an isolated V2 experiment. Only Gazebo receives joint commands."""
import argparse
from copy import deepcopy
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix, get_package_share_path
import xacro


PACKAGE = 'smartdrive_manipulation'
JOINTS = ('shoulder_pan', 'shoulder_pitch', 'elbow_pitch', 'forearm_roll',
          'wrist_pitch', 'tool_roll', 'left_finger', 'right_finger')
STEP = 0.001
OPEN, CLOSED = 0.042, 0.018  # half gap in m, closed setpoint compresses the pads
LIFT = 0.120
INSPECTION = (.43, -.105, .855, OPEN)
ALIGN_MS = 2200


class MotionRejected(ValueError):
    """The requested tool path is outside the simulated arm's limits."""


def origin(robot, joint):
    element = robot.find(f"joint[@name='{joint}']/origin")
    return tuple(map(float, element.get('xyz').split()))


class Arm:
    """Elbow-up solution for the V2 bench, tool down and pads parallel to world X."""

    def __init__(self, robot):
        self.base_z = -origin(robot, 'base_footprint_joint')[2]
        self.shoulder_z = self.base_z + sum(
            origin(robot, j)[2] for j in ('mast_mount', 'shoulder_pan', 'shoulder_pitch'))
        self.upper = origin(robot, 'elbow_pitch')[0]
        self.forearm = origin(robot, 'forearm_roll')[0] + origin(robot, 'wrist_pitch')[0]
        self.tool = origin(robot, 'tool_roll')[0] + origin(robot, 'tool_center')[0]
        self.limits = []
        for name in JOINTS:
            limit = robot.find(f"joint[@name='{name}']/limit")
            self.limits.append(tuple(float(limit.get(k)) for k in ('lower', 'upper', 'velocity')))

    def solve(self, x, y, z, gap):
        radius = math.hypot(x, y)
        height = z + self.tool - self.shoulder_z
        a, b = self.upper, self.forearm
        cosine = (radius**2 + height**2 - a*a - b*b) / (2*a*b)
        if not -1 <= cosine <= 1 or radius < 1e-6:
            raise MotionRejected(f'Unreachable or singular tool target: {(x, y, z)}')
        pan = math.atan2(y, x)
        elbow = math.acos(cosine)
        shoulder = -math.atan2(height, radius) - math.atan2(b*math.sin(elbow),
                                                           a + b*math.cos(elbow))
        wrist = math.pi/2 - shoulder - elbow
        # With the tool pointing down, rolling by pan cancels base yaw.
        return (pan, shoulder, elbow, 0., wrist, pan, gap, gap)

    def check(self, target, previous):
        for name, q, old, (lo, hi, speed) in zip(JOINTS, target, previous, self.limits, strict=True):
            if not lo <= q <= hi or abs(q - old) > speed * STEP:
                raise MotionRejected(f'{name} outside position or speed limits: {q}')


def trajectory(arm, source, target, vision=False):
    sx, sy, sz = source
    tx, ty, tz = target
    start = (sx, sy, sz + LIFT, OPEN)
    path = [
        ('ready', 400, start),
        ('approach', 1200, (sx, sy, sz, OPEN)),
        ('grip', 500, (sx, sy, sz, CLOSED)),
        ('lift', 1200, (sx, sy, sz + LIFT, CLOSED)),
        ('transfer', 2200, (tx, ty, tz + LIFT, CLOSED)),
        ('lower', 1200, (tx, ty, tz + 0.002, CLOSED)),
        ('release', 500, (tx, ty, tz + 0.002, OPEN)),
        ('retract', 1200, (tx, ty, tz + LIFT, OPEN)),
        ('settle', 600, (tx, ty, tz + LIFT, OPEN)),
    ]
    if vision:
        path[:1] = [('ready', 400, INSPECTION), ('align', ALIGN_MS, start)]
        start = INSPECTION
    previous = arm.solve(*start)
    for phase, steps, end in path:
        # Reject an unreachable endpoint before checking interpolation speeds.
        arm.solve(*end)
        for tick in range(1, steps + 1):
            u = tick / steps
            s = u*u*u * (10 - 15*u + 6*u*u)
            q = arm.solve(*(a + (b-a)*s for a, b in zip(start, end, strict=True)))
            arm.check(q, previous)
            yield phase, q
            previous = q
        start = end


def prepare(output, offset, vision, empty, barrier=None, mobile=False, factory=False):
    share = get_package_share_path(PACKAGE)
    xml = xacro.process_file(str(share / 'urdf/smartdrive_v2.urdf.xacro'),
                             mappings={'sensors': 'true' if factory else 'false'}).toxml()
    model = ET.fromstring(xml)
    if factory:
        # Factory simulation uses low-drag passive swivels. At a 12 mm trail
        # the stock damping can stall a swivel during an in-place turn.
        for side in ('front', 'rear'):
            model.find(f"joint[@name='{side}_caster_swivel_joint']/dynamics").set('damping', '.002')
        xml = ET.tostring(model, encoding='unicode')
    if barrier:
        # The V1 caster forks have box visuals only. Include those boxes in
        # both the planning and physics models without changing the V1 URDF.
        for side in ('front', 'rear'):
            fork = model.find(f"link[@name='{side}_caster_link']")
            if fork.find('collision') is None:
                collision = ET.SubElement(fork, 'collision')
                for tag in ('origin', 'geometry'):
                    collision.append(deepcopy(fork.find('visual/' + tag)))
        xml = ET.tostring(model, encoding='unicode')
    urdf = output / 'robot.urdf'
    urdf.write_text(xml)
    arm = Arm(model)
    robot = ET.fromstring(subprocess.check_output(['gz', 'sdf', '-p', urdf])).find('model')
    scene = ET.parse(share / 'worlds/bench.sdf')
    world = scene.find('world')
    if mobile:
        from docking import mobile_scene
        mobile_scene(world, robot, arm.base_z)
    else:
        ET.SubElement(robot, 'pose').text = f'0 0 {arm.base_z} 0 0 0'
        anchor = ET.SubElement(robot, 'joint', name='bench_anchor', type='fixed')
        ET.SubElement(anchor, 'parent').text = 'world'
        ET.SubElement(anchor, 'child').text = 'base_link'
    if float(world.findtext('physics/max_step_size')) != STEP:
        raise ValueError('Unexpected physics step')
    world.append(robot)
    workpiece = world.find("model[@name='workpiece']")
    pose = workpiece.find('pose')
    initial = list(map(float, pose.text.split()))
    initial[0] += offset[0]
    initial[1] += offset[1]
    pose.text = ' '.join(map(str, initial))
    half = float(workpiece.findtext('link/collision/geometry/box/size').split()[2]) / 2

    def station(name):
        xyz = world.findtext(f"model[@name='station']/link/visual[@name='{name}']/pose")
        x, y, z = map(float, xyz.split()[:3])
        return x, y, z + half

    source, target = station('source'), station('target')
    if empty:
        world.remove(workpiece)
    if barrier:
        from obstacle import add_barrier
        add_barrier(world, barrier == 'blocked')
    calibration = None
    if vision:
        camera = ET.parse(share / 'worlds/overhead.sdf').find('model')
        world.append(camera)
        calibration = (tuple(map(float, camera.findtext('pose').split())), 2*half,
                       target[2] - half)
        sensors = ET.SubElement(world, 'plugin', filename='gz-sim-sensors-system',
                                name='gz::sim::systems::Sensors')
        ET.SubElement(sensors, 'render_engine').text = 'ogre2'
        ET.SubElement(ET.SubElement(world, 'scene'), 'ambient').text = '0.95 0.95 0.95 1'
        light = ET.SubElement(world, 'light', name='key', type='directional')
        ET.SubElement(light, 'direction').text = '0 0 -1'
        ET.SubElement(light, 'diffuse').text = '0.9 0.9 0.9 1'
        ET.SubElement(light, 'specular').text = '0 0 0 1'
        ET.SubElement(light, 'cast_shadows').text = 'false'
        for material in world.findall("model/link/visual/material"):
            if material.find('ambient') is None and material.find('diffuse') is not None:
                ET.SubElement(material, 'ambient').text = material.findtext('diffuse')
    scene.write(output / 'scene.sdf', encoding='utf-8', xml_declaration=True)
    return arm, source, target, calibration


def write_plan(path, samples):
    with path.open('w') as stream:
        print(*JOINTS, file=stream)
        for phase, q in samples:
            print(phase, *q, file=stream)


def observe(exe, out, arm, target, calibration, barrier=None, dock=None):
    import rgbd

    planner = frame = None
    mobile = dock is not None
    if mobile:
        import docking
    else:
        camera = rgbd.Camera()
    write_plan(out / 'scan.txt', [('scan', docking.STOWED if mobile else arm.solve(*INSPECTION))])
    command = [exe, out / 'scene.sdf', out / 'scan.txt', out / 'trace.csv',
               '--mobile' if mobile else '--observe']
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE if mobile else None,
                          text=True) as physics:
        try:
            advance = None
            if mobile:
                frame = docking.arrive(physics, out, dock, MotionRejected)
                # Rendering starts on subscription. Let Ogre warm up at the station.
                camera = rgbd.Camera(earliest_ns=(dock['verified_tick'] + 400) * 1_000_000)

                def advance():
                    docking.verify_parked(physics, dock, MotionRejected)

            image = camera.capture(physics, out, advance)
            detection = rgbd.locate(*image, *calibration)
            source = detection['center_m']
            if mobile:
                source, target = frame.local(source), frame.local(target)
            # Only the camera locates the cube. The dock uses an ideal base tracker.
            plan = list(trajectory(arm, source, target, vision=True))
            if barrier:
                from obstacle import ObstaclePlan
                planner = ObstaclePlan(out, arm, JOINTS, calibration[1], source, target, frame)
                if mobile:
                    plan = list(docking.with_stow(plan, planner.scene))
                plan = planner.plan(plan, MotionRejected)
            if mobile:
                advance()
            write_plan(out / 'commands.txt', plan)
            body = (out / 'commands.txt').read_text().split('\n', 1)[1]
            start = 'ARM\n' if mobile else ''
            physics.communicate(start + f'EXECUTE {len(plan)}\n' + body, timeout=80)
        except (rgbd.NoTarget, MotionRejected) as error:
            physics.communicate('HOLD\n', timeout=15)
            if physics.returncode:
                raise RuntimeError('Gazebo failed while holding inspection pose')
            if mobile:
                dock.update(status='held', reason=str(error))
            return {'status': 'held', 'reason': str(error)}, planner
        finally:
            if physics.poll() is None:
                physics.kill()
                physics.wait()
        if physics.returncode:
            raise RuntimeError(f'Gazebo failed with exit code {physics.returncode}')
    return {'status': 'executed', **detection}, planner


def evaluate(rows, source, target, vision=False, planner=None, dock=None):
    def xyz(row):
        return tuple(float(row['part_' + k]) for k in 'xyz')

    if not rows or not all(math.isfinite(float(v)) for r in rows
                           for k, v in r.items() if k != 'phase'):
        raise ValueError('Empty or non-finite Gazebo telemetry')
    transfer = [xyz(r) for r in rows if r['phase'] == 'transfer']
    release = [float(r['palm_z']) for r in rows if r['phase'] == 'release']
    rest = [xyz(r) for r in rows if r['phase'] == 'settle']
    expected = 450 + (ALIGN_MS // 20 if vision else 0)
    transfer_count = 110
    if planner:
        expected = (planner.report['checked_samples'] + (dock['last_station_tick'] if dock else 0)) // 20
        transfer_count = planner.report['legs']['transfer']['steps'] // 20
    if (len(rows) != expected or len(transfer) != transfer_count or len(release) != 25 or len(rest) != 30
            or any(abs(float(r['time']) - i * .020) > 1e-6 for i, r in enumerate(rows, 1))):
        raise ValueError('Incomplete 50 Hz telemetry')
    raised = min(p[2] for p in transfer) - source[2]
    error = math.dist(xyz(rows[-1]), target)
    drift = max(math.dist(p, xyz(rows[-1])) for p in rest)
    opened = min(float(rows[-1][j]) for j in JOINTS[-2:]) > 0.038
    retreat = float(next(r for r in reversed(rows) if r['phase'] == 'settle')['palm_z']) - release[-1]
    checks = {
        'lifted_during_transfer': raised >= 0.100,
        'placed_at_target': error <= 0.010,
        'released': opened,
        'retracted': retreat >= 0.100,
        'settled': drift <= 0.001,
    }
    return {'passed': all(checks.values()), 'checks': checks,
            'minimum_transfer_lift_mm': round(1000*raised, 3),
            'placement_error_mm': round(1000*error, 3),
            'palm_retreat_mm': round(1000*retreat, 3),
            'settling_drift_mm': round(1000*drift, 3),
            'duration_s': float(rows[-1]['time'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--miss', action='store_true', help='Open-loop 80 mm miss control.')
    mode.add_argument('--vision', action='store_true', help='Measure the cube before moving.')
    mode.add_argument('--obstacle', dest='barrier', action='store_const', const='obstacle',
                      help='Use RGB-D and MoveIt to avoid a station barrier.')
    mode.add_argument('--blocked', dest='barrier', action='store_const', const='blocked',
                      help='Verify that a full-width barrier prevents execution.')
    mode.add_argument('--factory', action='store_true', help='Continuous A to B to C factory shift.')
    mode.add_argument('--delivery', action='store_true', help='Autonomous two-station transport.')
    mode.add_argument('--wrong-tag', action='store_true', help='Reject an unexpected floor marker.')
    parser.add_argument('--dispatch', action='store_true', help='Wait for Mission Control after pickup.')
    mode.add_argument('--dock', dest='mobile', action='store_const', const='dock',
                      help='Navigate, verify the stop, transfer the cube and stow again.')
    mode.add_argument('--dock-short', dest='mobile', action='store_const', const='dock-short',
                      help='Stop short of the station and verify the arm stays stowed.')
    parser.add_argument('--offset-mm', nargs=2, type=float, metavar=('DX', 'DY'),
                        help='Displace the test piece in vision mode (default 80 0).')
    parser.add_argument('--empty', action='store_true', help='Vision test with no workpiece.')
    args = parser.parse_args()
    if args.dispatch and args.factory:
        if not args.output or args.empty or args.offset_mm:
            parser.error('Factory dispatch requires an output directory and a single workpiece')
        from factory_dispatch import run
        return run(args, prepare, write_plan, JOINTS, MotionRejected)
    if args.dispatch and not args.delivery:
        parser.error('--dispatch requires --delivery or --factory')
    if args.factory:
        from factory_ops import run
        if args.empty or args.offset_mm:
            parser.error('Factory uses a fixed workpiece')
        return run(args, prepare, write_plan, JOINTS, MotionRejected)
    if args.delivery or args.wrong_tag:
        from delivery import run
        if args.empty or args.offset_mm:
            parser.error('Delivery uses a fixed two-station scene')
        return run(args, prepare, write_plan, JOINTS, MotionRejected)
    if args.mobile:
        args.barrier = 'obstacle'
    if args.barrier:
        args.vision = True
        os.environ['ROS_AUTOMATIC_DISCOVERY_RANGE'] = 'OFF'
    if (args.empty or args.offset_mm) and not args.vision:
        parser.error('--empty and --offset-mm require --vision')
    if args.offset_mm and (args.empty or not all(map(math.isfinite, args.offset_mm))):
        parser.error('Use finite offsets with a workpiece present')
    scenario = args.mobile or args.barrier or ('empty' if args.empty else 'vision' if args.vision else
                'miss' if args.miss else 'nominal')
    directory = 'bench' if scenario == 'nominal' else scenario
    out = (args.output or Path('build/v2') / directory).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = out / 'result.json'
    # Discard stale evidence only when reusing a previous bench run directory.
    if (out / 'scene.sdf').exists() and (out / 'robot.urdf').exists():
        for filename in ('result.json', 'commands.txt', 'trace.csv', 'replay.html',
                         'camera.json', 'rgb.png', 'depth.npy', 'depth.png', 'scan.txt', 'paths.json',
                         'approach.json', 'nav2.yaml', 'nav2.log'):
            (out / filename).unlink(missing_ok=True)
    os.environ['GZ_PARTITION'] = f'smartdrive_v2_{os.getpid()}'
    offset = args.offset_mm or ((80, 0) if args.miss or args.vision else (0, 0))
    arm, source, target, calibration = prepare(out, [v/1000 for v in offset],
                                               args.vision, args.empty, args.barrier, bool(args.mobile))
    exe = Path(get_package_prefix(PACKAGE)) / 'lib' / PACKAGE / 'bench_physics'
    planner = None
    dock = {'goal_x_m': -.12 if args.mobile == 'dock-short' else 0.} if args.mobile else None
    if args.vision:
        detection, planner = observe(exe, out, arm, target, calibration, args.barrier, dock)
    else:
        write_plan(out / 'commands.txt', trajectory(arm, source, target))
        subprocess.run([exe, out / 'scene.sdf', out / 'commands.txt', out / 'trace.csv'],
                       check=True, timeout=60)
    with (out / 'trace.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    if args.vision and detection['status'] == 'held':
        if rows and (not dock or any(r['stowed'] != '1' or r['phase'] not in
                                    ('drive', 'dock', 'brake', 'scan') for r in rows)):
            raise RuntimeError('Unexpected motion telemetry during hold')
        if dock:
            metrics = {'passed': False, 'arm_motion_samples': 0, 'base_samples': len(rows)}
        else:
            metrics = {'passed': False, 'vision': detection, 'motion_samples': 0}
    else:
        metrics = evaluate(rows, source, target, args.vision, planner, dock)
        if planner:
            start = dock['last_station_tick'] // 20 if dock else 0
            planner.audit(rows[start:], metrics)
        if dock:
            import docking
            docking.audit(rows, dock, metrics)
        if args.vision:
            actual = [float(rows[0]['part_' + axis]) for axis in 'xyz']
            detection['error_mm'] = round(1000 * math.dist(actual, detection['center_m']), 3)
            metrics['vision'] = detection
    metrics['scenario'] = scenario
    if dock:
        metrics['docking'] = dock
    if planner:
        metrics['planning'] = planner.report
    text = json.dumps(metrics, indent=2, allow_nan=False)
    result.write_text(text + '\n')
    print(text)
    if args.vision and detection['status'] == 'held':
        return 2
    return 0 if metrics['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
