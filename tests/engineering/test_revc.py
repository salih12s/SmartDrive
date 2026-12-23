"""Replay Rev C mechanics checks without CAD, drawing or GUI dependencies."""

import json
import math

import pytest

from engineering.ssdrive_family.l02 import loads, transmission
from engineering.ssdrive_family.m09 import drive
from engineering.ssdrive_family.s02 import study as small
from engineering.ssdrive_family.study import HERE


def read(name):
    return json.loads((HERE / name).read_text())


def test_s02_pocket_and_payload():
    data = small.calculate()
    assert data == read("s02/results.json")
    assert data["example_gross_kg"] == pytest.approx(37.19)
    assert data["candidate_series_max_kg"] < data["target_gross_kg"] - small.s.TARE
    assert data["poses"][1]["min_pocket_mm"] > 0 > data["poses"][2]["min_pocket_mm"]
    assert data["hub_plus_cap_excess_mm"] == 5
    assert read("s02/geometry.json")["deck_bolt_relief_mm"] == [2.5, 2.5]


def test_m09_moments_and_reversed_load():
    data = drive.calculate()
    assert data == read("m09/results.json")
    assert data["cases"] == 108
    assert data["min_n"] > 0
    assert data["radial_1p5_n"] > 4100 > 1.5 * data["reduced_offset_max_n"]
    assert data["side_1_deg_mm"] > data["side_2_deg_mm"] > 0 > drive.clearance(3)
    assert data["grade_design_nm"] < data["torque_nm"]
    test = drive.reaction(80, 40, -5, -0.35, -0.1)
    assert test["wheel_n"] == pytest.approx(data["max_case"]["wheel_n"][::-1])
    assert sum(test["wheel_n"]) == pytest.approx(720 * 9.80665 * math.cos(math.radians(5)))
    assert sum(f * x for f, (x, _) in zip(test["wheel_n"], drive.WHEELS)) == pytest.approx(
        sum(test["wheel_n"]) * test["centre_mm"][0]
    )


def test_m09_plate_and_lift_fit():
    assert drive.dxf() == (HERE / "m09/M09-02.dxf").read_text()
    assert drive.dxf().count("CIRCLE") == 11
    assert len(drive.TAPS) == 8
    for i, (x, y) in enumerate(drive.TAPS):
        assert math.hypot(x, y) == pytest.approx(54)
        assert math.degrees(math.atan2(y, x)) % 360 == pytest.approx(22.5 + 45 * i)
    lift = read("m09/lift/results.json")
    assert lift["M04"]["rejected"]
    assert lift["inputs"]["moving_allocation_kg"] == drive.MOVING
    assert lift["M09"]["top_mm"] == [drive.DECK, drive.UP]
    assert lift["M09"]["rack_underside_mm"] == drive.ENTRY
    assembly = read("m09/assembly.json")
    assert list(assembly) == ["0", "25", "27.5", "55"]
    for stroke, row in assembly.items():
        assert row["rack_profiles_kg"] < drive.RACK
        assert row["interferences"] == 0
        assert row["gap_mm"] == max(0, drive.ENTRY - drive.DECK - float(stroke))
        assert row["contact_slats"] == (0 if row["gap_mm"] else 7)


def test_l02_pitch_load_and_contact():
    data = loads.solve()
    assert json.loads(json.dumps(data)) == read("l02/results.json")
    assert data["pad_min_mm"] > data["old_grip_overlap_mm"] > 0 > data["old_example_mm"]
    assert data["jack_design_N"] < 10000
    assert len(data["belt_layout"]) == 6
    delta = transmission.R - transmission.r
    for row in data["belt_layout"]:
        c = row["centre_mm"]
        arc = math.radians(row["wrap_deg"])
        length = (
            2 * math.sqrt(c * c - delta * delta)
            + arc * transmission.r
            + (2 * math.pi - arc) * transmission.R
        )
        assert length == pytest.approx(row["pitch_mm"])
        assert math.hypot(
            row["motor_x_mm"] - row["wheel_x_mm"], row["motor_z_mm"] - 100
        ) == pytest.approx(c)
    peak = max(row["outer_N"] for row in data["bearing_sensitivity"])
    assert 11200 < data["outer_bearing_N"] < peak < 16000
    assert [row["stroke_mm"] for row in read("l02/geometry.json") if row["collisions"] == 0] == [
        0,
        35,
        70,
    ]


@pytest.mark.parametrize(("model", "count"), [("S02", 154), ("M09", 114), ("L02", 132)])
def test_assembly_evidence(model, count):
    step = HERE / model.lower() / f"SSDrive_{model}.step"
    assert step.read_bytes().count(b"MANIFOLD_SOLID_BREP") == count
    assert (HERE / f"{model}.jpg").stat().st_size > 10000
    if model == "M09":
        rows = read("m09/assembly.json").values()
    elif model == "L02":
        rows = read("l02/geometry.json")
    else:
        rows = [read("s02/geometry.json")]
    assert all(item["solids"] == count for item in rows)


def test_s02_six_pack_fit_and_duty_limit():
    data = small.calculate()["BITO_43_19031"]
    assert data["min_side_and_top_mm"] == [13.5, 17, 26]
    assert data["AKL_kg"] < data["sample_kg"] <= data["EN13117_kg"]
    assert data["sample_kg"] + data["tare_and_dividers_max_kg"] == 100
    assert (HERE / "s02/S02_6pack.step").read_bytes().count(b"MANIFOLD_SOLID_BREP") == 8


def test_revc_index_and_drawing_set():
    import re

    page = (HERE / "index.html").read_text()
    for link in re.findall(r'(?:href|src)="([^"]+)"', page):
        if not link.startswith(("#", "https:", "http:")):
            assert (HERE / link.split("#")[0]).is_file(), link
    assert (HERE / "SSDrive_RevC.pdf").read_bytes().startswith(b"%PDF-")
