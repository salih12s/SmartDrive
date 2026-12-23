"""SSDrive design targets and idealised, offline pickup geometry."""

from itertools import pairwise

import pytest

from engineering.ssdrive_family.study import (
    FAMILY,
    HERE,
    M01,
    browser_data,
    check_load,
    clearances,
    cycle,
)


@pytest.mark.parametrize(
    "model, target, carrier",
    [("S", 100, [600, 400]), ("M", 500, [800, 600]), ("L", 1200, [1200, 800])],
)
def test_design_targets(model, target, carrier):
    assert FAMILY[model]["carrier_mm"] == carrier
    assert FAMILY[model]["target_kg"] == target
    assert check_load(model, target)
    assert not check_load(model, target + 0.01)


def test_offline_comparison_tracks_design_files():
    assert (HERE / "study.js").read_text(encoding="utf-8") == browser_data()
    example = FAMILY["M"]["example"]
    assert example["qty"] * example["unit_kg"] + example["tare_kg"] == 440
    assert FAMILY["L"]["target_kg"] - FAMILY["L"]["example"]["tare_kg"] == 1175


def test_m01_entry_and_alignment():
    assert clearances() == {
        "opening_mm": 520,
        "side_mm": 30,
        "end_mm": 80,
        "entry_mm": 25,
        "ground_mm": 30,
    }
    assert clearances(lateral_mm=-30)["side_mm"] == 0
    assert clearances(yaw_deg=4)["side_mm"] < 0
    assert clearances(lateral_mm=15, yaw_deg=-2)["side_mm"] < 0
    assert clearances(yaw_deg=2)["side_mm"] > 0


@pytest.mark.parametrize(
    "change",
    [
        {"rack_foot_mm": 70},
        {"rack_underside_mm": 225},
        {"stroke_mm": 25},
        {"platform_mm": [810, 400]},
        {"station_distance_mm": float("inf")},
    ],
)
def test_no_cycle_without_clearance(change):
    with pytest.raises(ValueError):
        cycle(440, {**M01, **change})


@pytest.mark.parametrize("gross", [40, 250, 440, 500])
def test_m01_drop_and_return(gross):
    poses = cycle(gross)
    by_phase = {row["phase"]: row for row in poses}
    assert by_phase["contact"]["foot_z_mm"] == 0
    assert by_phase["line"]["rack_gross_kg"] == gross
    assert by_phase["line"]["rack_x_mm"] == 6000
    assert by_phase["warehouse"]["rack_gross_kg"] == 40
    assert by_phase["warehouse"]["rack_x_mm"] == 0
    assert poses[0]["robot_x_mm"] == poses[-1]["robot_x_mm"] < 0
    assert poses[-1]["foot_z_mm"] == 0
    for before, after in pairwise(poses):
        if before["rack_x_mm"] != after["rack_x_mm"]:
            for row in (before, after):
                assert row["foot_z_mm"] == 30
                assert row["robot_x_mm"] == row["rack_x_mm"]
                assert row["deck_z_mm"] == M01["rack_underside_mm"] + row["foot_z_mm"]
        if before["rack_gross_kg"] != after["rack_gross_kg"]:
            assert before["foot_z_mm"] == after["foot_z_mm"] == 0
            assert after["phase"] == "unload"


@pytest.mark.parametrize("gross", [39, 500.01, 520, -1, float("nan"), float("inf")])
def test_no_indivisible_m01_trip_outside_targets(gross):
    with pytest.raises(ValueError):
        cycle(gross)
