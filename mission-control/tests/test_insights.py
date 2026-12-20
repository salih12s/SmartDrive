"""V6.5 forecasting boundaries, maintenance interlocks and energy accounting."""

import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fleet'))
import engine
import insights
import production
from server import Control


def run(s, n):
    s['running'] = True
    for _ in range(n):
        production.step(s)
    s['running'] = False


def test_forecast_scores_sealed_windows_only():
    s = production.initial()
    a = s['plant']['analysis']
    for i in range(6):
        assert a['forecast'] is None
        production.order(s, 'X', 2)
        run(s, insights.WINDOW)
    prediction = a['forecast'][:]
    assert len(prediction) == 4 and a['score']['n'] == 0
    for _ in range(4):
        production.order(s, 'Y', 3)
    run(s, insights.WINDOW - 1)
    assert prediction == a['forecast'] and a['score']['n'] == 0
    run(s, 1)
    assert a['history'][-1]['values'] == [4, 0, 12, 0]
    assert a['score']['absolute'] == pytest.approx(abs(prediction[0] - 4))
    assert a['score']['naive'] == 3
    assert a['score']['n'] == 1


def test_fast_forward_matches_normal_simulation():
    s = production.initial()
    production.command(s, dict(action='automatic', enabled=True))
    regular = copy.deepcopy(s)
    production.command(s, dict(action='advance'))
    run(regular, 450)
    assert regular == s
    s['running'] = True
    with pytest.raises(ValueError):
        production.command(s, dict(action='advance'))


def test_energy_plan_matches_meter_and_keeps_existing_routes():
    s = production.initial()
    run(s, 1)
    plans = copy.deepcopy(s['robots'])
    production.command(s, dict(action='eco', enabled=False))
    assert s['robots'] == plans
    for r in s['robots']:
        job = s['jobs'][r['job'] - 1]
        assert job['planned_wh'] == pytest.approx(r['used'] + engine.route_wh(r['path']), abs=1e-5)
    run(s, 120)
    assert all(o['finished'] for o in s['plant']['orders'])
    assert any('planned_wh' not in j for j in s['jobs'] if j['started'] > 0)


def test_remaining_life_uses_trend():
    assert insights.remaining_life([1.1] * 10) is None
    assert insights.remaining_life([4, 4.3]) is None
    assert insights.remaining_life([3 + i * 0.1 for i in range(9)]) == pytest.approx(7, abs=1)
    assert insights.remaining_life([4 + i * 0.1 for i in range(9)]) == 0


def test_service_freezes_part_and_manual_fault_pauses_timer():
    s = production.initial()
    x = s['plant']['lines']['X']
    for _ in range(30):
        run(s, 1)
        if x['remaining']:
            break
    assert x['remaining']
    frozen = (x['belt'][:], x['remaining'])
    production.command(s, dict(action='service', line='X'))
    with pytest.raises(ValueError):
        production.command(s, dict(action='service', line='X'))
    run(s, 3)
    production.command(s, dict(action='fault', line='X'))
    run(s, 4)
    production.command(s, dict(action='repair', line='X'))
    run(s, 3)
    assert (x['belt'], x['remaining']) == frozen
    m = s['plant']['analysis']['machines']['X']
    assert m['stop'] is None and m['counts']['service'] == 6 and m['counts']['fault'] == 4
    assert m['samples'] == []
    run(s, 100)
    assert all(o['finished'] for o in s['plant']['orders'])


@pytest.mark.parametrize('predictive', [True, False])
def test_simulated_wear_and_recovery(predictive):
    s = production.initial(predictive=predictive)
    production.order(s, 'Y', 24)
    run(s, 700)
    m = s['plant']['analysis']['machines']['Y']
    assert m['services'] == int(predictive)
    assert m['failures'] == int(not predictive)
    assert m['counts']['working'] == 26 * 6
    assert sum(m['counts'].values()) == s['tick']
    assert s['plant']['lines']['Y']['shipped'] == 26
    assert s['plant']['lines']['Y']['downtime'] == (24 if predictive else 120)


def test_existing_v6_db_preserves_wip_and_persists_analysis(tmp_path):
    path = tmp_path / 'factory.db'
    c = Control(path, plant=True)
    run(c.state, 16)
    for k in ('analysis', 'eco', 'predictive'):
        del c.state['plant'][k]
    prev = copy.deepcopy(c.state)
    c.save()
    c.db.close()
    c = Control(path, plant=True)
    assert c.state['jobs'] == prev['jobs']
    assert c.state['plant']['lines'] == prev['plant']['lines']
    assert json.loads(c.view())['insights']['elapsed_s'] == 0
    c.update(dict(action='predictive', enabled=False))
    c.update(dict(action='advance'))
    before = c.view()
    c.db.close()
    c = Control(path, plant=True)
    assert c.view() == before
    c.db.close()
