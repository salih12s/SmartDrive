import json
import math
from xml.etree import ElementTree as ET

import numpy as np
import pytest
from engineering.ssdrive_family.m10.chassis import departure as d
from engineering.ssdrive_family.m10.chassis import steering
from engineering.ssdrive_family.m10.chassis import suspension as s


def read(name):
    return json.loads((d.HERE / f"{name}.json").read_text())


def test_plate_and_loaded_mass():
    xml, cfg = d.world(*d.CASES["guided_slip"])
    root = ET.fromstring(xml)
    assert sum(float(t.text) for t in root.findall(".//inertial/mass")) == 235
    assert not root.findall(".//model[@name='rack']/joint")
    assert cfg["stroke_m"] == 0
    assert len(root.findall(".//link[@name='deck']/collision")) == 4 + len(
        ET.fromstring(d.world(0, 0, 0.6)[0]).findall(".//link[@name='deck']/collision")
    )
    for label, p, size in d.stops():
        i = 0 if label.startswith("x") else 1
        assert abs(p[i]) - size[i] / 2 == pytest.approx([0.289, 0.172][i] + 0.004)


def test_departure_offset_is_absolute():
    rows = read("departure")
    assert set(rows) == set(d.CASES)
    assert sum(r["accepted"] for r in rows.values()) == 5
    assert rows["guided_slip"]["max_relative_mm"] < 5
    assert rows["slippery"]["max_relative_mm"] > 150
    for name in ["guided_offset", "guided_reverse"]:
        r = rows[name]
        assert r["motion_only"] and not r["accepted"]
        assert r["max_relative_mm"] < 5 < r["max_abs_offset_mm"]


def test_gravity_balance():
    r = s.run(height_mm=0)
    assert s.KG == s.PARTS[:, 0].sum() == 720
    assert sum(r["initial_N"]) == pytest.approx(s.KG * s.G * math.cos(math.radians(5)))
    assert r["static_factored_N"] == pytest.approx(r["dynamic_factored_N"])
    assert np.allclose(s.B.T @ [1, -1, -1, 1], 0)


def test_warp_and_convergence():
    r = s.run()
    linked = s.run(warp=40)
    assert r["dynamic_factored_N"] > linked["dynamic_factored_N"] > 4100
    assert s.run(warp=40, speed=0.25)["below_reference"]
    assert linked["contact_retained"] and linked["peak_tilt_deg"] == pytest.approx(
        r["peak_tilt_deg"]
    )
    assert s.run(dt=0.00025)["dynamic_factored_N"] == pytest.approx(
        r["dynamic_factored_N"], abs=0.01
    )
    with pytest.raises(ValueError):
        s.run(warp=300)


def test_steering_and_packaging():
    a = np.zeros((4, 9))
    a[:, 0] = np.arange(4) * 0.001
    a[2, 4] = -15
    report = steering.measure(a)
    assert report["pivot"] == "rear" and report["max_rms_Nm"] == 7.5
    a[1, 0] = 0
    with pytest.raises(ValueError):
        steering.measure(a)
    data = read("steering")
    assert len(data["cases"]) == 14
    assert data["peak_design_Nm"] == pytest.approx(
        data["cases"]["left_rigid"]["max_Nm"] * 1.5
    )
    assert data["actuator_margin_Nm"] < 0
    small, large = data["candidates"]
    assert small["reserve_radial_side_mm"] > 0 > large["reserve_radial_side_mm"]
    poses = read("geometry")
    assert len(poses) == 12 and all(
        p["parts"] == 117 and p["interferences"] == 0 for p in poses
    )
