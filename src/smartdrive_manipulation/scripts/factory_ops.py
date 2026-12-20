"""A continuous Gazebo shift. Carry the same free part through three workcells."""
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import select
import subprocess
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix, get_package_share_path

import numpy as np

import delivery
import docking
import fiducial
import rgbd
from obstacle import ObstaclePlan

# Dock origins in the factory map, all facing east. The arm works to port.
STATIONS = {'A': (7, .05, -1.65), 'B': (12, 1.78, 2.40),
            'C': (23, -1.25, 1.67), 'D': (30, -1.85, -1.65)}
OPTICS = (.062, 2.74, .068)


def layout(out, dispatch=False):
    scene = ET.parse(out / 'scene.sdf')
    world = scene.find('world')
    factory = ET.parse(get_package_share_path('smartdrive_navigation') /
                       'worlds/smartdrive_factory.sdf').find('world')
    world.append(factory.find("plugin[@filename='gz-sim-imu-system']"))
    crossing = get_package_share_path('smartdrive_manipulation') / 'worlds/crossing.sdf'
    world.append(ET.parse(crossing).find('model'))
    if dispatch:
        # Conservative collision boxes for an autonomous forklift and a pedestrian.
        fork = world.find("model[@name='crossing']")
        for size in fork.findall('.//size'):
            size.text = '.44 .50 .8'
        person = deepcopy(fork)
        person.set('name', 'pedestrian')
        person.find('pose').text = '1.02 -3.15 .86 0 0 0'
        for size in person.findall('.//size'):
            size.text = '.32 .32 1.7'
        for color in person.findall('.//material/*'):
            color.text = '.8 .15 .28 1'
        world.append(person)
    obstacles = []
    for model in factory.findall('model'):
        if model.get('name') == 'ground_plane':
            continue
        body = model.find('link')
        for sensor in body.findall('sensor'):
            body.remove(sensor)
        x, y, *_ = map(float, model.findtext('pose').split())
        dx, dy, _ = map(float, body.findtext('collision/geometry/box/size').split())
        obstacles.append((x, y, dx, dy))
        world.append(model)
    robot = world.find("model[@name='smartdrive_v2']")
    _, home_x, home_y = STATIONS['D']
    robot.find('pose').text = f'{home_x} {home_y} .08 0 0 0'
    for link in robot.findall('link'):
        for sensor in link.findall('sensor'):
            if sensor.get('type') not in ('imu', 'gpu_lidar'):
                link.remove(sensor)
    table = world.find("model[@name='station']/link")
    shapes = list(table)
    for shape in shapes:
        table.remove(shape)
    camera = world.find("model[@name='overhead_rgbd']")
    world.remove(camera)
    cameras = {}
    for name in 'ABC':
        _, x, y = STATIONS[name]
        suffix = '' if name == 'A' else '_'+name.lower()
        geometry = {
            'tabletop': (0, .55, .66, .76, .36, .04),
            'pedestal': (0, .63, .32, .40, .18, .64),
            'barrier': (-.14, .57, .82, .04, .16, .28),
        }
        for template in shapes:
            shape = deepcopy(template)
            kind = shape.get('name')
            if kind in ('source', 'target'):
                if (kind == 'source') != (name == 'A'):
                    continue
                u, v, z = .16, .54, float(shape.findtext('pose').split()[2])
            else:
                u, v, z, dx, dy, dz = geometry[kind]
                shape.find('geometry/box/size').text = f'{dx} {dy} {dz}'
                if kind == 'pedestal' and shape.tag == 'collision':
                    obstacles.append((x+u, y+v, dx, dy))
            shape.set('name', kind+suffix)
            shape.find('pose').text = f'{x+u} {y+v} {z} 0 0 0'
            table.append(shape)
        if name == 'A':
            world.find("model[@name='workpiece']/pose").text = f'{x+.164} {y+.556} .704 0 0 0'
        if name != "C" or dispatch:
            device = deepcopy(camera)
            device.set('name', 'overhead_rgbd'+suffix)
            sensor = device.find('link/sensor')
            sensor.set('name', 'overhead'+suffix)
            topic = '/v25/rgbd_'+name.lower()
            sensor.find('topic').text = topic
            pose = (x, y+.55, 1.45, 0., math.pi/2, math.pi/2)
            device.find('pose').text = ' '.join(map(str, pose))
            cameras[name] = topic, pose
            world.append(device)
    fiducial.install(world, STATIONS.values(), *OPTICS)
    scene.write(out / 'scene.sdf', encoding='utf-8', xml_declaration=True)
    return cameras, obstacles


