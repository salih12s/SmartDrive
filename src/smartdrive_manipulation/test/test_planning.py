"""Exercise planning, refusal and independent contact telemetry in Gazebo."""
import csv
from itertools import islice
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import pick_place as bench  # noqa: E402


BIN = Path(bench.get_package_prefix(bench.PACKAGE)) / 'lib' / bench.PACKAGE


def run_scene(out, mode, expected_code):
    result = subprocess.run([sys.executable, BIN / 'pick_place', mode, '--output', out], timeout=95)
    assert result.returncode == expected_code
    with (out / 'trace.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    return json.loads((out / 'result.json').read_text()), rows


def test_detour(tmp_path):
    report, rows = run_scene(tmp_path, '--obstacle', 0)
    assert report['passed'] and report['vision']['error_mm'] < 2
    assert report['placement_error_mm'] < 10
    plan = report['planning']
    assert plan['status'] == 'executed'
    assert plan['measured_collisions'] == plan['barrier_contact_ticks'] == 0
    assert plan['measured_samples'] == len(rows) == plan['checked_samples'] // 20
    paths = json.loads((tmp_path / 'paths.json').read_text())
    for phase in ('align', 'transfer'):
        leg = plan['legs'][phase]
        assert 'barrier' in leg['direct_collision'].split('/')
        assert leg['waypoints'] > 2
        assert len(paths[phase]['planned']) == leg['steps'] // 20
        assert paths[phase]['planned'][-1] == paths[phase]['reference'][-1]
    # Independent of the planned tool pose, the loose cube must go around
    # the 160 mm wide barrier while it crosses the 40 mm thick section.
    crossing = [r for r in rows if r['phase'] == 'transfer' and abs(float(r['part_y']) - .012) < .02]
    assert crossing
    assert all(abs(float(r['part_x']) - .57) > .08 + .024 for r in crossing)


def test_blocked_before_dispatch(tmp_path):
    report, rows = run_scene(tmp_path, '--blocked', 2)
    assert not report['passed'] and report['planning']['status'] == 'held'
    assert report['vision']['reason'] == 'no_collision_free_path: align'
    assert 'barrier' in report['planning']['legs']['align']['direct_collision']
    assert not rows and report['motion_samples'] == 0
    assert not (tmp_path / 'commands.txt').exists()


def test_contact_counter_positive_control(tmp_path):
    # Observe a known contact using the same Gazebo sensor as the obstacle.
    arm, source, target, _ = bench.prepare(tmp_path, (0, 0), False, False)
    sdf = tmp_path / 'scene.sdf'
    scene = ET.parse(sdf)
    scene.find("world/model[@name='station']/link/collision[@name='tabletop']").set('name', 'barrier')
    scene.write(sdf)
    hold = tmp_path / 'hold.txt'
    bench.write_plan(hold, islice(bench.trajectory(arm, source, target), 400))
    trace = tmp_path / 'trace.csv'
    subprocess.run([BIN / 'bench_physics', sdf, hold, trace], check=True, timeout=20,
                   env={**os.environ, 'GZ_PARTITION': f'v2_contact_{os.getpid()}'})
    with trace.open() as stream:
        ticks = [int(row['barrier_contact_ticks']) for row in csv.DictReader(stream)]
    assert len(ticks) == 20 and 0 < ticks[0] < ticks[-1] <= 400
