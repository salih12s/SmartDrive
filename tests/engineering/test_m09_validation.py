"""M-09 numerical regression. Preserve failures as well as successful scenarios."""

import json
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from engineering.ssdrive_family.m09 import validation as v


def test_offset_and_passage_boundary():
    e = v.envelope()
    assert sum(r["cases"] for r in e["rows"]) == 567
    assert e["rows"][-1]["factored_N"] == pytest.approx(v.d.calculate()["radial_1p5_n"])
    x, y = e["theoretical_zero_margin_mm"]
    assert x == pytest.approx(55.67, abs=0.02) and x == 2 * y
    assert v.sweep(x - 1, y)["margin_N"] > 0 > v.sweep(x + 1, y)["margin_N"]
    assert e["passage_mm"]["2"] > 0 > e["passage_mm"]["3"]


def test_independent_payload_and_geometry():
    sdf, cfg = v.world(*v.CASES["rise_offset"])
    root = ET.fromstring(sdf)
    masses = [float(i.text) for i in root.findall(".//inertial/mass")]
    assert sum(masses) == 720 and masses[-1] == 500 and cfg["stroke_m"] == 0.055
    assert len(root.findall(".//joint")) == 5
    for i, centre in enumerate(v.d.WHEELS):
        pose = root.findtext(f".//link[@name='wheel{i}']/pose")
        assert np.fromstring(pose, sep=" ")[:3] == pytest.approx(
            [centre[0] / 1000, centre[1] / 1000, 0.1]
        )
    assert float(
        root.findtext(".//collision[@name='rack6_collision']/pose").split()[2]
    ) == pytest.approx(0.574)
    assert float(root.findtext(".//joint[@name='lift']/axis/limit/upper")) == 0.055


def test_stroke_scan():
    s = json.loads((v.d.HERE / "stroke-results.json").read_text())
    assert len(s) == 15 and s[0]["gap_mm"] == 25 and s[-1]["stroke_mm"] == 55
    for r in s:
        assert r["parts"] == 114 and r["interferences"] == 0
        assert r["contact_slats"] == (7 if r["stroke_mm"] >= 25 else 0)


def test_scenario_outcomes():
    out = json.loads((v.d.HERE / "validation-results.json").read_text())
    runs = out["gazebo"]
    assert runs.keys() == v.CASES.keys()
    assert not runs["flat"]["failed"] and not runs["flat_offset"]["failed"]
    assert all(r["min_foot_mm"] > 27 and r["max_slip_mm"] < 0.1 for r in runs.values())
    for k in ("rise", "fall_offset"):
        assert 12 < runs[k]["placed_error_mm"] < 14 and "placed_xy" in runs[k]["failed"]
    assert (
        runs["rise_tight"]["factored_vertical_N"]
        < v.LIMIT
        < runs["rise_reduced"]["factored_vertical_N"]
    )
    assert .4 < runs["rise_reduced"]["vertical_over_reference_s"] < .5
    assert runs["rise_tight"]["vertical_over_reference_s"] == 0
    assert .5 < runs["flat"]["deceleration_travel_m"] < .52
    for k in ("left", "left_slow", "left_soft", "right_offset"):
        assert "route" in runs[k]["failed"] and runs[k]["placed_error_mm"] > 1000


def test_bad_trace_rejected():
    _, cfg = v.world(*v.CASES["flat"])
    with pytest.raises(ValueError):
        v.measure(np.zeros((10, 23)), cfg)
