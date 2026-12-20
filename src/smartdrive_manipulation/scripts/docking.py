"""Free-chassis Gazebo approach and station interlocks for the V2 arm."""
from copy import deepcopy
from dataclasses import dataclass
import math
import select
import xml.etree.ElementTree as ET


START_X = -1.4
STOWED = (0., -2.05, 2.5, 0., math.pi/2 - .45, 0., .042, .042)
STOP_TICKS = 500  # 500 ms verified at 50 Hz
POSITION_LIMIT = .004
YAW_LIMIT = .015


def mobile_scene(world, robot, height):
    ET.SubElement(robot, 'pose').text = f'{START_X} 0 {height} 0 0 0'
    ground = ET.SubElement(world, 'model', name='ground')
    ET.SubElement(ground, 'static').text = 'true'
    link = ET.SubElement(ground, 'link', name='floor')
    shape = ET.SubElement(link, 'collision', name='floor')
    plane = ET.SubElement(ET.SubElement(shape, 'geometry'), 'plane')
    ET.SubElement(plane, 'normal').text = '0 0 1'
    ET.SubElement(plane, 'size').text = '12 12'
    table = world.find("model[@name='station']/link[@name='table']")
    pedestal = deepcopy(table.find("visual[@name='pedestal']"))
    pedestal.tag = 'collision'
    pedestal.remove(pedestal.find('material'))
    table.append(pedestal)


@dataclass(frozen=True)
class State:
    tick: float
    x: float
    y: float
    z: float
    roll: float
    pitch: float
    yaw: float
    speed: float
    omega: float
    left: float
    right: float
    left_cmd: float
    right_cmd: float
    contacts: float
    stowed: float

    def rejection(self):
        if not all(math.isfinite(n) for n in vars(self).values()):
            return 'invalid_feedback'
        if self.stowed != 1 or self.contacts:
            return 'drive_interlock'
        if math.hypot(self.x, self.y) > POSITION_LIMIT or abs(self.yaw) > YAW_LIMIT:
            return 'outside_dock'
        if max(abs(self.roll), abs(self.pitch)) > .01 or abs(self.z - .08) > .002:
            return 'base_tilt'
        if not 0 <= self.speed <= .003 or abs(self.omega) > .01 or self.left_cmd or self.right_cmd:
            return 'base_moving'
        return None


def step(physics, phase, linear=0., angular=0.):
    # RevF1 differential drive. Keep all commands on this process's Gazebo pipe.
    left, right = (linear - .26*angular)/.08, (linear + .26*angular)/.08
    if not (abs(left) <= 8 and abs(right) <= 8):
        raise RuntimeError('drive command outside limits')
    print(phase, left, right, file=physics.stdin, flush=True)
    if not select.select([physics.stdout], [], [], 20)[0]:
        raise RuntimeError('Gazebo drive feedback timeout')
    reply = physics.stdout.readline()
    if not reply.startswith('STATE '):
        raise RuntimeError(f'Gazebo drive feedback missing: {reply!r}')
    state = State(*map(float, reply[6:].split(',')))
    if not all(math.isfinite(n) for n in vars(state).values()) or state.contacts or state.stowed != 1:
        raise RuntimeError('invalid mobile feedback or lost drive interlock')
    return state


class DockFrame:
    """Station to parked base transform. Z stays relative to the floor."""

    def __init__(self, pose):
        self.x, self.y = pose.x, pose.y
        self.c, self.s = math.cos(pose.yaw), math.sin(pose.yaw)

    def local(self, point):
        x, y, z = point
        x, y = x - self.x, y - self.y
        return [self.c*x + self.s*y, self.c*y - self.s*x, z]

    def world(self, point):
        x, y, z = point
        return [self.x + self.c*x - self.s*y, self.y + self.s*x + self.c*y, z]

    def box(self, center, size):
        # Conservative axis-aligned bounds of the rotated station geometry.
        x, y, z = size
        c, s = abs(self.c), abs(self.s)
        return self.local(center) + [c*x + s*y, c*y + s*x, z]


def dwell(samples):
    """Allow only consecutive, stationary observations inside the dock."""
    start = previous = None
    reason = 'short_dwell'
    for state in samples:
        if previous is not None and state.tick - previous != 20:
            return 'missing_feedback'
        previous = state.tick
        reason = state.rejection()
        if reason:
            start = None
        elif start is None:
            start = state.tick
        elif state.tick - start >= STOP_TICKS:
            return None
    return reason or 'short_dwell'


