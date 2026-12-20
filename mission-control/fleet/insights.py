"""Online demand estimates and simulated machine condition, indexed by the production clock."""

import math
import numpy as np
from planner import SECONDS

WINDOW = 300 // SECONDS
LIMIT = 4.5
WARNING = 12
STAGES = ('working', 'idle', 'blocked', 'fault', 'service', 'failure')


def initialize(s, *, eco=True, predictive=True, wear=True):
    plant = s['plant']
    if 'analysis' in plant:
        return
    plant.update(eco=eco, predictive=predictive)
    # Old V6 saves contain no machine samples. Measure from the restoration point.
    plant['analysis'] = dict(
        start=s['tick'],
        wear=wear,
        robot_start=[{k: r[k] for k in ('used', 'charges', 'delivered')} for r in s['robots']],
        output_start=sum(o['done'] for o in plant['orders']),
        history=[],
        forecast=None,
        score=dict(n=0, absolute=0.0, naive=0.0),
        machines={
            k: dict(
                rate=rate,
                wear=0.0,
                cycles=0,
                samples=[],
                left=None,
                stop=None,
                remaining=0,
                counts=dict.fromkeys(STAGES, 0),
                services=0,
                failures=0,
            )
            for k, rate in zip(plant['lines'], (0.026, 0.032, 0.022), strict=True)
        },
    )


def predict(rows, night):
    """Ridge autoregression. One order count and three demand quantities per complete window."""
    if len(rows) < 6:
        return None
    y = np.asarray([r['values'] for r in rows], dtype=float)

    # Prediction at i only uses information available before window i starts.
    def features(i, shift):
        return [1.0, float(shift), *y[i - 1], *y[i - 2]]

    x = np.array([features(i, rows[i]['night']) for i in range(2, len(rows))])
    reg = np.eye(x.shape[1]) * 3
    reg[0, 0] = 0
    weights = np.linalg.solve(x.T @ x + reg, x.T @ y[2:])
    return np.maximum(0, features(len(rows), night) @ weights).round(2).tolist()


def close_window(s, night, next_night):
    plant = s['plant']
    a = plant['analysis']
    start = s['tick'] - WINDOW
    entries = [o for o in plant['orders'] if start <= o['created'] < s['tick']]
    values = [len(entries)] + [sum(o['qty'] for o in entries if o['line'] == k) for k in plant['lines']]
    pred = a['forecast']
    if pred is not None:
        score = a['score']
        score['n'] += 1
        score['absolute'] += abs(pred[0] - values[0])
        score['naive'] += abs(a['history'][-1]['values'][0] - values[0])
    a['history'].append(dict(night=night, values=values, estimate=pred[0] if pred else None))
    del a['history'][:-144]
    a['forecast'] = predict(a['history'], next_night)


def remaining_life(samples):
    """Extrapolate time to the vibration threshold in active machine ticks only."""
    if len(samples) < 8:
        return None
    mid = (len(samples) - 1) / 2
    slope = sum((i - mid) * v for i, v in enumerate(samples)) / sum(
        (i - mid) ** 2 for i in range(len(samples))
    )
    if slope <= 0:
        return None
    level = sum(samples) / len(samples) + slope * mid
    return max(0, math.ceil((LIMIT - level) / slope))


def service(m, kind):
    m['stop'] = kind
    m['remaining'] = 6 if kind == 'service' else 30
    m['services' if kind == 'service' else 'failures'] += 1


def measure(m):
    # Deterministic simulated spindle wear. The estimator only sees the noisy signal.
    m['cycles'] += 1
    m['wear'] += m['rate'] * (1 + 0.08 * math.sin(0.23 * m['cycles']))
    sample = round(1.2 + m['wear'] + 0.025 * math.sin(m['cycles'] * 1.8), 3)
    m['samples'].append(sample)
    del m['samples'][:-16]
    m['left'] = remaining_life(m['samples'])
    if sample >= LIMIT:
        service(m, 'failure')
        return 'Titreşim sınırı aşıldı, arıza gideriliyor'
    return None


def station_tick(line, m, wear, rack_limit):
    """Return whether to advance the belt and a possible event. One counter per tick."""
    counts = m['counts']
    if line['fault']:
        counts['fault'] += 1
        return False, None
    if m['stop']:
        counts[m['stop']] += 1
        m['remaining'] -= 1
        if not m['remaining']:
            m.update(stop=None, wear=0.0, left=None, samples=[])
            return False, 'Bakım tamamlandı'
        return False, None
    if line['remaining']:
        counts['working'] += 1
        return True, measure(m) if wear else None
    blocked = line['belt'][2] and line['rack'] >= rack_limit
    counts['blocked' if blocked else 'idle'] += 1
    return True, None


def report(s):
    plant = s['plant']
    a = plant['analysis']
    elapsed = s['tick'] - a['start']
    made = sum(o['done'] for o in plant['orders']) - a['output_start']
    robots = [
        {k: r[k] - base[k] for k in base} for r, base in zip(s['robots'], a['robot_start'], strict=True)
    ]
    wh = sum(r['used'] for r in robots)
    score = a['score']
    machines = {}
    for name, m in a['machines'].items():
        c = m['counts']
        machines[name] = dict(
            samples=m['samples'],
            life_s=None if m['left'] is None else m['left'] * SECONDS,
            warning=m['left'] is not None and m['left'] <= WARNING,
            stop=m['stop'],
            remaining_s=m['remaining'] * SECONDS,
            services=m['services'],
            failures=m['failures'],
            working_pct=round(100 * c['working'] / elapsed, 1) if elapsed else None,
            lost_s=(c['service'] + c['fault'] + c['failure']) * SECONDS,
            blocked_s=c['blocked'] * SECONDS,
        )
    return dict(
        robots=robots,
        elapsed_s=elapsed * SECONDS,
        energy_wh=round(wh, 2),
        per_unit_wh=round(wh / made, 3) if made else None,
        per_hour=round(3600 * made / (elapsed * SECONDS), 1) if elapsed else None,
        forecast=a['forecast'],
        window_left_s=(WINDOW - elapsed % WINDOW) * SECONDS,
        warmup_s=max(0, 6 * WINDOW - elapsed) * SECONDS,
        mae=round(score['absolute'] / score['n'], 3) if score['n'] else None,
        history=a['history'][-12:],
        machines=machines,
    )
