"""Regression coverage for time alignment, angle wrapping, and error calculation."""

import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "sensor_fusion"))

from odometry_metrics import Sample, Series, compare, local, wrap


class OdometryMetricsTests(unittest.TestCase):
    def test_interpolation_wraps_yaw_across_pi(self):
        a, b = Sample(0, 1, 2, math.radians(179)), Sample(.1, 3, 4, math.radians(-179))
        middle = Series([a, b]).at(.05)
        self.assertAlmostEqual(abs(middle.yaw), math.pi)
        self.assertEqual((middle.x, middle.y), (2, 3))

    def test_no_extrapolation_or_large_gap(self):
        series = Series([Sample(1, 0, 0, 0), Sample(2, 1, 0, 0)])
        self.assertIsNone(series.at(.9))
        self.assertIsNone(series.at(2.1))
        self.assertIsNone(series.at(1.5))
        self.assertEqual(series.at(2).x, 1)

    def test_non_monotonic_clock_is_rejected(self):
        with self.assertRaises(ValueError):
            Series([Sample(2, 0, 0, 0), Sample(2, 1, 0, 0)])

    def test_independent_se2_origin_removes_offset_and_initial_heading(self):
        frame = Sample(1, 10, 8, math.pi / 2)
        pose = local(Sample(2, 10, 9, math.pi), frame)
        self.assertAlmostEqual(pose.x, 1)
        self.assertAlmostEqual(pose.y, 0)
        self.assertAlmostEqual(pose.yaw, math.pi / 2)

    def test_metrics_report_bias_and_endpoint(self):
        truth = [Sample(i / 10, i, 0, 0) for i in range(4)]
        wheel = [Sample(i / 10, 1.2 * i, 0, .1 * i) for i in range(4)]
        result, _ = compare(truth, {"wheel": wheel, "filtered": truth}, 0, .3)
        self.assertEqual(result["samples"], 4)
        self.assertAlmostEqual(result["wheel"]["final_position_error_m"], .6)
        self.assertAlmostEqual(result["wheel"]["yaw_rmse_rad"], math.sqrt(.14 / 4))
        self.assertEqual(result["filtered"]["position_rmse_m"], 0)

    def test_comparison_uses_common_samples_only(self):
        truth = [Sample(i / 10, i, 0, 0) for i in range(4)]
        result, _ = compare(truth, {"wheel": truth[1:], "filtered": truth[:-1]}, 0, .3)
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["eligible_reference_samples"], 4)
        self.assertAlmostEqual(wrap(2 * math.pi - .1), -.1)
