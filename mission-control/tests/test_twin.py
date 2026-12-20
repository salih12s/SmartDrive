"""V5 acceptance without ROS or an installed simulator."""

import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'mission-control/fleet'), str(ROOT / 'tools/v5')]
from server import REPLAYS, snapshot
from replay import frames
from deep_vision import score
from engine import observe


@pytest.mark.parametrize('source', ['transfer', 'gazebo', 'stm32-pty'])
def test_twin_requires_fresh_matching_data(tmp_path, source):
    folder = tmp_path / source
    folder.mkdir()
    path = folder / 'latest.json'
    assert not snapshot(tmp_path, source)['live']
    path.write_text('{')
    assert not snapshot(tmp_path, source)['live']
    example = json.loads((REPLAYS / f'{source}-replay.json').read_text())[1]
    for offset, expected in [(0, True), (-3, False), (10, False)]:
        path.write_text(json.dumps(dict(example, source=source, at=time.time() + offset)))
        assert snapshot(tmp_path, source)['live'] == expected
    path.write_text(json.dumps(dict(example, source='other', at=time.time())))
    assert not snapshot(tmp_path, source)['live']
    assert not snapshot(tmp_path, '../gazebo')['live']


def test_replay_drops_mapping_after_sim_clock_reset(tmp_path):
    with (tmp_path / 'frames.jsonl').open('w') as out:
        for n in (20, 21, 0, 1, 2):
            out.write(json.dumps(dict(stamp=n, pose=[n, 0, 0, 0, 0], scan=[[1, 2]], gyro=0.1)) + '\n')
    rows = list(frames(tmp_path, 'gazebo'))
    assert [r['t'] for r in rows] == [0, 1, 2]
    assert rows[0]['pose'][0] == 0


def test_transfer_replay_tracks_three_independent_loads():
    rows = json.loads((REPLAYS / 'transfer-replay.json').read_text())
    assert rows[0]['phase'] == 'settle' and rows[-1]['phase'] == 'verify'
    assert all(a['t'] < b['t'] for a, b in zip(rows, rows[1:]))
    drive = [r for r in rows if r['phase'] == 'drive']
    assert drive
    for i in range(3):
        lane = i * 2 - 2
        for frame in drive:
            robot = frame['robots'][i]
            assert robot['part'][2] > 0.804
            assert math.dist(robot['part'], robot['tool']) < 0.025
            assert 0.042 < robot['gap'] < 0.053
        assert math.dist(rows[0]['robots'][i]['part'], [-1, lane + 0.54, 0.704]) < 0.001
        for row in rows:
            if row['phase'] == 'verify':
                robot = row['robots'][i]
                assert math.dist(robot['part'], [0.5, lane + 0.54, 0.704]) < 0.01
                assert robot['gap'] > 0.075


def test_live_recordings_include_motion_and_faults():
    motors = json.loads((REPLAYS / 'stm32-pty-replay.json').read_text())
    assert any(f.get('motor', {}).get('state') == 'FAULT' for f in motors)
    assert any(float(f.get('motor', {}).get('measured_left_rpm', 0)) > 0 for f in motors)
    scans = json.loads((REPLAYS / 'gazebo-replay.json').read_text())
    assert any(f.get('scan') and abs(f.get('gyro', 0)) > 0.05 and abs(f['pose'][3]) > 0.02 for f in scans)


def test_neural_gate_on_simulated_parts():
    assert observe({'id': 1, 'sample': 'normal'})['model'] == 'rgbd-mlp-v1'
    with pytest.raises(ValueError, match='no verified workpiece'):
        observe({'id': 2, 'sample': 'defect'})
    for paint in [(130, 160, 170), (245, 220, 40), (176, 47, 66), (40, 190, 168), (35, 45, 54), (0, 0, 0)]:
        assert score(np.full((32, 32, 3), paint, np.uint8)) < 0.95
