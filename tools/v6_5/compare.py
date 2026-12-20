"""Compare policies using the same V6 shift events and the same simulated wear model."""

import json
from pathlib import Path
import sys
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/v6'))
from shift import run
from planner import SECONDS
import insights


def scenario(eco, predictive):
    result = {}
    arrivals = []

    def cutoff(s):
        a = s['plant']['analysis']
        score = a['score']
        result['forecast'] = dict(
            windows=score['n'],
            mae=round(score['absolute'] / score['n'], 3),
            last_window_mae=round(score['naive'] / score['n'], 3),
        )
        result['shipped_at_8h'] = sum(line['shipped'] for line in s['plant']['lines'].values())
        result['units_at_8h'] = sum(o['done'] for o in s['plant']['orders'])
        arrivals.extend((o['created'], o['line'], o['qty'], o['priority']) for o in s['plant']['orders'])

    def collect(s):
        data = insights.report(s)
        machines = data['machines'].values()
        result.update(
            energy_wh=data['energy_wh'],
            wh_per_unit=data['per_unit_wh'],
            mean_order_s=round(
                mean((o['finished'] - o['created']) * SECONDS for o in s['plant']['orders']), 2
            ),
            services=sum(m['services'] for m in machines),
            wear_failures=sum(m['failures'] for m in machines),
            line_downtime_s=sum(m['lost_s'] for m in machines),
        )
        for m in s['plant']['analysis']['machines'].values():
            if sum(m['counts'].values()) != s['tick']:
                raise RuntimeError('Time balance mismatch')

    summary = run(eco=eco, predictive=predictive, wear=True, cutoff=cutoff, collect=collect)
    result.update(
        orders=summary['orders'],
        shipped=summary['units'],
        drain_s=summary['drain_s'],
        min_gap_m=min(summary['minimum_traffic_distance_m'], summary['fleet']['closest_m']),
        charges=summary['charges'],
        distance_m=summary['fleet']['distance_m'],
    )
    return result, arrivals


def compare():
    results = {}
    reference = None
    for name, eco, predictive in [
        ('standard', False, False),
        ('eco', True, False),
        ('predictive', False, True),
        ('combined', True, True),
    ]:
        results[name], arrivals = scenario(eco, predictive)
        if reference is not None and arrivals != reference:
            raise RuntimeError('Different demand traces')
        reference = arrivals
    baseline = results['standard']
    final = results['combined']
    return dict(
        duration_s=28800,
        policies=results,
        saved_wh_pct=round(100 * (1 - final['energy_wh'] / baseline['energy_wh']), 2),
        downtime_reduction_pct=round(100 * (1 - final['line_downtime_s'] / baseline['line_downtime_s']), 2),
    )


if __name__ == '__main__':
    print(json.dumps(compare(), indent=2))
