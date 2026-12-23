import json
from xml.etree import ElementTree as ET

import numpy as np
import pytest
from engineering.ssdrive_family.m10 import loads
from engineering.ssdrive_family.m10 import validation as v


def read(name):
    return json.loads((v.HERE / name).read_text())


def test_two_real_pivots_and_free_payload():
    xml, cfg = v.world(*v.CASES["left"])
    w = ET.fromstring(xml).find("world")
    robot = w.find("model[@name='m10']")
    assert len(robot.findall("joint")) == 7 and not w.find(
        "model[@name='rack']"
    ).findall("joint")
    assert sum(float(t.text) for t in w.findall(".//inertial/mass")) == 720
    for i, name in enumerate(("front", "rear")):
        assert robot.findtext(f"joint[@name='{name}']/axis/xyz") == "0 0 1"
        assert robot.findtext(f"joint[@name='drive{i * 2}']/parent") == f"axle{i}"
    assert cfg["half_base_m"] == 0.4 and cfg["max_nm"] == pytest.approx(54.4)


def test_wheel_balance_and_height_sensitivity():
    a = loads.reaction(0, 0, 0, 0, 0)
    assert np.allclose(a, 720 * v.prev.G / 4)
    assert np.allclose(
        loads.reaction(0, 0, 0, 0, 0, height_mm=1) - a, [50, -50, -50, 50]
    )
    r = loads.evaluate()
    assert r == read("loads.json")
    assert sum(p["samples"] for p in r["straight"]) == 567
    assert r["straight"][-1]["margin_N"] > 0
    assert all((p["margin_N"] > 0) == (p["offset_mm"][0] == 40) for p in r["uneven"])


def test_clearance_and_exports():
    s = read("assembly.json")
    assert len(s) == 21 and {r["stroke_mm"] for r in s} == {0, 25, 55}
    assert min(r["min_tire_leg_mm"] for r in s) > 27
    assert all(r["interferences"] == 0 and r["solids"] == 122 for r in s)
    for stem in ("SSDrive_M10", "SSDrive_M10_turn"):
        assert (v.HERE / (stem + ".step")).read_bytes().count(
            b"MANIFOLD_SOLID_BREP"
        ) == 122


def test_regression_including_steering_reserve():
    result = read("gazebo.json")
    assert len(result["comparison"]) == 12 and len(result["results"]) == 14
    assert all(not r["failed"] for r in result["results"].values())
    assert max(v["placed_error_mm"] for v in result["results"].values()) < 160
    assert result["results"]["rise_offset"]["factored_vertical_N"] < 4100
    assert result["results"]["left_rigid"]["steer_peak_Nm"] * 1.5 > v.STEER_NM
    assert result["results"]["left"]["steer_peak_Nm"] * 1.5 < v.STEER_NM
