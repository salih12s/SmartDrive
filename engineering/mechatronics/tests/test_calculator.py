import csv
from dataclasses import replace
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "engineering" / "mechatronics"))

from calculator import (G, HERE, axle_loads, body_velocity, evaluate, feasible_payload,
                        limited_rpm, load_design, load_scenarios, wheel_rpm)


class SizingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(HERE / "design.toml")
        cls.cases = load_scenarios(HERE / "scenarios.toml")
        cls.flat = cls.cases["flat_cruise"]

    def test_kinematics_round_trip_with_reverse(self):
        for linear, yaw in ((.5, 0), (-.25, .75), (0, -1), (.5, 1)):
            with self.subTest(linear=linear, yaw=yaw):
                rpm = wheel_rpm(linear, yaw, self.design.geometry)
                actual_linear, actual_yaw = body_velocity(*rpm, self.design.geometry)
                self.assertAlmostEqual(actual_linear, linear)
                self.assertAlmostEqual(actual_yaw, yaw)

    def test_straight_speed_and_encoder(self):
        kinematics = evaluate(self.design, self.flat)["kinematics"]
        self.assertAlmostEqual(kinematics["left_motor_output_rpm"], 59.68310366)
        self.assertAlmostEqual(kinematics["firmware_straight_limit_m_s"], 0.67020643)
        self.assertAlmostEqual(kinematics["encoder_rpm_per_count_per_sample"], 2.9296875)
        self.assertAlmostEqual(kinematics["max_command_counts_per_sample"], 27.30666667)

    def test_signed_speed_saturation_preserves_curvature(self):
        for left, right in ((-40, 100), (-100, 20), (0, 0)):
            a, b, scale = limited_rpm(left, right, 80)
            self.assertLessEqual(max(abs(a), abs(b)), 80)
            self.assertAlmostEqual(a, left * scale)
            self.assertAlmostEqual(b, right * scale)
        k = evaluate(self.design, self.cases["mixed_ros_command"])["kinematics"]
        self.assertAlmostEqual(k["requested_right_rpm"], 84.7500072)
        self.assertEqual(k["right_motor_output_rpm"], 80)
        self.assertAlmostEqual(k["yaw_rad_s"] / k["linear_m_s"], 2)

    def test_flat_force_torque_and_contact_reaction(self):
        m = evaluate(self.design, self.flat)["mechanical"]
        self.assertAlmostEqual(m["longitudinal_force_n"], 32.65 * G * .025)
        self.assertAlmostEqual(m["wheel_torque_nm_each"], 32.65 * G * .025 * .04)
        self.assertAlmostEqual(m["left_normal_n"], m["right_normal_n"])
        self.assertAlmostEqual(sum(m[name + "_normal_n"] for name in ("left", "right", "rear")),
                               32.65 * G)

    def test_uphill_load_transfer(self):
        args = (self.design.vehicle, self.design.geometry)
        ramp = self.cases["uphill_acceleration"]
        force, reactions, _, _ = axle_loads(*args, ramp, 10, .5, 0)
        _, flat_reactions, _, _ = axle_loads(*args, self.flat, 10, .5, 0)
        self.assertAlmostEqual(force, 32.65 * (.35 + G * (math.sin(math.radians(5))
                                                       + .025 * math.cos(math.radians(5)))))
        self.assertGreater(reactions[2], flat_reactions[2])
        self.assertLess(reactions[0], flat_reactions[0])

    def test_reverse_rolling_and_braking_have_signed_power(self):
        backward = evaluate(self.design, replace(self.flat, linear_m_s=-.5))
        braking = evaluate(self.design, self.cases["downhill_braking"])
        self.assertLess(backward["mechanical"]["longitudinal_force_n"], 0)
        self.assertGreater(backward["energy"]["wheel_mechanical_power_w"], 0)
        self.assertLess(braking["energy"]["wheel_mechanical_power_w"], 0)
        self.assertEqual(braking["energy"]["traction_pack_power_w"],
                         self.design.drive.traction_overhead_w)

    def test_payload_constraints_find_finite_interval_and_empty_case(self):
        self.assertEqual(feasible_payload(10, (-2, 9), (-1, 6)), (2, 3))
        self.assertIsNone(feasible_payload(10, (0, -1), (1, -1)))
        offset = evaluate(self.design, self.cases["off_center_payload"])
        self.assertFalse(offset["checks"]["contact_margin"])
        self.assertLess(offset["mechanical"]["rear_normal_n"], 0)
        limit = offset["mechanical"]["maximum_model_payload_kg"]
        at_limit = evaluate(self.design, replace(self.cases["off_center_payload"], payload_kg=limit))
        reactions = [at_limit["mechanical"][f"{side}_normal_n"] for side in ("left", "right", "rear")]
        self.assertAlmostEqual(min(reactions) / sum(reactions), self.design.vehicle.min_contact_fraction)
        slip = evaluate(self.design, self.cases["low_grip_ramp"])
        self.assertFalse(slip["checks"]["longitudinal_grip"])
        self.assertIsNone(slip["mechanical"]["maximum_model_payload_kg"])

    def test_payload_torque_limit_remains_active_with_strong_grip(self):
        design = replace(self.design, drive=replace(self.design.drive, wheel_continuous_torque_nm=2.3))
        case = self.cases["uphill_acceleration"]
        output = evaluate(design, case)
        self.assertFalse(output["checks"]["torque_margin"])
        flat_mass = design.vehicle.empty_mass_kg
        force_per_kg = output["mechanical"]["longitudinal_force_n"] / (flat_mass + case.payload_kg)
        expected = 2 * 2.3 / (force_per_kg * design.geometry.wheel_radius_m
                             * design.drive.torque_margin) - flat_mass
        self.assertAlmostEqual(output["mechanical"]["maximum_model_payload_kg"], expected)

    def test_energy_model_and_current(self):
        e = evaluate(self.design, self.flat)["energy"]
        self.assertAlmostEqual(e["usable_wh"], 184.32)
        self.assertAlmostEqual(e["required_nominal_ah"],
                               e["average_pack_power_w"] * 3 / (.8 * .9 * 25.6))
        self.assertAlmostEqual(e["runtime_h"], 184.32 / e["average_pack_power_w"])
        self.assertAlmostEqual(e["active_pack_current_at_design_min_a"],
                               e["active_pack_power_w"] / 22.4)
        self.assertAlmostEqual(e["two_motors_rated_traction_rail_w"], 2 * 24 * 3.5 / .95)
        self.assertAlmostEqual(e["rated_standard_discharge_headroom_a"],
                               10 - (e["idle_pack_power_w"] + 3 + 2 * 24 * 3.5 / (.95 * .90)) / 22.4)
        self.assertLess(e["rated_standard_discharge_headroom_a"], 0)
        idle = evaluate(self.design, replace(self.flat, drive_fraction=0))["energy"]
        self.assertEqual(idle["average_pack_power_w"], idle["idle_pack_power_w"])

    def test_each_default_scenario_expected_constraint_failures(self):
        expected = {
            "flat_cruise": set(), "ramp_cruise": {"energy_target"},
            "uphill_acceleration": {"energy_target"}, "downhill_braking": set(),
            "mixed_ros_command": {"loaded_speed_envelope"},
            "off_center_payload": {"contact_margin"},
            "low_grip_ramp": {"longitudinal_grip", "energy_target"},
        }
        self.assertEqual(set(self.cases), set(expected))
        for name, case in self.cases.items():
            with self.subTest(scenario=name):
                result = evaluate(self.design, case)
                self.assertEqual({k for k, passed in result["checks"].items() if not passed},
                                 expected[name])
                self.assertEqual(result["evidence"], "model_estimate")

    def test_reject_invalid_scenario(self):
        for change in ({"payload_kg": -1}, {"linear_m_s": math.inf}, {"grade_deg": 90},
                       {"drive_fraction": 2}, {"grip_coefficient": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(self.design, replace(self.flat, **change))

    def test_cli_csv_json_and_unknown_case(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = [sys.executable, str(HERE / "calculator.py"), "--output", temporary, "--scenario"]
            subprocess.run([*args, "ramp_cruise"], check=True, capture_output=True)
            output = Path(temporary)
            result = json.loads((output / "scenarios.json").read_text())
            self.assertEqual(set(result), {"ramp_cruise"})
            with (output / "scenarios.csv").open() as report:
                row, = csv.DictReader(report)
            self.assertEqual(row["scenario"], "ramp_cruise")
            self.assertEqual(row["checks.energy_target"], "False")
            self.assertEqual(subprocess.run([*args, "unknown"], capture_output=True).returncode, 2)


class RepositoryConsistencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load_design(HERE / "design.toml")
        cls.description = ROOT / "src" / "smartdrive_description"

    def test_urdf_geometry_and_mass(self):
        geometry = self.design.geometry
        yaml = (self.description / "config" / "wheel_geometry.yaml").read_text()
        properties = ET.parse(self.description / "urdf" / "smartdrive.urdf.xacro")
        lookup = {prop.get("name"): prop.get("value")
                  for prop in properties.findall("{http://www.ros.org/wiki/xacro}property")}
        for name, expected in (("wheel_radius", geometry.wheel_radius_m),
                               ("wheel_separation", geometry.wheel_track_m)):
            self.assertEqual(float(re.search(rf"{name}:\s*([\d.]+)", yaml)[1]), expected)
        for name in ("body_length", "body_width", "wheel_width", "wheel_x", "support_x",
                     "support_radius"):
            self.assertEqual(float(lookup[name]), getattr(geometry, name + "_m"))
        mass = 0
        for name, multiplier in (("chassis", 1), ("wheel", 2), ("support_ball", 1)):
            urdf = ET.parse(self.description / "urdf" / "components" / f"{name}.xacro")
            mass += float(urdf.find(".//inertial/mass").get("value")) * multiplier
        self.assertAlmostEqual(mass, self.design.vehicle.empty_mass_kg)
        self.assertAlmostEqual(geometry.body_center_height_m,
                               geometry.wheel_radius_m - float(lookup["wheel_z"]))

    def test_firmware_controller_consistency(self):
        fw = ROOT / "firmware"
        ctrl = self.design.controller
        for file, assignment, expected in (
            ("stm32/control_timer.h", "CONTROL_HZ", ctrl.control_hz),
            ("stm32/encoder_hal.h", "ENCODER_COUNTS_PER_REV =", ctrl.encoder_counts_per_rev),
            ("stm32/motor_hal.c", "PWM_HZ =", ctrl.pwm_hz),
            ("core/motor_control.h", "MOTOR_TIMEOUT_TICKS", ctrl.timeout_ticks),
            ("stm32/main.c", ".max_delta_counts =", ctrl.max_encoder_delta_counts),
            ("stm32/main.c", ".max_target_rpm =", ctrl.max_wheel_rpm),
        ):
            pattern = re.escape(assignment) + r"\s+([\d.]+)"
            self.assertEqual(float(re.search(pattern, (fw / file).read_text())[1]), expected)

    def test_fmea_scoring_and_vendor_references(self):
        with (HERE / "design" / "fmea.csv").open() as fmea:
            rows = list(csv.DictReader(fmea))
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        for row in rows:
            scores = [int(row["initial_" + name]) for name in ("severity", "occurrence", "detection")]
            self.assertTrue(all(1 <= score <= 5 for score in scores))
            self.assertEqual(int(row["rpn"]), math.prod(scores))
            self.assertEqual(row["status"], "open")
        with (HERE / "design" / "bom.csv").open() as bom:
            for row in csv.DictReader(bom):
                if row["status"] == "candidate":
                    self.assertTrue(row["manufacturer_reference"].startswith("https://"))
