"""Discrete-event factory cell shared by the interactive console and batch tests."""

import math
from pathlib import Path
import sys

import numpy as np

import hall_layout
from planner import AISLES, BAYS, DOCKS, DIAMETER, PITCH, SECONDS, reserve, route, separation

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src/smartdrive_manipulation/scripts'))
from shift_control import Battery
from workpiece import detect

TERMINAL = ('completed', 'rejected', 'cancelled')


def observe(job):
    """A small simulated overhead RGB-D sensor. One fresh part per work order."""
    rng = np.random.default_rng(job['id'])
    rgb = np.full((80, 120, 3), 145, np.uint8)
    depth = np.full((80, 120), 0.77, np.float32)
    x, y = rng.integers(34, 62), rng.integers(18, 37)
    patch = np.s_[y : y + 24, x : x + 24]
    paint = (171, 51, 67) if job['sample'] == 'defect' else (246, 156, 45)
    rgb[patch] = np.clip(np.array(paint) * rng.uniform(0.69, 1.1) + rng.normal(0, 4, (24, 24, 3)), 0, 255)
    depth[patch] = 0.722 + rng.normal(0, 0.0003, (24, 24))
    return detect(
        rgb,
        depth,
        [361, 0, 60, 0, 361, 40, 0, 0, 1],
        (0, 0, 1.45, 0, math.pi / 2, math.pi / 2),
        0.048,
        0.68,
        (-0.09, 0.09, -0.06, 0.06),
        classifier='deep',
    )


def initial(*, hall=False):
    bays = hall_layout.BAYS if hall else BAYS
    robots = [
        dict(
            name=f'AMR-0{i + 1}',
            pos=list(p),
            home=list(p),
            wh=Battery.capacity * soc,
            path=[],
            job=None,
            loaded=False,
            mode='idle',
            distance=0.0,
            loaded_m=0.0,
            busy=0,
            waiting=0,
            delivered=0,
            charges=0,
            used=0.0,
        )
        for i, (p, soc) in enumerate(zip(bays, (0.70, 0.90, 0.47, 0.84, 0.61, 0.79)))
    ]
    state = dict(tick=0, robots=robots, jobs=[], closed=[], running=False, events=[], closest=None)
    if hall:
        state['hall'] = True
    return state


def event(s, kind, robot=None, job=None):
    s['events'].append(dict(t=s['tick'], kind=kind, robot=robot and robot['name'], job=job and job['id']))
    s['events'] = s['events'][-100:]


def submit(s, source, target, priority=0, sample='normal'):
    if (
        source not in ('A', 'B', 'C')
        or target not in ('X', 'Y', 'Z')
        or type(priority) != int
        or priority not in range(3)
        or sample not in ('normal', 'defect')
    ):
        raise ValueError('Geçersiz istasyon, öncelik veya parça')
    job = dict(
        id=len(s['jobs']) + 1,
        source=source,
        target=target,
        priority=priority,
        sample=sample,
        state='queued',
        created=s['tick'],
        robot=None,
    )
    s['jobs'].append(job)
    event(s, 'queued', job=job)
    return job


def command(s, body):
    action = body.get('action')
    if action == 'submit':
        submit(
            s, body.get('source'), body.get('target'), body.get('priority', 0), body.get('sample', 'normal')
        )
    elif action in ('pause', 'start'):
        s['running'] = action == 'start'
        event(s, action)
    elif action == 'cancel':
        job = next((j for j in s['jobs'] if j['id'] == body.get('id') and j['state'] == 'queued'), None)
        if not job:
            raise ValueError('Yalnızca bekleyen işler iptal edilebilir')
        job.update(state='cancelled', finished=s['tick'])
        event(s, 'cancelled', job=job)
    elif action == 'lane':
        cell = [3, 2]
        if cell in s['closed']:
            s['closed'].remove(cell)
        else:
            if any(r['pos'] == cell or any(p[:2] == cell for p in r['path']) for r in s['robots']):
                raise ValueError('Orta koridor rezerve edilmiş')
            s['closed'].append(cell)
        event(s, 'closed' if s['closed'] else 'opened')
    else:
        raise ValueError('Geçersiz işlem')


def route_wh(path):
    battery = Battery(100)
    for _, _, action in path:
        battery.consume(SECONDS, PITCH / SECONDS if action == 'move' else 0, arm=action in ('load', 'unload'))
    return Battery.capacity - battery.wh


def assign(s, optimized, table, stopped, eco):
    docks = hall_layout.DOCKS if s.get('hall') else DOCKS
    available = []
    for r in s['robots']:
        if r['path']:
            reserve(table, r['pos'], r['path'])
        elif r['mode'] != 'charging' and r['wh'] >= Battery.reserve:
            available.append(r)
    if not available:
        return
    # Older orders earn one priority level every two simulated minutes.
    rank = lambda job: job['created'] // 30 - job['priority']
    pending = sorted(
        (j for j in s['jobs'] if j['state'] == 'queued' and j['target'] not in stopped), key=rank
    )
    while available and pending:
        # Bounded lookahead within the oldest priority group. Identical OD pairs
        # share the same cost, so keep only their earliest work order.
        unique = {}
        for job in pending[: 8 if optimized else 1]:
            if rank(job) != rank(pending[0]):
                break
            unique.setdefault((job['source'], job['target']), job)
        choices = []
        for job in unique.values():
            for r in available:
                path = route(
                    tuple(r['home']),
                    docks[job['source']],
                    docks[job['target']],
                    table,
                    [tuple(p) for p in s['closed']],
                    eco=eco,
                    aisles=hall_layout.AISLES if s.get('hall') else AISLES,
                    diameter=hall_layout.DIAMETER if s.get('hall') else DIAMETER,
                )
                if path:
                    if eco:
                        cost = (round(route_wh(path), 8), len(path), -r['wh'])
                    else:
                        cost = len(path) + 0.2 * sum(p[2] == 'wait' for p in path)
                    choices.append((cost, job['id'], r['delivered'], r['name'], job, r, path))
                    if not optimized:
                        break
        if not choices:
            break
        _, _, _, _, job, robot, path = min(choices)
        pending.remove(job)
        available.remove(robot)
        reserve(table, robot['pos'], path)
        if eco:
            job['planned_wh'] = round(route_wh(path), 5)
        job.update(robot=robot['name'], started=s['tick'], state='assigned')
        robot.update(path=path, job=job['id'], mode='pickup')
        event(s, 'assigned', robot, job)


