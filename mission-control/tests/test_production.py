"""Factory integration, conservation, shift and traffic regressions without a ROS installation."""

from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fleet'))
import production as plant
import planner
from server import Control


def start():
    s = plant.initial()
    plant.command(s, {'action': 'start'})
    return s


def run(s, n):
    for _ in range(n):
        plant.step(s)


def test_multiple_orders_crossings_and_handover():
    s = start()
    plant.command(s, dict(action='automatic', enabled=True))
    positions = {k: set() for k, _ in plant.traffic(0)}
    for i in range(180):
        before = [tuple(r['pos']) for r in s['robots']]
        plant.step(s)
        for kind, a in plant.traffic(i):
            positions[kind].add(a)
            b = dict(plant.traffic(i + 1))[kind]
            for p, r in zip(before, s['robots']):
                assert planner.separation(p, tuple(r['pos']), a, b) >= planner.DIAMETER
    assert all(len(values) == 5 for values in positions.values())
    assert s['traffic_gap'] >= planner.DIAMETER and s['closest'] >= planner.DIAMETER
    assert all(r['delivered'] for r in s['robots'])
    assert plant.shift(59) == 'day' and plant.shift(60) == 'night'
    assert [o['created'] for o in s['plant']['orders'][3:8]] == [1, 21, 41, 61, 93]
    assert any('Gece' in event for _, event in s['plant']['events'])


def test_fault_reserves_inflight_capacity_and_freezes_cycle():
    s = start()
    x = s['plant']['lines']['X']
    run(s, 3)
    plant.command(s, dict(action='fault', line='X'))
    run(s, 60)
    assert x['queue'] and len(x['queue']) + x['inbound'] == plant.BUFFER
    assert x['downtime'] == 240 and not any(x['belt'])
    assert s['plant']['orders'][1]['done'] == 2
    plant.command(s, dict(action='repair', line='X'))
    run(s, 2)
    assert x['remaining'] == x['cycle']
    plant.command(s, dict(action='fault', line='X'))
    old = deepcopy(x)
    run(s, 10)
    assert x['remaining'] == old['remaining'] and x['belt'] == old['belt']
    plant.command(s, dict(action='repair', line='X'))
    run(s, 60)
    assert all(o['done'] == o['qty'] for o in s['plant']['orders'])


def test_full_rack_backpressure_reject_restock_and_recovery():
    s = start()
    plant.command(s, dict(action='logistics', enabled=False))
    plant.command(s, dict(action='order', line='X', qty=10, defect=True, priority=2))
    x = s['plant']['lines']['X']
    run(s, 200)
    assert x['stock'] == 0 and x['rack'] == 4 and x['scrap'] == 1
    assert all(x['belt']) and not x['shipped']
    old = deepcopy(x['belt'])
    run(s, 20)
    assert old == x['belt']
    plant.command(s, dict(action='ship', line='X'))
    run(s, 15)
    assert x['shipped'] == 4 and x['rack'] == 3
    plant.command(s, dict(action='supply', line='X'))
    plant.command(s, dict(action='logistics', enabled=True))
    run(s, 200)
    assert x['shipped'] == 12 and x['scrap'] == 1
    assert x['stock'] + 13 == x['supplied']
    assert all(o['finished'] for o in s['plant']['orders'])


def test_restores_in_progress_without_touching_fleet(tmp_path):
    path = tmp_path / 'sim.db'
    fleet = Control(path)
    fleet.update(dict(action='submit', source='B', target='X'))
    old = fleet.view()
    c = Control(path, plant=True)
    c.update(dict(action='start'))
    for _ in range(16):
        c.update()
    assert any(any(l['belt']) for l in c.state['plant']['lines'].values())
    before = deepcopy(c.state)
    c.db.close()
    c = Control(path, plant=True)
    c.update()
    assert c.state == dict(before, running=False)
    c.update(dict(action='start'))
    for _ in range(100):
        c.update()
    assert sum(line['shipped'] for line in json.loads(c.view())['lines'].values()) == 6
    assert fleet.view() == old
    fleet.db.close()
    c.db.close()


@pytest.mark.parametrize(
    'bad',
    [
        dict(action='order', line='X', qty=0),
        dict(action='order', line='Z', qty=True),
        dict(action='order', line='A', qty=1),
        dict(action='order', line='X', qty=1, priority=9),
        dict(action='order', line=['X'], qty=1),
        dict(action='ship', line='Y'),
        dict(action='automatic', enabled='yes'),
        dict(action='submit', source='A', target='X'),
        dict(action='supply', line='Y'),
        dict(action='repair', line='Z'),
    ],
)
def test_bad_command_rolls_back(tmp_path, bad):
    c = Control(tmp_path / 'cell.db', plant=True)
    previous = c.view()
    with pytest.raises(ValueError):
        c.update(bad)
    assert previous == c.view() and not c.error
    c.db.close()


def test_audit_detects_stock_loss_and_duplicate_parts():
    s = start()
    run(s, 15)
    line = s['plant']['lines']['X']
    line['stock'] -= 1
    with pytest.raises(RuntimeError, match='balance'):
        plant.audit(s)
    line['stock'] += 1
    line['queue'] = [line['belt'][1]] * 2
    with pytest.raises(RuntimeError):
        plant.audit(s)
