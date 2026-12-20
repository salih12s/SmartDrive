"""Factory protocol and planner tests without a running simulator."""

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src/smartdrive_manipulation/scripts'), str(ROOT / 'tools/v3')]

from isaac_shift import IsaacShift
from shift_control import Battery, DOCKS, Shift
from traffic import FIXED, SUPPORTS, actors, route, segment
from verify import verify


class TestCell(Shift):
    __test__ = False

    def travel(self, name):
        self.station = name

    def transfer(self, station, pickup):
        return {}


def command(phase, station, mission='1'):
    return dict(id=phase + mission, missionId=mission, phase=phase, station=station)


def test_station_and_mission_interlocks(tmp_path):
    shift = TestCell(tmp_path)
    with pytest.raises(RuntimeError, match='unavailable'):
        shift.command(command('pickup', 'B'))
    assert shift.command(command('pickup', 'A'))['status'] == 'LOADED'
    assert shift.battery.cycles == 1
    for request in (
        command('pickup', 'A'),
        command('dropoff', 'A'),
        command('dropoff', 'B', '2'),
        command('dropoff', 'D'),
    ):
        with pytest.raises(RuntimeError):
            shift.command(request)
    assert shift.active == '1' and shift.jobs == 0
    shift.battery.wh = 11
    assert shift.command(command('dropoff', 'B'))['status'] == 'DELIVERED'
    assert shift.jobs == 1 and shift.cargo == 'B' and shift.battery.cycles == 1
    shift.command(command('pickup', 'B', '2'))
    assert shift.battery.cycles == 2 and shift.station == 'B'
    assert [json.loads(line)['station'] for line in shift.events.read_text().splitlines()] == list('DABDB')


def test_failed_transfer_does_not_advance_custody(tmp_path):
    shift = TestCell(tmp_path)
    shift.command(command('pickup', 'A'))

    def failed(*_):
        raise RuntimeError('lost part')

    shift.transfer = failed
    with pytest.raises(RuntimeError, match='lost part'):
        shift.command(command('dropoff', 'B'))
    assert shift.jobs == 0 and shift.active == '1' and shift.cargo == 'A'


def test_energy_model():
    battery = Battery(100)
    for dock, loaded in [('A', False), ('D', True)]:
        with pytest.raises(RuntimeError, match='interlock'):
            battery.charge(dock, loaded)
    for value in [-1, float('inf'), float('nan')]:
        with pytest.raises(RuntimeError, match='invalid'):
            battery.consume(value)
    battery.consume(36, -0.2, -0.5, True)
    assert battery.charge('D', False) == pytest.approx(36 * (38 + 49 + 12 + 85) / 180)
    with pytest.raises(RuntimeError, match='depleted'):
        battery.consume(5000)


@pytest.mark.parametrize('delay', [0.65, 30.0])
def test_traffic_feed_stops_and_retries_without_moving(tmp_path, delay):
    shift = IsaacShift.__new__(IsaacShift)
    Shift.__init__(shift, tmp_path)
    shift.xy = DOCKS['A']
    shift.elapsed = 1.0
    shift.last_frame = (0.0, ())
    shift.dropout_until = shift.elapsed + delay
    shift.hold = lambda dt: setattr(shift, 'elapsed', shift.elapsed + dt)
    if delay < 1:
        assert shift.read_traffic()
        assert shift.recoveries == 1 and shift.elapsed == pytest.approx(1.8)
    else:
        with pytest.raises(RuntimeError, match='timeout'):
            shift.read_traffic()
        assert shift.recoveries == 0 and shift.elapsed == pytest.approx(3.0)
    assert shift.xy == DOCKS['A']


def test_forklift_forces_clear_detour():
    start, goal = (1.09, -1.45), DOCKS['B']
    traffic = actors(20.0)
    detour = route(start, goal, traffic)
    assert detour != route(start, goal) and detour[-1] == goal
    for a, b in zip((start,) + detour, detour):
        assert segment(a, b, FIXED + SUPPORTS + traffic)


def test_audit_rejects_tampered_delivery(tmp_path):
    source = ROOT / 'docs/learning/results/v3'
    assert verify(source)['completed'] == 100
    (tmp_path / 'summary.json').write_bytes((source / 'summary.json').read_bytes())
    records = [json.loads(line) for line in (source / 'events.jsonl').read_text().splitlines()]
    next(e for e in records if e.get('status') == 'DELIVERED')['error_mm'] = 11
    (tmp_path / 'events.jsonl').write_text('\n'.join(map(json.dumps, records)))
    with pytest.raises(ValueError, match='placement'):
        verify(tmp_path)