def pulse(nav, distance=0., angle=0.):
    """Bounded differential-drive pulse. Remeasure after each manoeuvre."""
    # Give the passive casters time to swivel on short corrections.
    speed = .015 if abs(distance) < .015 else .055
    rate = .08 if abs(angle) < .08 else .4
    n = max(1, math.ceil(max(abs(distance)/speed, abs(angle)/rate)/.02))
    for _ in range(n):
        nav.tick(distance/(.02*n), angle/(.02*n))
    nav.brake()


def visual_stop(nav, out, name, report):
    code, x, y = STATIONS[name]
    reader = fiducial.Reader()
    prefix = f"{report['action']}-{name}"

    def read():
        images = report.setdefault('observations', [])
        pose, stamp = reader.measure(nav.physics, code, out/f'tag-{prefix}-{len(images)}.png',
                                     advance=nav.brake, calibration=OPTICS)
        images.append({'pose': pose, 'stamp_ns': stamp})
        print('Marker', name, [round(v, 4) for v in pose], flush=True)
        return pose

    try:
        for _ in range(9):
            dx, dy, yaw = read()
            if math.hypot(dx, dy) > .17 or abs(yaw) > .17:
                raise rgbd.NoTarget('outside_capture_zone')
            if math.hypot(dx, dy) <= .0035 and abs(yaw) <= .012:
                break
            # Go back a little if a side correction would need a sharp turn.
            if abs(dy) > .0027 and dx > -.065:
                pulse(nav, distance=-.085-dx)
                dx, dy, yaw = read()
            # Recompute the angle even if reversing has already reduced the
            # lateral error. A small residual here otherwise grows on approach.
            heading = math.atan2(-dy, -dx) if dx <= -.04 else 0.
            if abs(heading-yaw) > .004:
                pulse(nav, angle=heading-yaw)
            if abs(dx) > .0006:
                pulse(nav, distance=-dx/math.cos(heading))
            if abs(heading) > .004:
                pulse(nav, angle=-heading)
        else:
            raise rgbd.NoTarget('alignment_failed')
        reason = docking.dwell(replace(nav.brake(), x=dx, y=dy, yaw=yaw) for _ in range(26))
        if reason:
            raise rgbd.NoTarget(reason)
        final = read()
        if math.dist(final[:2], (dx, dy)) > .0015 or abs(final[2]-yaw) > .01:
            raise rgbd.NoTarget('marker_drift')
        state = replace(nav.brake(), x=final[0], y=final[1], yaw=final[2])
        if state.rejection():
            raise rgbd.NoTarget(state.rejection())
        report.update(marker=code, verified_tick=int(state.tick),
                      position_error_mm=round(math.hypot(state.x, state.y)*1000, 3))
        pose = replace(state, x=x+state.x, y=y+state.y)
        nav.seed(pose.x, pose.y, pose.yaw)
        return docking.DockFrame(pose)
    finally:
        reader.close()


def execute(nav, plan, pickup):
    action, expected = ('PICK', 'LOADED') if pickup else ('PLACE', 'PLACED')
    rows = ''.join(' '.join(map(str, (phase, *q)))+'\n' for phase, q in plan)
    process = nav.physics
    process.stdin.write(f'{action}\n{len(plan)}\n'+rows)
    process.stdin.flush()
    if not select.select([process.stdout], [], [], 75)[0]:
        raise RuntimeError(f'{action} timeout')
    if process.stdout.readline().split() != [expected, str(int(nav.state.tick)+len(plan)+20)]:
        raise RuntimeError(f'{action} failed or incomplete')
    nav.brake()


