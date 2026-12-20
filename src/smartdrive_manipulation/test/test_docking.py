"""Test the mobile station contract and the real isolated Nav2/Gazebo experiment."""
import csv
from dataclasses import replace
import json
import math
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_prefix
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import docking as dock  # noqa: E402


REST = dock.State(0, -.001, 0., .08, 0., 0., 0., 0., 0., 17., 17., 0., 0., 0., 1.)


def test_continuous_dwell():
    stable = [replace(REST, tick=i*20) for i in range(26)]
    assert dock.dwell(stable) is None
    assert dock.dwell(stable[:-1]) == 'short_dwell'
    assert dock.dwell(stable[:10] + stable[11:]) == 'missing_feedback'
    stable[14] = replace(stable[14], speed=.01)
    assert dock.dwell(stable) == 'short_dwell'
    assert dock.dwell(stable + [replace(REST, tick=i*20) for i in range(26, 42)]) is None


def test_invalid_station_state():
    for fault in (dict(x=-.12), dict(y=.005), dict(yaw=.02), dict(omega=-.05),
                  dict(speed=.004), dict(stowed=0), dict(contacts=1), dict(pitch=.05),
                  dict(roll=-.02), dict(z=.06), dict(left_cmd=.001), dict(right_cmd=-.001),
                  dict(x=math.nan), dict(yaw=math.inf)):
        assert replace(REST, **fault).rejection() is not None


def test_station_transform():
    frame = dock.DockFrame(replace(REST, x=.002, y=-.002, yaw=.011))
    for p in ((.60, .18, .704), (.52, -.18, .704)):
        assert frame.world(frame.local(p)) == pytest.approx(p)
    bounds = frame.box((.57, .012, .82), (.16, .04, .28))
    for x in (.49, .65):
        for y in (-.008, .032):
            corner = frame.local((x, y, .82))
            assert all(abs(corner[i]-bounds[i]) <= bounds[i+3]/2 + 1e-9 for i in (0, 1))


def test_velocity_requires_fresh_command():
    from geometry_msgs.msg import TwistStamped
    from station_nav import Approach

    nav = Approach.__new__(Approach)
    nav.node, nav.stale_stops = Mock(), 0
    clock = nav.node.get_clock().now()
    clock.nanoseconds = 1_000_000_000
    msg = TwistStamped()
    msg.header.stamp.sec = 1
    msg.twist.linear.x = .2
    nav.command(msg)
    assert nav.velocity() == (.2, 0.)
    clock.nanoseconds += 251_000_000
    assert nav.velocity() == (0., 0.) and nav.stale_stops == 1
    clock.nanoseconds -= 251_000_000
    assert nav.velocity() == (0., 0.)
    nav.command(msg)
    assert nav.velocity() == (.2, 0.)


@pytest.mark.parametrize('short', [False, True], ids=['dock_and_transfer', 'wrong_station'])
def test_mobile_bench(tmp_path, short):
    package = 'smartdrive_manipulation'
    binary = Path(get_package_prefix(package)) / 'lib' / package / 'pick_place'
    mode = '--dock-short' if short else '--dock'
    run = subprocess.run([sys.executable, binary, mode, '--output', tmp_path], timeout=145)
    assert run.returncode == (2 if short else 0)
    report = json.loads((tmp_path / 'result.json').read_text())
    result = report['docking']
    assert result['nav2_succeeded'] and result['path_points'] > 2
    assert ET.parse(tmp_path / 'scene.sdf').find(".//joint[@name='bench_anchor']") is None
    with (tmp_path / 'trace.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    assert float(rows[0]['base_x']) == pytest.approx(dock.START_X, abs=.001)
    assert float(rows[-1]['base_x']) - float(rows[0]['base_x']) > 1.2
    assert float(rows[-1]['left_rad']) > 15 and float(rows[-1]['right_rad']) > 15
    assert any(float(r['speed']) > .15 for r in rows)
    assert all(r['stowed'] == '1' for r in rows if r['phase'] in ('drive', 'dock', 'brake', 'scan'))
    if short:
        assert not report['passed'] and result['reason'] == 'outside_capture_zone'
        assert result['arrival_error_mm'] > 100 and report['arm_motion_samples'] == 0
        assert all(r['stowed'] == '1' for r in rows)
        assert not (tmp_path / 'commands.txt').exists() and not (tmp_path / 'rgb.png').exists()
        return
    assert report['passed'] and result['status'] == 'docked'
    assert result['position_error_mm'] <= 4 and result['max_drift_mm'] <= 5
    assert report['planning']['barrier_contact_ticks'] == result['pedestal_contact_ticks'] == 0
    assert report['placement_error_mm'] <= 10
    image_ns = json.loads((tmp_path / 'camera.json').read_text())['stamp_ns']
    assert image_ns >= (result['verified_tick']+400)*1_000_000
    times = {phase: next(float(r['time']) for r in rows if r['phase'] == phase)
             for phase in ('drive', 'scan', 'unfold', 'grip', 'transfer', 'fold', 'parked')}
    assert list(times.values()) == sorted(times.values())
    assert times['unfold'] > image_ns * 1e-9
    idle = [r for r in rows if result['verified_tick'] - 500 <= round(float(r['time'])*1000)
            <= result['verified_tick']]
    assert len(idle) == 26 and all(float(r['speed']) <= .003 for r in idle)
    assert all(float(r['left_cmd']) == float(r['right_cmd']) == 0 for r in rows
               if float(r['time']) >= times['unfold'])
    assert rows[-1]['stowed'] == '1'
