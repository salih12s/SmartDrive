"""Independent Rev B balance, geometry, control and artifact checks."""

import csv
import json
import math
from itertools import product

import numpy as np
import pytest

from engineering.ssdrive_family.m02.model import G, P, sizing, world
from engineering.ssdrive_family.m04.layout import KG, MOVING, layout
from engineering.ssdrive_family.m04.mass import composite, payload, vehicle_parts
from engineering.ssdrive_family.m04.review import (
    WHEELS,
    A,
    B,
    beam,
    dimensions,
    reactions,
    sheet,
    sweep,
)
from engineering.ssdrive_family.study import HERE


def test_composite_inertia_and_rack():
    m, center, t = composite([(1, (1, 1, 0), (1, 1, 1)), (1, (-1, -1, 0), (1, 1, 1))])
    assert m == 2 and center == (0, 0, 0)
    np.testing.assert_allclose(t, [[7 / 3, -2, 0], [-2, 7 / 3, 0], [0, 0, 13 / 3]])
    for shift in [(0, 0), (0.08, 0.04)]:
        _, c, inertia = composite(payload(500, shift, 0.9))
        assert c[2] == pytest.approx((12 * 0.125 + 28 * 0.265 + 460 * 0.73) / 500)
        assert np.linalg.eigvalsh(inertia).min() > 0
        assert inertia[0, 2] == pytest.approx(-460 * shift[0] * (0.73 - c[2]))
    with pytest.raises(ValueError, match="overhang"):
        world(500, (0.101, 0))


def test_budget_and_lift_follow_cad():
    budget = sheet()["mass"]
    assert budget["item_kg"] + budget["deck_reserve_kg"] + budget[
        "body_reserve_kg"
    ] == pytest.approx(120)
    assert all(v > 0 for v in budget.values())
    with pytest.raises(ValueError, match="budget"):
        vehicle_parts(True, 1)
    assert KG["Wheel"] == P["wheel_kg"]
    assert P["pack_ah"] == 32 and P["pack_v"] == pytest.approx(16 * 3.2)
    for lift in (0, 25, 55):
        _, center, _ = composite(vehicle_parts(True, 20, lift))
        _, zero, _ = composite(vehicle_parts(True, 20))
        assert 1000 * (center[2] - zero[2]) == pytest.approx(lift)


def test_load_grid_balances_and_rejects_lost_contact():
    with (HERE / "m04/loads.csv").open() as f:
        next(f)
        rows = np.loadtxt(f, delimiter=",")
    assert rows.shape == (108, 12)
    np.testing.assert_allclose(rows, list(sweep()), atol=5.1e-6)
    for _, _, angle, _, _, x, y, *load in rows:
        normal = 620 * G * math.cos(math.radians(angle))
        assert sum(load[:4]) == pytest.approx(normal)
        assert np.dot(load[:4], [u for u, _ in WHEELS]) == pytest.approx(
            normal * x / 1000, abs=0.001
        )
        assert np.dot(load[:4], [v for _, v in WHEELS]) == pytest.approx(
            normal * y / 1000, abs=0.001
        )
        assert load[-1] == pytest.approx(min(1000 * A - abs(x), 1000 * B - abs(y)))
    assert not reactions(500, (0.08, 0.04), 0.9, ay=-4)["four_contacts"]
    assert beam(1000, 400, 40, 20, 200000)["deflection_mm"] == pytest.approx(0.25)
    with pytest.raises(ValueError):
        beam(1000, 400, 40, 20, 200000, 11)


def test_recorded_review_and_speed_limit():
    rec = json.loads((HERE / "m04/review.json").read_text())

    def match(actual, expected):
        if isinstance(expected, dict):
            assert actual.keys() == expected.keys()
            for name in expected:
                match(actual[name], expected[name])
        else:
            assert actual == pytest.approx(expected, abs=1e-8, rel=1e-9)

    match(rec, sheet())
    assert rec["shaft"]["von_mises_mpa"] > rec["shaft"]["bending_mpa"] > 0
    assert rec["sensor"]["side_gap_deg"] == pytest.approx(45.04, abs=0.01)
    peaks = rec["drive"]["comparison_nm"]
    limit = sizing(500)["max_nm"] / P["sizing_factor"]
    assert peaks["turn"] < limit < peaks["turn_mid"] < peaks["turn_fast"]
    assert rec["sweep"]["min_n"] > 0
    assert rec["floor_sensitivity_mm"] > 0
    assert all(k > 0 for k in rec["variants"].values())


def test_wheel_travel_and_interfaces():
    data = json.loads((HERE / "m04/checks.json").read_text())
    assert data["solids"] == 118 and data["rack"] == 19 and len(data["cases"]) == 37
    for stroke in (0, 55):
        assert set(product((-4, 4), repeat=4)) <= {
            tuple(r["wheels_mm"]) for r in data["cases"] if r["stroke_mm"] == stroke
        }
    for r in data["cases"]:
        assert r["slats"] == (7 if r["stroke_mm"] >= 25 else 0)
        assert r["grip_gap_mm"] == max(0, 25 - r["stroke_mm"])
        assert min(r["rod_cell_mm"], r["tyre_rail_mm"], r["bearing_rail_mm"]) >= 2
    d = dimensions()
    assert min(d.values()) > 0 and d["bush_engagement_mm"] == 60 and d["ram_engagement_mm"] == 38
    for bad in [(0, 1, 2), (0, 0, 0, 5), float("nan")]:
        with pytest.raises(ValueError):
            list(layout(0, bad))


def test_variant_contacts():
    rec = json.loads((HERE / "contacts.json").read_text())
    assert len(rec["S_tread_mm2"]) == 15 and min(rec["S_tread_mm2"]) > 0
    assert rec["L_0"]["platform_mm2"] == [] and rec["L_70"]["station_mm2"] == []
    assert rec["L_35"]["station_mm2"] == [36000, 36000]
    left, mid, right = rec["L_70"]["platform_mm2"]
    assert 0 < left == right < mid


def test_offline_assembly_tracks_bom():
    data = json.loads((HERE / "m04/geometry.js").read_text().removeprefix("window.ssdriveParts="))
    with (HERE / "m08/coordinates.csv").open() as f:
        coords = list(csv.DictReader(f))
    for mesh, row, (name, _, pos, _, _) in zip(data, coords, layout(0, 0), strict=True):
        assert mesh["key"] == name == row["Kod"]
        assert tuple(mesh["xyz"]) == pos
        assert mesh["kg"] == KG[name]
        assert float(row["Z üst mm"]) - float(row["Z alt mm"]) == pytest.approx(
            55 if name in MOVING else 0
        )
        assert len(mesh["v"]) % 3 == 0 and max(mesh["f"]) < len(mesh["v"]) // 3
