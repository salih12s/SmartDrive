"""Single-world Gazebo A → B transport with two independent visual stops."""
from copy import deepcopy
import csv
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import select
import subprocess
import sys
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix

import docking
import fiducial
import rgbd
from obstacle import ObstaclePlan, interpolate
from station_nav import navigate

DISTANCE = 1.6
STOW = (math.pi/2, *docking.STOWED[1:5], math.pi/2, .042, .042)
HELD = (*STOW[:6], .018, .018)
TARGET = (DISTANCE - .18, .52, .704)


def layout(out, wrong):
    scene = ET.parse(out / 'scene.sdf')
    world = scene.find('world')
    table = world.find("model[@name='station']/link")
    # Two side-facing benches. Both are part of the same physical world.
    for shape in list(table):
        name = shape.get('name')
        x, y, z = map(float, shape.findtext('pose').split()[:3])
        dx, dy, dz = shape.findtext('geometry/box/size').split()
        shape.find('geometry/box/size').text = f'{dy} {dx} {dz}'
        if name == 'target':
            shape.find('pose').text = ' '.join(map(str, (*TARGET[:2], z, 0, 0, 0)))
        elif name == 'source':
            shape.find('pose').text = f'.18 .52 {z} 0 0 0'
        else:
            if name == 'pedestal':
                x = .63  # Place the support under the far edge of each bench.
            offset = -.14 if name == 'barrier' else 0.
            shape.find('pose').text = f'{offset} {x} {z} 0 0 0'
            second = deepcopy(shape)
            second.set('name', name + '_b')
            second.find('pose').text = f'{DISTANCE-offset} {x} {z} 0 0 0'
            table.append(second)
    world.find("model[@name='workpiece']/pose").text = '.164 .556 .704 0 0 0'
    camera = world.find("model[@name='overhead_rgbd']/pose")
    camera.text = '0 .55 1.45 0 1.5707963267948966 1.5707963267948966'
    fiducial.install(world, [(9 if wrong else 7, 0.), (12, DISTANCE)])
    scene.write(out / 'scene.sdf', encoding='utf-8', xml_declaration=True)
    return tuple(map(float, camera.text.split()))


def visual_stop(physics, out, code, x, start, report):
    report.update(navigate(out, physics, x, start))
    reader = fiducial.Reader()
    try:
        for attempt in range(4):
            pose, stamp = reader.measure(physics, code, out / f'tag-{code}-{attempt}.png')
            report.setdefault('observations', []).append({'pose': pose, 'stamp_ns': stamp})
            dx, dy, yaw = pose
            if not (-.04 <= dx <= .004 and abs(dy) <= .004 and abs(yaw) <= docking.YAW_LIMIT):
                raise rgbd.NoTarget('outside_capture_zone')
            if abs(dx) <= .0015:
                break
            if dx > 0 or attempt == 3:
                raise rgbd.NoTarget('alignment_failed')
            # Bounded correction followed by an independent optical remeasurement.
            for _ in range(min(65, round((-dx-.0006)/.00048))):
                docking.step(physics, 'dock', .024)

        def parked():
            # Use marker pose, not simulator X/Y/yaw, for the station gate.
            return replace(docking.step(physics, 'brake'), x=dx, y=dy, yaw=yaw)
        reason = docking.dwell(parked() for _ in range(26))
        if reason:
            raise rgbd.NoTarget(reason)
        final, stamp = reader.measure(physics, code, out / f'tag-{code}-verified.png')
        if math.dist(final[:2], pose[:2]) > .001 or abs(final[2]-yaw) > .005:
            raise rgbd.NoTarget('marker_drift')
        state = replace(parked(), x=final[0], y=final[1], yaw=final[2])
        if state.rejection():
            raise rgbd.NoTarget(state.rejection())
        report.update(marker=code, verified_tick=int(state.tick), stamp_ns=stamp,
                      station_pose=[x+state.x, state.y, state.yaw],
                      position_error_mm=round(math.hypot(state.x, state.y)*1000, 3))
        return docking.DockFrame(replace(state, x=x+state.x))
    finally:
        reader.close()


