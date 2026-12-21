"""Run an eight-hour simulation with a shift handover, two outages and wrong parts."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'mission-control/fleet'), str(ROOT / 'tools/v4')]
import engine
import production
import hall_layout
from planner import DIAMETER, PITCH, SECONDS
from validate import audit, frame, require


def run(*, eco=False, predictive=False, wear=False, collect=None, cutoff=None, hall=False):
    s = production.initial(eco=eco, predictive=predictive, wear=wear, hall=hall)
    traffic = hall_layout.traffic if hall else production.traffic
    plant = s['plant']
    lines = plant['lines']
    production.command(s, dict(action='automatic', enabled=True))
    production.command(s, dict(action='start'))
    trace = [frame(s)]
    duration = 8 * 3600 // SECONDS
    traffic_gap = float('inf')
    hours = []
    failures = {40: ('Y', 'fault'), 85: ('Y', 'repair'), 620: ('Z', 'fault'), 650: ('Z', 'repair')}

    def advance():
        nonlocal traffic_gap
        t = s['tick']
        production.step(s)
        trace.append(frame(s))
        # Independent sweep of the endpoints and midpoint of each pair of grid moves.
        for name, a in traffic(t):
            b = dict(traffic(t + 1))[name]
            for p, q in zip(trace[-2], trace[-1]):
                for k in (0, 0.5, 1):
                    dx, dy = [(a[i] - p[i]) * (1 - k) + (b[i] - q[i]) * k for i in (0, 1)]
                    traffic_gap = min(traffic_gap, PITCH * (dx * dx + dy * dy) ** 0.5)
        require(traffic_gap >= (hall_layout.DIAMETER if hall else DIAMETER), 'traffic separation')

    for t in range(duration):
        if t in failures:
            name, action = failures[t]
            production.command(s, dict(action=action, line=name))
        if t % (3600 // SECONDS) == 10:
            production.order(s, 'Y', 3, priority=2, defect=True)
        advance()
        if (t + 1) % (3600 // SECONDS) == 0:
            hours.append(
                dict(
                    hour=len(hours) + 1,
                    orders=len(plant['orders']),
                    produced=sum(o['done'] for o in plant['orders']),
                    shipped=sum(l['shipped'] for l in lines.values()),
                )
            )
    if cutoff is not None:
        cutoff(s)
    production.command(s, dict(action='automatic', enabled=False))
    for _ in range(500):
        if (
            all(o['finished'] for o in plant['orders'])
            and not any(r['path'] for r in s['robots'])
            and not any(l['rack'] for l in lines.values())
        ):
            break
        advance()
    else:
        raise RuntimeError('Failed to drain the order queue')
    if hall:
        bays, docks = hall_layout.BAYS, hall_layout.DOCKS
        cells = hall_layout.AISLES | set(bays) | set(docks.values())
        fleet = audit(trace, s['jobs'], cells=cells, bays=bays, docks=docks, diameter=hall_layout.DIAMETER)
        fleet['by_robot'] = [r['delivered'] for r in s['robots']]
        fleet['minimum_envelope_distance_m'] = s['traffic_gap']
        require(all(fleet['by_robot']), 'unused robot')
    else:
        fleet = audit(trace, s['jobs'])
    metrics = engine.metrics(s)
    requested = sum(o['qty'] for o in plant['orders'])
    require(
        requested == fleet['completed'] == sum(l['shipped'] for l in lines.values()), 'unfulfilled orders'
    )
    require(metrics['rejected'] == 8 and sum(l['scrap'] for l in lines.values()) == 8, 'wrong scrap count')
    machines = plant['analysis']['machines']
    require(
        machines['Y']['counts']['fault'] * SECONDS == 180
        and machines['Z']['counts']['fault'] * SECONDS == 120,
        'downtime mismatch',
    )
    if collect is not None:
        collect(s)
    require(
        all(l['supplied'] == l['stock'] + l['shipped'] + l['scrap'] for l in lines.values()), 'lost material'
    )
    return dict(
        passed=True,
        simulation_s=duration * SECONDS,
        drain_s=(s['tick'] - duration) * SECONDS,
        hourly_cumulative=hours,
        orders=len(plant['orders']),
        units=requested,
        rejected=metrics['rejected'],
        minimum_traffic_distance_m=traffic_gap,
        fleet=fleet,
        charges=metrics['charges'],
        lines={
            k: {m: l[m] for m in ('supplied', 'stock', 'shipped', 'scrap', 'downtime')}
            for k, l in lines.items()
        },
    )


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--hall', action='store_true')
    hall = parser.parse_args().hall
    print(json.dumps(run(hall=hall, eco=hall, predictive=hall, wear=hall), indent=2))
