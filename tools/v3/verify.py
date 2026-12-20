"""Audit a completed 100-job run independently of its live counters."""

import argparse
import json
import math
from pathlib import Path


def verify(out, count=100):
    report = json.loads((out / 'summary.json').read_text())
    events = [json.loads(line) for line in (out / 'events.jsonl').read_text().splitlines()]
    results = [e for e in events if e['event'] == 'result']
    if len(results) != 2 * count or len({e['commandId'] for e in results}) != len(results):
        raise ValueError('missing or duplicate command')
    deliveries = results[1::2]
    for i, (pickup, drop) in enumerate(zip(results[::2], deliveries)):
        if not (
            pickup['status'] == 'LOADED'
            and drop['status'] == 'DELIVERED'
            and pickup['missionId'] == drop['missionId'] == str(i + 1)
            and pickup['station'] == 'ABC'[i % 3]
            and drop['station'] == 'BCA'[i % 3]
            and pickup['jobs'] == i
            and drop['jobs'] == i + 1
            and 0 <= drop['error_mm'] <= 10
            and 100 <= drop['lift_mm'] < 400
            and 100 <= pickup['lift_mm'] < 400
            and 2.9 <= drop['travel_m'] < 30
        ):
            raise ValueError(f'Failed custody or placement check for job {i + 1}')
    charges = [e for e in events if e['event'] == 'charged']
    changed = [e for e in events if e['event'] == 'replan' and e['previous'] != e['path']]
    recovered = [e['jobs'] + 1 for e in events if e['event'] == 'sensor_recovered']
    stale = [e for e in events if e['event'] == 'stale_sample']
    if [e['jobs'] + 1 for e in stale] != [n for n in recovered for _ in range(2)]:
        raise ValueError('missing stop or unexpected sensor dropout')
    for a, b in zip(stale[::2], stale[1::2]):
        if a['location'] != b['location'] or not math.isclose(b['at'] - a['at'], 0.4):
            raise ValueError('robot moved with stale traffic data')
    if not (
        report['passed']
        and report['completed'] == count
        and report['station'] == 'D'
        and events[-2]['event'] == 'dock'
        and events[-2]['station'] == 'D'
        and events[-1]['event'] == 'charged'
        and events[-1]['jobs'] == count
        and report['recoveries'] == len(recovered)
        and report['replans'] == sum(e['event'] == 'replan' for e in events)
        and math.isfinite(report['min_clearance_m'])
        and report['min_clearance_m'] > 0
        and report['charges'] == len(charges)
        and all(e['station'] == 'D' and e['duration_s'] >= 0 for e in charges)
        and math.isclose(report['physics_s'] + sum(e['duration_s'] for e in charges), report['clock_s'])
        and not any(e['event'] == 'halt' for e in events)
        and recovered == [n for n in (10, 40, 80) if n <= count]
        and (count < 100 or (changed and len(charges) > 2))
    ):
        raise ValueError('incomplete return, traffic, recovery or charge evidence')
    return dict(
        report,
        max_error_mm=max(e['error_mm'] for e in deliveries),
        min_lift_mm=min(e['lift_mm'] for e in deliveries),
        loaded_m=sum(e['travel_m'] for e in deliveries),
        changed_paths=len(changed),
        recovered_jobs=recovered,
    )


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    print(json.dumps(verify(p.parse_args().out), indent=2, allow_nan=False))
