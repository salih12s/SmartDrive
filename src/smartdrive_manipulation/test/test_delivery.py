"""Optical gate and continuous two-station Gazebo acceptance checks."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

from ament_index_python.packages import get_package_prefix
import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fiducial  # noqa: E402
from rgbd import NoTarget  # noqa: E402


def image():
    frame = np.full((480, 640, 3), 255, np.uint8)
    tag = cv2.resize(fiducial.marker(7), (186, 186), interpolation=cv2.INTER_NEAREST)
    frame[147:333, 227:413] = tag[:, :, None]
    return frame


@pytest.mark.parametrize('angle', [-.06, 0., .06])
def test_marker_pose(angle):
    # Image Y points down. A positive chassis yaw turns the tag clockwise.
    matrix = cv2.getRotationMatrix2D((319.5, 239.5), -math.degrees(angle), 1)
    matrix[:, 2] += [36., 6.]
    view = cv2.warpAffine(image(), matrix, (640, 480), borderValue=(255, 255, 255))
    x, y, yaw = fiducial.estimate(view, 7)
    assert -.010 < x < -.008
    assert .0005 < y < .0025
    assert abs(yaw-angle) < .006


def test_bad_marker():
    for rgb, code in [(image(), 12), (np.zeros_like(image()), 7),
                      (cv2.resize(image(), (320, 480)), 7)]:
        with pytest.raises(NoTarget):
            fiducial.estimate(rgb, code)


@pytest.mark.parametrize('wrong', [True, False], ids=['refuse_wrong_station', 'deliver'])
def test_delivery(tmp_path, wrong):
    package = 'smartdrive_manipulation'
    exe = Path(get_package_prefix(package))/'lib'/package/'pick_place'
    run = subprocess.run([sys.executable, exe, '--wrong-tag' if wrong else '--delivery',
                          '--output', tmp_path], timeout=230)
    assert run.returncode == (2 if wrong else 0)
    result = json.loads((tmp_path/'result.json').read_text())
    with (tmp_path/'trace.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert rows and all(float(r['time']) == pytest.approx(i*.02) for i, r in enumerate(rows, 1))
    if wrong:
        assert result['reason'] == 'missing_or_wrong_marker' and not result['passed']
        assert all(r['stowed'] == '1' for r in rows)
        assert not (tmp_path/'pickup.txt').exists()
        return
    assert result['passed'] and all(result['checks'].values())
    assert [s['marker'] for s in result['stations']] == [7, 12]
    for s in result['stations']:
        assert s['nav2_succeeded'] and s['path_points'] > 2
        assert s['position_error_mm'] <= 4 and s['planning']['measured_collisions'] == 0
        assert s['observations'][-1]['stamp_ns'] < s['stamp_ns'] < s['first_arm_tick']*10**6
        center = s['verified_tick']//20
        stopped = rows[center-26:center]
        assert len(stopped) == 26
        assert all(float(r['speed']) <= .003 and float(r['left_cmd']) == float(r['right_cmd']) == 0
                   for r in stopped)
    loaded = next(i for i, r in enumerate(rows) if r['phase'] == 'loaded')
    release = next(i for i, r in enumerate(rows) if r['phase'] == 'extend')
    travel = rows[loaded+1:release]
    assert float(travel[-1]['part_x']) - float(travel[0]['part_x']) > 1.59
    assert max(float(r['speed']) for r in travel) > .15
    assert all(float(r['part_z']) > .804 for r in travel)
    assert result['placement_error_mm'] <= 10
    assert all(r['stowed'] == '1' for r in rows[-10:])
