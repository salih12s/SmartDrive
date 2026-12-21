"""Replay the same work orders under two scheduling policies and audit every movement."""

import argparse
import json
import math
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mission-control/fleet'))
import engine
from planner import CELLS, BAYS, DOCKS, DIAMETER, PITCH, SECONDS


def frame(s):
    return [[*r['pos'], r['job'], r['loaded'], round(r['wh'], 4)] for r in s['robots']]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(frames, jobs, *, cells=CELLS, bays=BAYS, docks=DOCKS, diameter=DIAMETER):
    held = {}
    deliveries = set()
    pickups = set()
    dist = loaded = 0
    closest = math.inf
    for tick, (before, after) in enumerate(zip(frames, frames[1:]), 1):
        for i, (a, b) in enumerate(zip(before, after)):
            pos = tuple(b[:2])
            require(pos in cells and (pos not in bays or pos == bays[i]), 'invalid cell')
            length = math.dist(a[:2], b[:2])
            require(length <= 1 and 0 < b[4] <= 48, 'invalid motion or battery')
            if b[4] > a[4]:
                require(pos == bays[i] and not a[3] and not length, 'invalid charging')
            dist += length * PITCH
            loaded += length * PITCH * a[3]
            if b[3]:
                require(b[2] and 0 < b[2] <= len(jobs), 'unknown load')
                job = jobs[b[2] - 1]
                require(job['robot'] == f'AMR-0{i + 1}' and job['sample'] == 'normal', 'misassigned load')
                if not a[3]:
                    require(
                        pos == docks[job['source']]
                        and not length
                        and b[2] not in pickups
                        and job['vision']['confidence'] >= 0.95,
                        'unverified pickup',
                    )
                    pickups.add(b[2])
                    held[i] = b[2]
                require(held[i] == b[2], 'load changed')
            elif a[3]:
                uid = held.pop(i)
                job = jobs[uid - 1]
                require(
                    pos == docks[job['target']] and not length and job['finished'] == tick, 'wrong delivery'
                )
                deliveries.add(uid)
            for c, d in zip(before[:i], after[:i]):
                # For unit orthogonal steps on a square lattice the closest time is
                # at an endpoint or at the midpoint (includes opposing edge swaps).
                for t in (0.0, 0.5, 1.0):
                    gap = math.hypot(*[(a[j] - c[j]) * (1 - t) + (b[j] - d[j]) * t for j in (0, 1)]) * PITCH
                    closest = min(closest, gap)
                    require(gap >= diameter, 'traffic conflict')
    require(
        not held and pickups == deliveries == {j['id'] for j in jobs if j['sample'] == 'normal'},
        'missing delivery',
    )
    require(all(tuple(r[:2]) == bays[i] and not r[2] for i, r in enumerate(frames[-1])), 'not parked')
    return dict(distance_m=dist, loaded_m=loaded, closest_m=closest, completed=len(deliveries))


def run(seed, optimized=True, count=126):
    rng = random.Random(seed)
    s = engine.initial()
    for i in range(count):
        engine.submit(
            s, rng.choice('ABC'), rng.choice('XYZ'), rng.randrange(3), 'defect' if i % 21 == 10 else 'normal'
        )
    s['running'] = True
    frames = [frame(s)]
    for _ in range(5000):
        engine.step(s, optimized)
        frames.append(frame(s))
        if all(j['state'] in engine.TERMINAL for j in s['jobs']) and all(not r['path'] for r in s['robots']):
            break
    else:
        raise RuntimeError('fleet timeout')
    for j in s['jobs']:
        require(j['state'] == ('rejected' if j['sample'] == 'defect' else 'completed'), 'inspection mismatch')
    report = engine.metrics(s)
    for k, v in audit(frames, s['jobs']).items():
        require(report[k] == v, 'incorrect counter ' + k)
    report['by_robot'] = [r['delivered'] for r in s['robots']]
    return report, dict(tick_seconds=SECONDS, pitch_m=PITCH, frames=frames, jobs=s['jobs'])


def compare(out):
    out.mkdir(exist_ok=True, parents=True)
    reports = []
    for seed in range(10):
        first, _ = run(seed, False)
        optimized, trace = run(seed)
        if seed == 4:
            (out / 'trace.json').write_text(json.dumps(trace, separators=(',', ':')))
        reports.append(dict(seed=seed, first_available=first, route_cost=optimized))

    def total(policy, key):
        return round(sum(case[policy][key] for case in reports), 2)

    totals = {
        policy: {
            k: total(policy, k)
            for k in ('seconds', 'completed', 'rejected', 'distance_m', 'consumed_wh', 'waiting_s')
        }
        for policy in ('first_available', 'route_cost')
    }
    result = {'orders_per_run': 126, 'totals': totals, 'runs': reports}
    (out / 'fleet.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(totals, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path, nargs='?', default=Path('build/v4'))
    compare(p.parse_args().out)
