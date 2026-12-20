"""Continuous factory integration and independent checks on the recorded poses."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

from ament_index_python.packages import get_package_prefix
import pytest
from sensor_msgs.msg import LaserScan

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from factory_nav import FactoryNav, factory_map, forward_clearance  # noqa: E402
from factory_ops import STATIONS  # noqa: E402


def test_static_geometry():
    grid = factory_map([(1., .75, .40, 2.3)])
    assert grid.header.frame_id == 'map'
    assert grid.data[190*400+240] == 100
    assert grid.data[190*400+260] == 0


def test_lidar_corridor():
    scan = LaserScan(angle_min=-1., angle_increment=.1, range_min=.06, range_max=10.)
    scan.ranges = [math.inf]*21
    scan.ranges[0] = .4  # outside the width of the chassis
    scan.ranges[9] = scan.ranges[10] = .3
    assert math.isinf(forward_clearance(scan))
    scan.ranges[11] = .3
    assert forward_clearance(scan) == pytest.approx(.511, abs=.002)


def test_drive_interlock():
    nav = FactoryNav.__new__(FactoryNav)
    nav.physics = object()
    nav.state = SimpleNamespace(tick=300)
    nav.clearance, nav.holds, nav.stale_stops = .49, [], 0
    # Capture only the wheel command at the boundary of the physics process.
    with patch('factory_nav.docking.step', side_effect=RuntimeError('capture')) as step:
        for fresh, requested, expected in [
                (True, (.25, .01), ('brake', 0., 0.)),
                (True, (.25, .60), ('drive', 0., .60)),
                (False, (.25, .60), ('brake', 0., 0.))]:
            nav.fresh = lambda: fresh
            with pytest.raises(RuntimeError, match='capture'):
                nav.tick(*requested)
            step.assert_called_with(nav.physics, *expected)
        assert nav.stale_stops == 1


def test_shift(tmp_path):
    package = 'smartdrive_manipulation'
    exe = Path(get_package_prefix(package))/'lib'/package/'pick_place'
    run = subprocess.run([sys.executable, exe, '--factory', '--output', tmp_path], timeout=550)
    metrics = json.loads((tmp_path/'result.json').read_text())
    assert run.returncode == 0 and metrics['passed'], metrics.get('reason')
    assert metrics['completed_jobs'] == 2
    assert all(metrics['checks'].values())
    assert all(count > 10 for count in metrics['samples'].values())
    with (tmp_path/'trace.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == round(metrics['duration_s']*50)
    assert all(abs(float(r['time'])-.02*i) < 1e-6 for i, r in enumerate(rows, 1))
    assert not any(int(r['pedestal_contact_ticks']) or int(r['barrier_contact_ticks']) for r in rows)
    assert any(1.2 < float(r['cart_travel']) < 1.7 and float(r['speed']) < .003 for r in rows)
    assert float(rows[-1]['cart_travel']) >= 3.
    assert [s['station'] for s in metrics['stations']] == list('ABBCD')
    pick_a, place_b, pick_b, place_c, home = metrics['stations']
    for s in metrics['stations']:
        _, x, y = STATIONS[s['station']]
        assert s['position_error_mm'] <= 4
        assert s['observations'][-1]['stamp_ns'] > s['observations'][0]['stamp_ns']
        at_stop = rows[s['verified_tick']//20-1]
        assert math.dist((x, y), (float(at_stop['base_x']), float(at_stop['base_y']))) < .006
        if s is not home:
            assert s['verified_tick'] < s['first_arm_tick'] < s['end_tick']
            assert s['planning']['measured_collisions'] == 0
    for pickup, dropoff in ((pick_a, place_b), (pick_b, place_c)):
        assert dropoff['placement_error_mm'] <= 10
        assert dropoff['loaded_travel_m'] > 2.9
        assert dropoff['loaded_turn_rad'] > math.pi/2
        assert dropoff['minimum_loaded_lift_mm'] >= 100
        camera = json.loads((tmp_path/pickup['station']/'camera.json').read_text())
        assert pickup['verified_tick'] < camera['stamp_ns']/1e6 < pickup['first_arm_tick']
    # Use the previous delivery's measured final cube pose as an independent reference.
    actual = rows[place_b['end_tick']//20-1]
    assert math.dist(pick_b['vision']['center_m'], [float(actual['part_'+k]) for k in 'xyz']) < .004
    assert rows[-1]['stowed'] == '1'


def test_resume_trace_at_verified_release(tmp_path):
    import delivery

    path = tmp_path / 'trace.csv'
    prefix = 'time,phase,speed\n0.02,brake,0\n'
    path.write_text(prefix+'0.04,drive,.2\n')
    assert delivery.trace(tmp_path, (1, len(prefix))) == delivery.trace(tmp_path)[1:]
    with pytest.raises(RuntimeError, match='invalid delivery trace'):
        delivery.trace(tmp_path, (0, len(prefix)))


@pytest.mark.parametrize('failures', [1, 3])
def test_nav2_retries_are_bounded(tmp_path, failures):
    from unittest.mock import Mock

    from factory_dispatch import GazeboShift

    nav = Mock()
    nav.go.side_effect = [RuntimeError('Nav2 error 1')] * failures + [[]]
    shift = GazeboShift(tmp_path, nav, None, None, {}, None, RuntimeError)
    with patch('factory_dispatch.visual_stop'):
        if failures == 3:
            with pytest.raises(RuntimeError, match='Nav2 error'):
                shift.travel('A')
            assert shift.station is None and shift.recoveries == 0
        else:
            shift.travel('A')
            assert shift.station == 'A' and shift.recoveries == 1
    assert nav.go.call_count == min(failures+1, 3)
    assert nav.brake.call_count == 50*shift.replans