def handle(nav, arm, names, camera, calibration, report, frame, reject, cursor=(0, 0)):
    out, name = nav.out, report['station']
    _, x, y = STATIONS[name]
    pickup = camera is not None
    if pickup:
        topic, pose = camera
        capture = out/name
        capture.mkdir(exist_ok=True)
        sensor = rgbd.Camera((report['verified_tick']+400)*1_000_000, topic=topic)

        def advance():
            state = nav.brake()
            if state.speed > .003 or abs(state.omega) > .01:
                raise reject('moved_during_scan')

        image = sensor.capture(nav.physics, capture, advance)
        # Limit orange segmentation to the tabletop footprint. Other vehicles
        # can enter the camera frustum but cannot be picked off the floor.
        rgb, depth, intrinsics = image
        v, u = np.ogrid[:rgb.shape[0], :rgb.shape[1]]
        scale = pose[2]-calibration[2]-calibration[1]
        outside = ((abs(u+.5-intrinsics[2])*scale > .38*intrinsics[0]) |
                   (abs(v+.5-intrinsics[5])*scale > .18*intrinsics[4]))
        image = (np.where(outside[..., None], np.uint8(0), rgb), depth, intrinsics)
        locate = rgbd.locate
        vision = os.environ.get('SMARTDRIVE_VISION')
        if vision in ('learned', 'deep'):
            from functools import partial
            from workpiece import detect
            locate = partial(detect, classifier='deep' if vision == 'deep' else 'qda')
        report['vision'] = locate(*image, pose, *calibration[1:], zone=(x+.08, x+.28, y+.43, y+.62))
        target = report['vision']['center_m']
    else:
        target = (x+.16, y+.54, .704)
    point = frame.local(target)
    planner = ObstaclePlan(out, arm, names, calibration[1], point, point,
                           frame, '' if name == 'A' else '_'+name.lower())
    plan = delivery.make_plan(arm, planner, point, pickup, reject)
    first = int(nav.state.tick)//20
    report['first_arm_tick'] = 20*(first+1)
    execute(nav, plan, pickup)
    rows = delivery.trace(out, cursor)
    first -= cursor[0]
    if first < 0 or len(rows)+cursor[0] != int(nav.state.tick)//20:
        raise RuntimeError("trace cursor out of sync")
    samples = rows[first:first+len(plan)//20]
    if len(samples) != len(plan)//20:
        raise RuntimeError('incomplete arm trace')
    audit = {'checks': {}}
    planner.audit(samples, audit)
    report['planning'] = dict(planner.report, planner='Quintic interpolation')
    if not audit['passed'] or any(float(r['left_cmd']) or float(r['right_cmd']) for r in samples):
        raise reject('arm_audit_failed')
    report['end_tick'] = int(nav.state.tick)
    if pickup:
        if float(rows[-1]['part_z']) < .804 or rows[-1]['stowed'] != '1':
            raise reject('grip_failed')
    else:
        errors = [math.dist([float(r['part_'+k]) for k in 'xyz'], target) for r in samples[-25:]]
        report['placement_error_mm'] = round(1000*max(errors), 3)
        if max(errors) > .01 or not all(r['stowed'] == '1' and r['phase'] == 'parked'
                                         for r in samples[-10:]):
            raise reject('placement_failed')
    return rows


def audit_load(rows, pickup, dropoff, offset=0):
    start = pickup['end_tick']//20-1-offset
    end = dropoff['first_arm_tick']//20-1-offset
    transit = rows[start:end]
    distance = sum(float(r['speed'])*.02 for r in transit)
    turn = sum(abs(float(r['yaw_rate']))*.02 for r in transit)
    lift = min(float(r['part_z']) for r in transit)-.704
    dropoff.update(loaded_travel_m=round(distance, 3), loaded_turn_rad=round(turn, 3),
                   minimum_loaded_lift_mm=round(lift*1000, 3))
    return (distance >= 2.9 and turn >= math.pi/2 and lift >= .1
            and all(r['stowed'] == '1' and max(abs(float(r['roll'])), abs(float(r['pitch']))) <= .01
                    for r in transit))


def shift(nav, arm, names, cameras, calibration, metrics, reject):
    checks = metrics['checks']
    for action, name in [('pick', 'A'), ('place', 'B'), ('pick', 'B'), ('place', 'C'), ('park', 'D')]:
        stop = {'station': name, 'action': action, 'paths': [], 'goal': STATIONS[name][1:]}
        metrics['stations'].append(stop)
        print(action, name, flush=True)
        if name == 'B' and action == 'place':
            stop['paths'].append(nav.go(1.78, -1.18, math.pi/2))
        if name != 'B' or action != 'pick':
            stop['paths'].append(nav.go(*STATIONS[name][1:]))
        frame = visual_stop(nav, nav.out, name, stop)
        if action == 'park':
            break
        rows = handle(nav, arm, names, cameras[name] if action == 'pick' else None,
                      calibration, stop, frame, reject)
        if action == 'pick':
            pickup = stop
        else:
            checks['delivery_'+pickup['station']+name] = audit_load(rows, pickup, stop)
            if not all(checks.values()):
                raise reject('loaded_transit_failed')
            metrics['completed_jobs'] += 1
    rows = delivery.trace(nav.out)
    checks.update(crossing_stop=any(1.2 < float(r['cart_travel']) < 1.7 and float(r['speed']) < .003
                                    for r in rows) and float(rows[-1]['cart_travel']) >= 3.,
                  no_contact=int(rows[-1]['pedestal_contact_ticks']) == int(rows[-1]['barrier_contact_ticks']) == 0,
                  returned=rows[-1]['stowed'] == '1' and stop['station'] == 'D',
                  live_sensors=all(n > 0 for n in nav.counts.values()))
    metrics.update(duration_s=float(rows[-1]['time']), passed=all(checks.values()),
                   stale_stop_samples=nav.stale_stops)


def run(args, prepare, write_plan, names, reject):
    from factory_nav import FactoryNav
    out = (args.output or Path('build/v2/factory')).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out/'scene.sdf').exists() and (out/'robot.urdf').exists():
        for name in ('result.json', 'replay.html', 'trace.csv', 'paths.json', 'nav2.log'):
            (out/name).unlink(missing_ok=True)
        for path in out.glob('tag-*-*.png'):
            path.unlink()
        for station in ('A', 'B'):
            for name in ('camera.json', 'rgb.png', 'depth.png', 'depth.npy'):
                (out/station/name).unlink(missing_ok=True)
    os.environ['GZ_PARTITION'] = f'smartdrive_factory_{os.getpid()}'
    arm, _, _, calibration = prepare(out, (0., 0.), True, False, 'obstacle', True, factory=True)
    cameras, obstacles = layout(out)
    write_plan(out/'scan.txt', [('brake', delivery.STOW)])
    exe = Path(get_package_prefix('smartdrive_manipulation'))/'lib/smartdrive_manipulation/bench_physics'
    metrics = {'scenario': 'factory', 'passed': False, 'checks': {}, 'stations': [], 'completed_jobs': 0}
    with subprocess.Popen([exe, out/'scene.sdf', out/'scan.txt', out/'trace.csv', '--mobile'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as physics:
        try:
            with ExitStack() as stack:
                nav = FactoryNav(stack, out, physics, STATIONS['D'][1:], obstacles)
                metrics['samples'] = nav.counts
                metrics['lidar_stops'] = nav.holds
                shift(nav, arm, names, cameras, calibration, metrics, reject)
        except (rgbd.NoTarget, reject, RuntimeError) as error:
            metrics.update(reason=str(error), passed=False)
        finally:
            if physics.poll() is None:
                physics.communicate('HOLD\n', timeout=15)
            if physics.returncode:
                metrics.update(passed=False)
            (out/'result.json').write_text(json.dumps(metrics, indent=2, allow_nan=False)+'\n')
    print({k: v for k, v in metrics.items() if k != 'stations'})
    return 0 if metrics['passed'] else 1