def make_plan(arm, planner, point, pickup, reject):
    # Joint interpolation for free space, strictly vertical for table contact.
    high = (*point[:2], point[2]+.12)
    hover = arm.solve(*high, .042 if pickup else .018)
    plan = [('unfold' if pickup else 'extend', STOW if pickup else HELD)]

    def joint(phase, goal):
        plan.extend((phase, q) for q in interpolate([plan[-1][1], goal], planner.scene))

    def line(phase, z0, z1, gap0, gap1, count):
        for i in range(1, count+1):
            u = i/count
            s = u**3 * (10-15*u+6*u*u)
            plan.append((phase, arm.solve(*point[:2], z0+(z1-z0)*s, gap0+(gap1-gap0)*s)))

    joint(plan[0][0], hover)
    # Keep every phase aligned with 50 Hz telemetry.
    plan.extend([plan[-1]]*99)
    z = point[2] + (0 if pickup else .002)
    gap, end = hover[-1], .018 if pickup else .042
    line('approach' if pickup else 'lower', high[2], z, gap, gap, 1200)
    line('grip' if pickup else 'release', z, z, gap, end, 500)
    line('lift' if pickup else 'retract', z, high[2], end, end, 1200)
    joint('carry' if pickup else 'fold', HELD if pickup else STOW)
    plan.extend([('loaded', HELD) if pickup else ('parked', STOW)] * 600)
    return planner.plan(plan, reject)


def execute(physics, out, plan, pickup):
    path = out / ('pickup.txt' if pickup else 'dropoff.txt')
    with path.open('w') as f:
        for phase, q in plan:
            print(phase, *q, file=f)
    if pickup:
        physics.stdin.write(f'PICK\n{len(plan)}\n' + path.read_text())
        physics.stdin.flush()
        if not select.select([physics.stdout], [], [], 60)[0]:
            raise RuntimeError('pickup timeout')
        if not physics.stdout.readline().startswith('LOADED '):
            raise RuntimeError('pickup or load verification failed')
    else:
        physics.communicate(f'ARM\nEXECUTE {len(plan)}\n' + path.read_text(), timeout=70)
        if physics.returncode:
            raise RuntimeError('delivery failed')


def trace(out, cursor=(0, 0)):
    with (out / 'trace.csv').open() as f:
        reader = csv.DictReader(f)
        if cursor[1]:
            # The physics worker is paused at the preceding verified release.
            reader.fieldnames = next(reader.reader)
            f.seek(cursor[1])
        rows = list(reader)
    if not rows or any(abs(float(r['time'])-.02*i) > 1e-6 or
                       any(not math.isfinite(float(v)) for k, v in r.items() if k != 'phase')
                       for i, r in enumerate(rows, cursor[0]+1)):
        raise RuntimeError('missing or invalid delivery trace')
    return rows