def arrive(physics, out, report, reject):
    from station_nav import navigate

    report.update(navigate(out, physics, report['goal_x_m']))
    # The station tracks the free base independently of the wheel encoders.
    for _ in range(10):
        state = step(physics, 'brake')
    report['arrival_m'] = [state.x, state.y, state.yaw]
    report['arrival_error_mm'] = round(1000 * math.hypot(state.x, state.y), 3)
    if not (-.04 <= state.x <= POSITION_LIMIT and abs(state.y) <= POSITION_LIMIT
            and abs(state.yaw) <= YAW_LIMIT):
        raise reject('outside_capture_zone')
    # Final straight approach only, at most 24 mm/s. No reverse or open-ended retry.
    for _ in range(110):
        if state.x >= -.002:
            break
        state = step(physics, 'dock', .024)
        if abs(state.y) > POSITION_LIMIT or abs(state.yaw) > YAW_LIMIT:
            raise reject('lost_alignment')
    reason = dwell(step(physics, 'brake') for _ in range(60))
    if reason:
        raise reject(reason)
    state = step(physics, 'brake')
    if state.rejection():
        raise reject(state.rejection())
    report.update(status='docked', verified_tick=int(state.tick), dwell_ms=STOP_TICKS,
                  station_pose=[state.x, state.y, state.yaw],
                  position_error_mm=round(1000 * math.hypot(state.x, state.y), 3),
                  yaw_error_deg=round(math.degrees(abs(state.yaw)), 5))
    return DockFrame(state)


def verify_parked(physics, report, reject):
    state = step(physics, 'scan')
    x, y, yaw = report['station_pose']
    reason = state.rejection()
    if reason or math.hypot(state.x-x, state.y-y) > .001 or abs(state.yaw-yaw) > .002:
        raise reject(reason or 'dock_drift')
    report['last_station_tick'] = int(state.tick)


def with_stow(plan, scene):
    from obstacle import interpolate

    yield 'unfold', STOWED
    # The held pose goes first. The following ready phase supplies the endpoint.
    unfold = list(interpolate([STOWED, plan[0][1]], scene))
    for q in unfold[:-1]:
        yield 'unfold', q
    yield from plan
    for q in interpolate([plan[-1][1], STOWED], scene):
        yield 'fold', q
    for _ in range(300):
        yield 'parked', STOWED


def audit(rows, report, metrics):
    split = report['last_station_tick'] // 20
    before, arm = rows[:split], rows[split:]
    stationary = [r for r in before if report['verified_tick'] - STOP_TICKS
                  <= round(float(r['time'])*1000) <= report['verified_tick']]
    x, y, yaw = report['station_pose']
    drift = max(math.hypot(float(r['base_x'])-x, float(r['base_y'])-y) for r in arm)
    report.update(travel_mm=round(1000 * (x - START_X), 3), max_drift_mm=round(1000*drift, 4),
                  arm_start_s=float(arm[0]['time']), pedestal_contact_ticks=int(rows[-1]['pedestal_contact_ticks']))
    metrics['checks'].update(
        nav2_arrived=report['nav2_succeeded'] and x - START_X > 1.35,
        stowed_in_transit=all(r['stowed'] == '1' and r['phase'] in ('drive', 'dock', 'brake', 'scan')
                              for r in before),
        stopped_before_unfold=arm[0]['phase'] == 'unfold' and len(stationary) == STOP_TICKS//20 + 1
        and all(float(r['speed']) <= .003 and abs(float(r['yaw_rate'])) <= .01
                and float(r['left_cmd']) == float(r['right_cmd']) == 0 for r in stationary),
        wheels_stopped=all(float(r['left_cmd']) == float(r['right_cmd']) == 0 for r in arm),
        held_position=drift <= .005 and all(abs(float(r['yaw']) - yaw) <= .005 for r in arm),
        clear_pedestal=report['pedestal_contact_ticks'] == 0,
        stowed_after_work=all(r['phase'] == 'parked' and r['stowed'] == '1' for r in rows[-10:]))
    metrics['passed'] = all(metrics['checks'].values())
