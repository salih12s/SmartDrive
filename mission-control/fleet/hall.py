"""V8 adapters for the local console. The V6 production model owns all state."""

import engine
import production
import hall_scene
from hall_layout import world


def initial():
    return production.initial(hall=True)


def command(s, body):
    if body.get('action') == 'advance':
        raise ValueError('Bu salonda toplu ilerletme kapalı')
    production.command(s, body)
    if body.get('action') == 'order':
        s['plant']['orders'][-1]['manual'] = True


step = production.step


def view(s):
    plant = s['plant']
    robots = []
    for r in s['robots']:
        job = s['jobs'][r['job'] - 1] if r['job'] else {}
        robots.append(
            dict(
                name=r['name'],
                mode=r['mode'],
                target=job.get('target'),
                order=job.get('order'),
                battery=round(100 * r['wh'] / engine.Battery.capacity),
                route=[world(r['pos'])] + [world(p) for p in r['path']],
            )
        )
    lines = {
        key: dict(**line, maintenance=bool(plant['analysis']['machines'][key]['stop']))
        for key, line in plant['lines'].items()
    }
    return dict(
        tick=s['tick'],
        clock=production.START + s['tick'] * production.SECONDS,
        running=s['running'],
        automatic=plant['automatic'],
        logistics=plant['logistics'],
        robots=robots,
        poses=hall_scene.poses(s),
        lines=lines,
        events=plant['events'][-6:],
        manual=next((o for o in reversed(plant['orders']) if o.get('manual')), None),
        pending=sum(o['qty'] - o['done'] for o in plant['orders']),
    )