def run(args, prepare, write_plan, names, reject):
    scenario = 'wrong-tag' if args.wrong_tag else 'delivery'
    out = (args.output or Path('build/v2') / scenario).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'robot.urdf').exists() and (out / 'scene.sdf').exists():
        for name in ('result.json', 'approach.json', 'approach_b.json', 'pickup.txt',
                     'dropoff.txt', 'trace.csv', 'replay.html', 'loaded.json', 'paths.json',
                     'camera.json', 'rgb.png', 'depth.png', 'depth.npy'):
            (out / name).unlink(missing_ok=True)
        for path in out.glob('tag-*-*.png'):
            path.unlink()
    os.environ['GZ_PARTITION'] = f'smartdrive_delivery_{os.getpid()}'
    arm, _, _, calibration = prepare(out, (0., 0.), True, False, 'obstacle', True)
    pose = layout(out, args.wrong_tag)
    exe = Path(get_package_prefix('smartdrive_manipulation'))/'lib/smartdrive_manipulation/bench_physics'
    write_plan(out/'scan.txt', [('brake', STOW)])
    metrics = {'scenario': scenario, 'passed': False, 'checks': {}, 'stations': []}
    with subprocess.Popen([exe, out/'scene.sdf', out/'scan.txt', out/'trace.csv', '--mobile'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as physics:
        try:
            delivery(physics, out, arm, names, pose, calibration, metrics, args.dispatch, reject)
        except (rgbd.NoTarget, reject) as error:
            if physics.poll() is None:
                physics.communicate('HOLD\n', timeout=15)
            if physics.returncode:
                raise RuntimeError('hold failed') from error
            metrics.update(reason=str(error), passed=False)
        finally:
            if physics.poll() is None:
                physics.kill()
                physics.wait()
    text = json.dumps(metrics, indent=2, allow_nan=False)
    (out/'result.json').write_text(text+'\n')
    print(text)
    return 2 if 'reason' in metrics else 0 if metrics['passed'] else 1


def delivery(physics, out, arm, names, pose, calibration, metrics, dispatch, reject):
    start = (docking.START_X, 0., 0.)
    checks = metrics['checks']
    for index, (code, x) in enumerate(((7, 0.), (12, DISTANCE))):
        pickup = index == 0
        station = {}
        metrics['stations'].append(station)
        frame = visual_stop(physics, out, code, x, start, station)
        start = station['station_pose']
        if pickup:
            camera = rgbd.Camera((station['verified_tick']+400)*1_000_000)

            def advance():
                state = docking.step(physics, 'scan')
                if state.speed > .003 or abs(state.omega) > .01:
                    raise reject('moved_during_scan')

            image = camera.capture(physics, out, advance)
            metrics['vision'] = rgbd.locate(*image, pose, *calibration[1:], zone=(.08, .28, .43, .62))
            point = frame.local(metrics['vision']['center_m'])
        else:
            point = frame.local(TARGET)
        planner = ObstaclePlan(out, arm, names, calibration[1], point, point,
                               frame, '' if pickup else '_b')
        plan = make_plan(arm, planner, point, pickup, reject)
        first = len(trace(out))
        station['first_arm_tick'] = 20*(first+1)
        execute(physics, out, plan, pickup)
        rows = trace(out)
        samples = rows[first:first+len(plan)//20]
        if len(samples) != len(plan)//20:
            raise RuntimeError('incomplete arm trace')
        audit = {'checks': {}}
        planner.audit(samples, audit)
        # Both legs use prechecked joint moves. Only the obstacle experiment
        # invokes OMPL to search for detours.
        station['planning'] = dict(planner.report, planner='Quintic interpolation')
        checks[f'clear_{code}'] = audit['passed'] and all(
            float(r['left_cmd']) == float(r['right_cmd']) == 0 for r in samples)
        if not checks[f'clear_{code}']:
            raise reject('arm_audit_failed')
        if pickup:
            checks['gripped'] = rows[-1]['stowed'] == '1' and float(rows[-1]['part_z']) >= .804
            if not checks['gripped']:
                raise reject('grip_failed')
            loaded = len(rows)-1
            if dispatch:
                (out/'loaded.json').write_text(json.dumps(station))
                if not select.select([sys.stdin], [], [], 15)[0] or sys.stdin.readline() != 'DELIVER\n':
                    raise reject('delivery_not_authorized')
    transit = rows[loaded:first]
    error = math.dist([float(rows[-1]['part_'+k]) for k in 'xyz'], TARGET)
    travel = float(transit[-1]['base_x'])-float(transit[0]['base_x'])
    lift = min(float(r['part_z']) for r in transit)-TARGET[2]
    checks.update(loaded_drive=travel >= DISTANCE-.01 and lift >= .1
                  and all(r['stowed'] == '1' and abs(float(r['roll'])) <= .01
                          and abs(float(r['pitch'])) <= .01 for r in transit),
                  no_contact=int(rows[-1]['pedestal_contact_ticks']) == int(rows[-1]['barrier_contact_ticks']) == 0,
                  placed=all(math.dist([float(r['part_'+k]) for k in 'xyz'], TARGET) <= .01
                             for r in rows[-25:]),
                  released_and_parked=all(r['stowed'] == '1' and r['phase'] == 'parked'
                                          for r in rows[-10:]))
    metrics.update(passed=all(checks.values()), duration_s=float(rows[-1]['time']),
                   placement_error_mm=round(error*1000, 3), loaded_travel_mm=round(travel*1000, 3),
                   minimum_loaded_lift_mm=round(lift*1000, 3))
