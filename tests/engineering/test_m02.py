"""M-02 design arithmetic and recorded Gazebo regressions without requiring Gazebo in CI."""

import json
import math
import xml.etree.ElementTree as ET

import pytest

from engineering.ssdrive_family.m02.evaluate import evaluate
from engineering.ssdrive_family.m02.experiment import cases
from engineering.ssdrive_family.m02.model import G, P, control, sizing, world
from engineering.ssdrive_family.study import HERE, M01


def test_full_load_drive_and_screw():
    spec = sizing(500)
    assert spec["total_kg"] == 620
    assert spec["wheel_rpm"] == pytest.approx(0.50 * 60 / (math.pi * 0.14))
    assert spec["drive_rpm"] == pytest.approx(2728.37, abs=0.01)
    assert spec["flat_nm"] == pytest.approx(5.95, abs=0.01)
    assert sizing(500, 200)["max_nm"] < spec["grade_design_nm"] < spec["max_nm"]
    assert spec["lift_design_n"] == pytest.approx(1.5 * 520 * G)
    assert spec["lift_design_n"] < spec["max_n"]
    assert spec["lift_rpm"] == pytest.approx(2400)
    assert spec["usable_wh"] == pytest.approx(1310.72)


@pytest.mark.parametrize("gross", [39, 500.01, 520, float("nan")])
def test_excluded_before_world_generation(gross):
    with pytest.raises(ValueError):
        world(gross)
    with pytest.raises(ValueError):
        control(gross)


def test_separate_rack_and_force_driven_joints():
    root = ET.fromstring(world(500, (0.08, 0.04)))
    bot = root.find("./world/model[@name='m02']")
    rack = root.find("./world/model[@name='rack']")
    assert not rack.findall("joint")
    assert len(bot.findall("joint[@type='revolute']")) == 4
    assert len(bot.findall("joint")) == 5
    assert sum(float(v.text) for v in bot.findall("link/inertial/mass")) == 120
    assert float(rack.findtext("link/inertial/mass")) == 500
    # The 40 kg empty carrier stays centred.
    com = list(map(float, rack.findtext("link/inertial/pose").split()))
    assert com[:2] == pytest.approx([0.08 * 460 / 500, 0.04 * 460 / 500])
    lift = bot.find("joint[@type='prismatic']")
    assert float(lift.findtext("axis/limit/upper")) == 0.055
    assert float(lift.findtext("axis/limit/effort")) == sizing(500)["max_n"]


def test_incomplete_trace_is_not_a_successful_run(tmp_path):
    trace = tmp_path / "trace.csv"
    trace.write_text("time_s,x_m\n0.001,0\n0.002,0\n")
    with pytest.raises(ValueError, match="samples"):
        evaluate(trace, 500, 1)


def test_recorded_trials_match_geometry_and_inputs():
    record = json.loads((HERE / "m02/results.json").read_text())
    assert record["assumptions"] == P and record["geometry"] == M01
    assert record["excluded_kg"] == [520]
    assert set(record["cases"]) == {name for name, *_ in cases()}
    for name, gross, offset, height, direction in cases():
        case = record["cases"][name]
        assert case["sizing"] == pytest.approx(sizing(gross))
        assert case["goods_offset_m"] == list(offset)
        assert case["goods_height_m"] == (height if gross > 40 else 0)
        assert case["direction"] == direction
        trial = case["measured"]
        assert trial["passed"] and not trial["failed"]
        assert trial["travel_m"] == pytest.approx(6.0, abs=0.01)
        assert sum(trial["cruise_wheel_n"]) == pytest.approx((120 + gross) * G, rel=0.01)
        assert trial["peak_wheel_nm"] == pytest.approx(sizing(gross)["flat_nm"], rel=0.03)
    nominal = record["cases"]["straight_500"]["measured"]
    shifted = record["cases"]["offset_500"]["measured"]
    assert shifted["max_wheel_n"] > nominal["max_wheel_n"] * 1.25
    assert record["estimated_500_return_wh"] == pytest.approx(
        nominal["estimated_pack_wh"] + record["cases"]["return_40"]["measured"]["estimated_pack_wh"]
    )
