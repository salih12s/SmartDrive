"""Exercise both successful and missed grasps in a real Gazebo server."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_path
import pytest
import xacro

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import pick_place as bench  # noqa: E402


def test_arm_limits():
    path = get_package_share_path(bench.PACKAGE) / 'urdf/smartdrive_v2.urdf.xacro'
    robot = ET.fromstring(xacro.process_file(str(path)).toxml())
    arm = bench.Arm(robot)
    with pytest.raises(ValueError, match='Unreachable'):
        arm.solve(2, 0, .8, bench.OPEN)
    q = arm.solve(.52, .18, .704, bench.OPEN)
    with pytest.raises(ValueError, match='left_finger'):
        arm.check((*q[:6], .06, .06), q)
    with pytest.raises(ValueError, match='shoulder_pan'):
        arm.check((0., *q[1:]), q)


@pytest.mark.parametrize('miss', [False, True], ids=['transfer', 'misaligned'])
def test_gazebo(tmp_path, miss):
    command = [sys.executable, bench.__file__, '--output', str(tmp_path)]
    if miss:
        command.append('--miss')
    run = subprocess.run(command, timeout=70)
    assert run.returncode == int(miss)
    report = json.loads((tmp_path / 'result.json').read_text())
    assert report['passed'] is (not miss)
    checks = report['checks']
    assert checks['lifted_during_transfer'] is (not miss)
    assert checks['placed_at_target'] is (not miss)
    assert checks['released'] and checks['retracted'] and checks['settled']
    with (tmp_path / 'trace.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    with pytest.raises(ValueError, match='Incomplete'):
        bench.evaluate(rows[:-1], (.52, .18, .704), (.52, -.18, .704))
    if not miss:
        # A correct end point alone must never pass a non-lifting or stuck arm.
        for row in rows:
            if row['phase'] == 'transfer':
                row['part_z'] = '0.704'
            if row['phase'] == 'settle':
                row['palm_z'] = '0.806'
        result = bench.evaluate(rows, (.52, .18, .704), (.52, -.18, .704))
        assert not result['passed']
        assert not result['checks']['lifted_during_transfer']
        assert not result['checks']['retracted']


@pytest.mark.parametrize('extra,expected,reason', [
    ([], (.600, .180, .704), None),
    (['--offset-mm', '-52', '56'], (.468, .236, .704), None),
    (['--empty'], None, 'not_visible'),
    (['--offset-mm', '130', '32'], None, 'Unreachable'),
], ids=['recovered_80mm', 'diagonal', 'empty_table', 'out_of_reach'])
def test_rgbd_bench(tmp_path, extra, expected, reason):
    scenario = [sys.executable, bench.__file__, '--vision', '--output', str(tmp_path)]
    run = subprocess.run(scenario + extra, timeout=95)
    report = json.loads((tmp_path / 'result.json').read_text())
    vision = report['vision']
    assert (tmp_path / 'rgb.png').is_file() and (tmp_path / 'depth.npy').is_file()
    assert json.loads((tmp_path / 'camera.json').read_text())['stamp_ns'] >= 400_000_000
    with (tmp_path / 'trace.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    if expected is None:
        assert run.returncode == 2 and vision['status'] == 'held'
        assert reason in vision['reason']
        assert not rows and not (tmp_path / 'commands.txt').exists()
        return
    assert run.returncode == 0 and report['passed']
    assert vision['center_m'] == pytest.approx(expected, abs=.002)
    assert vision['error_mm'] < 2 and vision['status'] == 'executed'
    assert report['placement_error_mm'] < 10
    assert len(rows) == 560 and rows[0]['phase'] == 'ready'
    assert float(rows[0]['shoulder_pan']) == pytest.approx(-.2395, abs=.001)
    assert any(r['phase'] == 'align' for r in rows)


def test_unreliable_observations_hold():
    import numpy as np
    import rgbd

    # Synthetic 48 mm object at 0.72 m depth with a 30 x 30 pixel top face.
    rgb = np.zeros((480, 640, 3), np.uint8)
    rgb[95:125, 290:320] = [255, 160, 32]
    depth = np.full((480, 640), .72, np.float32)
    k = [450, 0, 320, 0, 450, 240, 0, 0, 1]
    pose = [.55, 0, 1.448, 0, np.pi/2, np.pi/2]

    def detect():
        return rgbd.locate(rgb, depth, k, pose, .048, .68)

    assert detect()['center_m'] == pytest.approx([.526, .208, .704])
    depth[:] = np.nan
    with pytest.raises(rgbd.NoTarget, match='invalid_depth'):
        detect()
    depth[:] = .768
    with pytest.raises(rgbd.NoTarget, match='unexpected_height'):
        detect()
    depth[:] = .72
    rgb[95:125, 340:370] = [255, 160, 32]
    with pytest.raises(rgbd.NoTarget, match='ambiguous'):
        detect()
    k[0] = 0
    with pytest.raises(rgbd.NoTarget, match='invalid_calibration'):
        detect()


def test_camera_joins_exact_timestamps():
    import rgbd

    camera = rgbd.Camera()
    try:
        for key, stamp in [('image', 100), ('camera_info', 100), ('depth_image', 100),
                           ('image', 500_000_000), ('camera_info', 500_000_000),
                           ('depth_image', 600_000_000)]:
            msg = rgbd.CameraInfo() if key == 'camera_info' else rgbd.Image()
            msg.header.stamp.nsec = stamp
            camera.receive(key, msg)
        assert not camera.ready.is_set()
        msg = rgbd.Image()
        msg.header.stamp.nsec = 500_000_000
        camera.receive('depth_image', msg)
        assert camera.ready.is_set() and camera.frame[0] == 500_000_000
    finally:
        for topic in camera.topics:
            camera.node.unsubscribe('/v2/rgbd/' + topic)
