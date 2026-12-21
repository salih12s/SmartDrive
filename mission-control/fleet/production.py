"""V6 production cell. All material transitions and traffic use the fleet clock."""

from collections import Counter
import engine
import hall_layout
import insights
from planner import HORIZON, SECONDS

RECIPES = {'X': ('A', 4), 'Y': ('B', 6), 'Z': ('C', 5)}
RAW_LIMIT = 8
RACK_LIMIT = 4
BUFFER = 2
# Start shortly before the handover so both shifts can be observed.
START = (19 * 60 + 56) * 60
CROSSINGS = (('forklift', 2, 0, 12), ('worker', 4, 6, 16))


def shift(tick):
    hour = ((START + tick * SECONDS) // 3600) % 24
    return 'day' if 8 <= hour < 20 else 'night'


def traffic(tick):
    """Two deterministic crossings with a dwell at both ends of each walkway."""
    for kind, x, offset, half in CROSSINGS:
        leg, phase = divmod(tick + offset, half)
        y = min(4, phase)
        yield kind, (x, 4 - y if leg % 2 else y)


def reservations(tick):
    points = [tuple(p for _, p in traffic(t)) for t in range(tick, tick + HORIZON + 1)]
    return {i: tuple(zip(a, b)) for i, (a, b) in enumerate(zip(points, points[1:]))}


def log(s, text):
    events = s['plant']['events']
    events.append([s['tick'], text])
    del events[:-60]


def order(s, line, qty, priority=0, defect=False):
    if (
        line not in tuple(RECIPES)
        or type(qty) != int
        or not 1 <= qty <= 24
        or type(priority) != int
        or priority not in (0, 1, 2)
        or type(defect) != bool
    ):
        raise ValueError('Hat, adet veya öncelik geçersiz')
    orders = s['plant']['orders']
    item = dict(
        id=len(orders) + 1,
        line=line,
        qty=qty,
        priority=priority,
        defect=defect,
        created=s['tick'],
        pending=qty,
        done=0,
        finished=None,
    )
    orders.append(item)
    log(s, f'#{item["id"]} · {line} hattına {qty} adet sipariş')


def initial(*, eco=True, predictive=True, wear=True, hall=False):
    s = engine.initial(hall=hall)
    s['plant'] = dict(
        lines={
            name: dict(
                source=source,
                cycle=cycle,
                stock=RAW_LIMIT,
                supplied=RAW_LIMIT,
                inbound=0,
                queue=[],
                belt=[None] * 3,
                remaining=0,
                rack=0,
                shipped=0,
                scrap=0,
                fault=False,
                downtime=0,
                refill=None,
            )
            for name, (source, cycle) in RECIPES.items()
        },
        orders=[],
        events=[],
        automatic=hall,
        logistics=True,
        generated=0,
        next_order=6 if hall else None,
    )
    for name in RECIPES:
        order(s, name, 2)
    insights.initialize(s, eco=eco, predictive=predictive, wear=wear)
    return s


def supply(s, line):
    qty = RAW_LIMIT - line['stock']
    line['stock'] += qty
    line['supplied'] += qty
    line['refill'] = None
    log(s, f'{line["source"]} · {qty} hammadde alındı')


def ship(s, name, line):
    log(s, f'{name} · {line["rack"]} ürün sevk edildi')
    line['shipped'] += line['rack']
    line['rack'] = 0


def command(s, body):
    action = body.get('action')
    plant = s['plant']
    name = body.get('line')
    if action in ('pause', 'start'):
        engine.command(s, body)
    elif action == 'advance':
        if s['running']:
            raise ValueError('Hızlı ilerletmek için önce simülasyonu duraklatın')
        s['running'] = True
        try:
            for _ in range(6 * insights.WINDOW):
                step(s)
        finally:
            s['running'] = False
    elif action == 'order':
        order(s, name, body.get('qty'), body.get('priority', 0), body.get('defect', False))
    elif action in ('eco', 'predictive') and type(body.get('enabled')) == bool:
        plant[action] = body['enabled']
        label = 'Enerji önceliği' if action == 'eco' else 'Kestirimci bakım'
        log(s, label + (' açıldı' if body['enabled'] else ' kapatıldı'))
    elif action in ('automatic', 'logistics') and type(body.get('enabled')) == bool:
        plant[action] = body['enabled']
        if action == 'automatic':
            plant['next_order'] = s['tick'] + 1 if body['enabled'] else None
        elif not body['enabled']:
            for line in plant['lines'].values():
                line['refill'] = None
    elif name in tuple(RECIPES):
        line = plant['lines'][name]
        machine = plant['analysis']['machines'][name]
        if action == 'service' and not line['fault'] and not machine['stop']:
            insights.service(machine, 'service')
            log(s, name + ' · Manuel bakım başlatıldı')
        elif action in ('fault', 'repair') and line['fault'] != (action == 'fault'):
            line['fault'] = action == 'fault'
            log(s, name + (' · Arıza nedeniyle durdu' if line['fault'] else ' · Onarım tamamlandı'))
        elif action == 'supply' and line['stock'] < RAW_LIMIT:
            supply(s, line)
        elif action == 'ship' and line['rack']:
            ship(s, name, line)
        else:
            raise ValueError('Hat bu işlem için uygun değil')
    else:
        raise ValueError('Geçersiz üretim komutu')


def allocate(s):
    """Reserve a raw unit and an inbound buffer place before releasing each job."""
    plant = s['plant']
    for o in sorted(
        (o for o in plant['orders'] if o['pending']),
        key=lambda o: (o['created'] // 30 - o['priority'], o['id']),
    ):
        line = plant['lines'][o['line']]
        while (
            o['pending']
            and not line['fault']
            and not plant['analysis']['machines'][o['line']]['stop']
            and line['stock']
            and line['inbound'] + len(line['queue']) < BUFFER
        ):
            job = engine.submit(
                s, line['source'], o['line'], o['priority'], 'defect' if o['defect'] else 'normal'
            )
            job['order'] = o['id']
            o['defect'] = False
            o['pending'] -= 1
            line['stock'] -= 1
            line['inbound'] += 1


def advance(s, name, line):
    """Advance downstream first. The middle position is the processing machine."""
    analysis = s['plant']['analysis']
    machine = analysis['machines'][name]
    advance_belt, message = insights.station_tick(line, machine, analysis['wear'], RACK_LIMIT)
    if message:
        log(s, name + ' · ' + message)
    if not advance_belt:
        line['downtime'] += SECONDS
        return
    belt = line['belt']
    if belt[2] and line['rack'] < RACK_LIMIT:
        job = s['jobs'][belt[2] - 1]
        job['produced'] = s['tick']
        item = s['plant']['orders'][job['order'] - 1]
        item['done'] += 1
        if item['done'] == item['qty']:
            item['finished'] = s['tick']
            log(s, f'#{item["id"]} · {name} siparişi tamamlandı')
        line['rack'] += 1
        belt[2] = None
    if belt[1]:
        line['remaining'] = max(0, line['remaining'] - 1)
        if not line['remaining'] and not belt[2]:
            belt[1], belt[2] = None, belt[1]
    if belt[0] and not belt[1]:
        belt[0], belt[1] = None, belt[0]
        line['remaining'] = line['cycle']
    if not belt[0] and line['queue']:
        belt[0] = line['queue'].pop(0)


def step(s):
    if not s['running']:
        return
    plant = s['plant']
    tick = s['tick']
    if plant['automatic'] and tick >= plant['next_order']:
        n = plant['generated']
        target = tuple(RECIPES)[n % 3]
        qty = 1 + (n // 3) % 2
        # Bound generated work per line so a fault cannot flood the manual queue.
        if (
            not s.get('hall')
            or sum(o['qty'] - o['done'] for o in plant['orders'] if o['line'] == target) + qty <= 5
        ):
            order(s, target, qty, int(n % 5 == 4))
        plant['generated'] += 1
        plant['next_order'] = tick + (10 if s.get('hall') else (20 if shift(tick) == 'day' else 32))
    analysis = plant['analysis']
    for name, line in plant['lines'].items():
        m = analysis['machines'][name]
        if (
            plant['predictive']
            and not line['fault']
            and not m['stop']
            and m['left'] is not None
            and m['left'] <= insights.WARNING
            and (not line['remaining'] or m['left'] <= 2)
        ):
            insights.service(m, 'service')
            log(s, name + ' · Titreşim eğilimine göre bakım başlatıldı')
        if plant['logistics']:
            if line['stock'] <= 2 and line['refill'] is None:
                line['refill'] = tick + 8
            if line['refill'] is not None and tick >= line['refill']:
                supply(s, line)
            if line['rack'] and tick and tick % 15 == 0:
                ship(s, name, line)
    allocate(s)
    active = {r['job'] for r in s['robots'] if r['job']}
    stopped = {k for k, v in plant['lines'].items() if v['fault'] or analysis['machines'][k]['stop']}
    engine.step(
        s,
        traffic=(hall_layout.reservations if s.get('hall') else reservations)(tick),
        stopped=stopped,
        eco=plant['eco'],
    )
    if (s['tick'] - analysis['start']) % insights.WINDOW == 0:
        insights.close_window(s, shift(s['tick'] - insights.WINDOW) == 'night', shift(s['tick']) == 'night')
    if shift(tick) != shift(s['tick']):
        log(s, 'Gece vardiyası başladı' if shift(s['tick']) == 'night' else 'Gündüz vardiyası başladı')
    for name, line in plant['lines'].items():
        advance(s, name, line)
    for i in sorted(active):
        job = s['jobs'][i - 1]
        if job.get('finished') != s['tick']:
            continue
        line = plant['lines'][job['target']]
        line['inbound'] -= 1
        if job['state'] == 'rejected':
            line['scrap'] += 1
            plant['orders'][job['order'] - 1]['pending'] += 1
            log(s, f'#{job["order"]} · Parça reddedildi, yenisi istendi')
        else:
            line['queue'].append(i)
    audit(s)


def audit(s):
    """A piece can be at exactly one stage, even during an outage."""
    plant = s['plant']
    open_by_order = Counter()
    produced = Counter()
    inbound = Counter()
    scrapped = Counter()
    finished = Counter()
    for job in s['jobs']:
        name = job['target']
        number = job['order']
        if name != plant['orders'][number - 1]['line'] or job['source'] != plant['lines'][name]['source']:
            raise RuntimeError('Incorrect job routing')
        if job['state'] == 'rejected':
            scrapped[name] += 1
        elif 'produced' in job:
            produced[name] += 1
            finished[number] += 1
        elif job['state'] not in engine.TERMINAL:
            inbound[name] += 1
            open_by_order[number] += 1
    for name, line in plant['lines'].items():
        wip = line['queue'] + [j for j in line['belt'] if j]
        if (
            len(wip) != len(set(wip))
            or not 0 <= line['inbound'] <= BUFFER - len(line['queue'])
            or not 0 <= line['stock'] <= RAW_LIMIT
            or not 0 <= line['rack'] <= RACK_LIMIT
        ):
            raise RuntimeError('Invalid factory capacity')
        total = sum(line[k] for k in ('stock', 'inbound', 'scrap', 'rack', 'shipped')) + len(wip)
        if (
            total != line['supplied']
            or inbound[name] != line['inbound']
            or scrapped[name] != line['scrap']
            or produced[name] != line['rack'] + line['shipped']
        ):
            raise RuntimeError('Material balance mismatch')
        for i in wip:
            job = s['jobs'][i - 1]
            if job['target'] != name or job['state'] != 'completed' or 'produced' in job:
                raise RuntimeError('Workpiece custody mismatch')
            open_by_order[job['order']] += 1
    for o in plant['orders']:
        if o['done'] != finished[o['id']] or o['done'] + o['pending'] + open_by_order[o['id']] != o['qty']:
            raise RuntimeError('Order balance mismatch')


def view(s):
    plant = s['plant']
    return dict(
        **{k: v for k, v in plant.items() if k != 'analysis'},
        insights=insights.report(s),
        tick=s['tick'],
        running=s['running'],
        robots=s['robots'],
        traffic=dict((hall_layout.traffic if s.get('hall') else traffic)(s['tick'])),
        clock=START + s['tick'] * SECONDS,
        shift=shift(s['tick']),
        raw_limit=RAW_LIMIT,
        rack_limit=RACK_LIMIT,
        gap=s.get('traffic_gap'),
        robot_gap=s['closest'],
    )
