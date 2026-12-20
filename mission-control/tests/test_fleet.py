"""V4 deterministic scheduler, perception, interlocks and restart acceptance."""

import copy
import csv
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'mission-control/fleet'), str(ROOT / 'tools/v4')]
import engine
import planner
from server import Control
import validate
from workpiece import detect


def test_conflicts_include_head_on_and_perpendicular_moves():
    a, b, c = (1, 1), (2, 1), (2, 2)
    assert planner.separation(a, b, b, a) == 0
    assert planner.separation(a, b, b, c) < planner.DIAMETER
    assert planner.separation(a, b, b, (3, 1)) > planner.DIAMETER


def test_different_robots_shared_dock_and_blocked_lane():
    s = engine.initial()
    engine.command(s, {'action': 'lane'})
    for _ in range(9):
        engine.submit(s, 'B', 'Y')
    engine.command(s, {'action': 'start'})
    frames = [validate.frame(s)]
    for _ in range(250):
        engine.step(s)
        frames.append(validate.frame(s))
        assert all(r['pos'] != [3, 2] for r in s['robots'])
        if all(not r['path'] for r in s['robots']) and not engine.metrics(s)['queued']:
            break
    assert validate.audit(frames, s['jobs'])['completed'] == 9
    assert all(r['delivered'] for r in s['robots'])


def test_cannot_close_reserved_lane_or_cancel_assigned_order():
    s = engine.initial()
    engine.submit(s, 'B', 'Y')
    s['running'] = True
    engine.step(s)
    with pytest.raises(ValueError):
        engine.command(s, dict(action='lane'))
    with pytest.raises(ValueError):
        engine.command(s, dict(action='cancel', id=1))


def test_age_priority_and_low_battery():
    s = engine.initial()
    s['robots'][0]['wh'] = 1.0
    s['robots'][1]['wh'] = 2.0
    engine.submit(s, 'A', 'X')
    s['tick'] = 90
    engine.submit(s, 'C', 'Z', 2)
    s['running'] = True
    engine.step(s)
    assert s['jobs'][0]['robot'] == 'AMR-03'
    assert s['jobs'][1]['state'] == 'queued'
    assert all(r['mode'] == 'charging' and not r['path'] for r in s['robots'][:2])


def test_restart_preserves_custody_and_reservations_but_requires_resume(tmp_path):
    db = tmp_path / 'cell.db'
    controller = Control(db)
    controller.update(dict(action='submit', source='A', target='X'))
    controller.update(dict(action='start'))
    for _ in range(12):
        controller.update()
        if any(r['loaded'] for r in controller.state['robots']):
            break
    previous = json.loads(controller.view())
    assert any(r['loaded'] for r in previous['robots'])
    controller.db.close()
    controller = Control(db)
    controller.update()
    resumed = json.loads(controller.view())
    assert not resumed['running'] and resumed['robots'] == previous['robots']
    controller.update(dict(action='start'))
    for _ in range(50):
        controller.update()
    assert not controller.state['running']
    assert list(csv.DictReader(io.StringIO(controller.export().decode())))[0]['state'] == 'completed'
    controller.db.close()


@pytest.mark.parametrize('problem', ['missing', 'multiple', 'color', 'shape', 'invalid_depth', 'calibration'])
@pytest.mark.parametrize('classifier', ['qda', 'deep'])
def test_detector_refuses_unsafe_input(problem, classifier):
    rgb = np.zeros((80, 120, 3), dtype=np.uint8)
    rgb[:] = [250, 160, 48]
    d = np.full((80, 120), 0.77)
    d[28:52, 10:34] = 0.722
    k = [361, 0, 60, 0, 361, 40, 0, 0, 1]

    def locate():
        return detect(
            rgb,
            d,
            k,
            (0, 0, 1.45, 0, math.pi / 2, math.pi / 2),
            0.048,
            0.68,
            (-0.1, 0.1, -0.1, 0.1),
            classifier=classifier,
        )

    assert locate()['confidence'] >= 0.95
    if problem == 'missing':
        d[:] = 0.77
    if problem == 'multiple':
        d[28:52, 75:99] = 0.722
    if problem == 'color':
        rgb[:] = [174, 44, 62]
    if problem == 'shape':
        d[28:52, 34:56] = 0.722
    if problem == 'invalid_depth':
        d[:] = np.nan
    if problem == 'calibration':
        k[4] = 0
    with pytest.raises(ValueError):
        locate()


def test_audit_rejects_synthetic_collision_and_missing_cargo():
    summary, trace = validate.run(4)
    assert summary['completed'] == 120 and summary['rejected'] == 6
    assert summary['charges'] > 0 and min(summary['by_robot']) > 0
    for damage in ('collision', 'missing'):
        frames = copy.deepcopy(trace['frames'])
        if damage == 'collision':
            frames[1][0][:2] = frames[1][1][:2]
        else:
            next(item for frame in frames for item in frame if item[3])[3] = False
        with pytest.raises(ValueError):
            validate.audit(frames, trace['jobs'])
