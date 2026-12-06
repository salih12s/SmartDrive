"""Keep filter inputs, simulator reference, and the sole dynamic TF authority distinct."""

from pathlib import Path
import unittest

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "src" / "smartdrive_simulation" / "config"


def read(name):
    return yaml.safe_load((CONFIG / name).read_text(encoding="utf-8"))


class FusionConfigurationTests(unittest.TestCase):
    def test_only_wheel_twist_and_gyro_z_are_fused(self):
        params = read("ekf.yaml")["ekf_filter_node"]["ros__parameters"]
        self.assertEqual(params["odom0"], "/odometry/wheel")
        self.assertEqual(params["imu0"], "/imu/data")
        self.assertEqual([i for i, enabled in enumerate(params["odom0_config"]) if enabled],
                         [6, 7, 11])
        self.assertEqual([i for i, enabled in enumerate(params["imu0_config"]) if enabled],
                         [11])
        self.assertEqual(len(params["imu0_config"]), 15)
        self.assertEqual(len(params["odom0_config"]), 15)

    def test_default_bridge_contains_no_reference_or_dynamic_tf(self):
        bridges = read("sensor_bridge.yaml")
        self.assertEqual({entry["ros_topic_name"] for entry in bridges}, {"/scan", "/imu/data"})
        self.assertTrue(all(entry["direction"] == "GZ_TO_ROS" and
                            entry["qos_profile"] == "SENSOR_DATA" for entry in bridges))
        reference, = read("reference_bridge.yaml")
        self.assertEqual(reference["ros_topic_name"], "/ground_truth/odometry")

    def test_ekf_owns_odom_tf_in_fusion_mode(self):
        filter_params = read("ekf.yaml")["ekf_filter_node"]["ros__parameters"]
        wheel_params = read("fusion_drive.yaml")["drive"]["ros__parameters"]
        self.assertTrue(filter_params["publish_tf"])
        self.assertFalse(wheel_params["enable_odom_tf"])
        self.assertEqual(filter_params["world_frame"], "odom")
        self.assertEqual(filter_params["base_link_frame"], "base_link")