def step(s, optimized=True, *, traffic=None, stopped=(), eco=False):
    if not s['running']:
        return
    traffic = traffic or {}
    diameter = hall_layout.DIAMETER if s.get('hall') else DIAMETER
    assign(s, optimized, {t: list(paths) for t, paths in traffic.items()}, stopped, eco)
    robots = s['robots']
    for i, r in enumerate(robots):
        a = tuple(r['pos'])
        b = tuple(r['path'][0][:2]) if r['path'] else a
        for c, d in traffic.get(0, ()):
            gap = separation(a, b, c, d)
            if gap < diameter:
                raise RuntimeError('Traffic conflict')
            s['traffic_gap'] = min(s.get('traffic_gap', gap), gap)
        for other in robots[:i]:
            c = tuple(other['pos'])
            d = tuple(other['path'][0][:2]) if other['path'] else c
            gap = separation(a, b, c, d)
            if gap < diameter:
                raise RuntimeError('Conflicting reservations')
            s['closest'] = min(s['closest'] or gap, gap)
    s['tick'] += 1
    for r in robots:
        if not r['path']:
            if r['pos'] != r['home'] or r['loaded']:
                raise RuntimeError('Invalid parking state')
            if r['wh'] < Battery.reserve or r['mode'] == 'charging':
                r['mode'] = 'charging'
                r['wh'] = min(Battery.capacity, r['wh'] + 180 * SECONDS / 3600)
                if r['wh'] >= Battery.capacity:
                    r['mode'] = 'idle'
                    r['charges'] += 1
                    event(s, 'charged', r)
            continue
        job = s['jobs'][r['job'] - 1]
        x, y, action = r['path'].pop(0)
        if s.get('hall') and action == 'move':
            r['heading'] = [x - r['pos'][0], y - r['pos'][1]]
        r['busy'] += 1
        r['waiting'] += int(action == 'wait')
        travel = PITCH if action == 'move' else 0.0
        battery = Battery(100)
        battery.wh = r['wh']
        battery.consume(SECONDS, travel / SECONDS, arm=action in ('load', 'unload'))
        r['used'] += r['wh'] - battery.wh
        r['wh'] = battery.wh
        r['pos'] = [x, y]
        r['distance'] += travel
        if r['loaded']:
            r['loaded_m'] += travel
        if action == 'inspect':
            try:
                job['vision'] = observe(job)
                job['state'] = 'verified'
            except ValueError:
                job.update(state='rejected', finished=s['tick'])
                r['mode'] = 'return'
            event(s, job['state'], r, job)
        elif action == 'load' and job['state'] == 'verified':
            job['state'] = 'loaded'
            r.update(loaded=True, mode='delivery')
            event(s, 'loaded', r, job)
        elif action == 'deliver' and job['state'] == 'loaded':
            if (
                not r['loaded']
                or tuple(r['pos']) != (hall_layout.DOCKS if s.get('hall') else DOCKS)[job['target']]
            ):
                raise RuntimeError('Custody mismatch')
            job.update(state='completed', finished=s['tick'])
            r.update(loaded=False, mode='return', delivered=r['delivered'] + 1)
            event(s, 'completed', r, job)
        if not r['path']:
            if job['state'] not in TERMINAL or r['loaded'] or r['pos'] != r['home']:
                raise RuntimeError('Incomplete route')
            r.update(job=None, mode='idle')


def metrics(s):
    completed = [j for j in s['jobs'] if j['state'] == 'completed']
    elapsed = s['tick'] * SECONDS
    return dict(
        seconds=elapsed,
        completed=len(completed),
        rejected=sum(j['state'] == 'rejected' for j in s['jobs']),
        queued=sum(j['state'] == 'queued' for j in s['jobs']),
        per_hour=round(len(completed) * 3600 / max(elapsed, 1), 2),
        cycle_s=round(
            sum((j['finished'] - j['started']) * SECONDS for j in completed) / max(len(completed), 1), 2
        ),
        utilization=round(
            100 * sum(r['busy'] for r in s['robots']) / max(len(s['robots']) * s['tick'], 1), 2
        ),
        distance_m=sum(r['distance'] for r in s['robots']),
        loaded_m=sum(r['loaded_m'] for r in s['robots']),
        consumed_wh=round(sum(r['used'] for r in s['robots']), 2),
        charges=sum(r['charges'] for r in s['robots']),
        waiting_s=sum(r['waiting'] for r in s['robots']) * SECONDS,
        closest_m=s['closest'],
    )
