"""Check recorded evidence in CI without launching Gazebo, ROS or Isaac Sim."""

import csv
import json
import math
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from zipfile import ZipFile

import pytest

from engineering.ssdrive_family.m03.trials import SCENARIOS, check, inputs, measure
from engineering.ssdrive_family.m04.layout import HOLES, layout
from engineering.ssdrive_family.m07.dispatch import dispatch
from engineering.ssdrive_family.study import HERE, M01


def test_ramp_and_turn_inputs():
    up, cfg = inputs(*SCENARIOS["up"])
    down, _ = inputs(*SCENARIOS["down"])
    gravity = [
        list(map(float, ET.fromstring(sdf).findtext("world/gravity").split())) for sdf in (up, down)
    ]
    assert gravity[0][0] < 0 < gravity[1][0]
    assert all(math.isclose(math.hypot(*v), cfg["gravity"], rel_tol=1e-6) for v in gravity)
    turn, cfg = inputs(*SCENARIOS["turn"])
    assert cfg["yaw_feedback"]
    assert {w.get("link_name") for w in ET.fromstring(turn).findall(".//plugin/wheel")} == {
        f"wheel{i}" for i in range(4)
    }


def test_recorded_motion_and_open_loop_controls(tmp_path):
    record = json.loads((HERE / "m03/results.json").read_text())
    check(record)
    assert record["turn_offset"]["max_normal_n"] > record["turn"]["max_normal_n"]
    assert record["turn_open"]["endpoint_error_m"] > 6
    assert record["turn"]["endpoint_error_m"] < 0.05
    record["turn_offset"]["min_normal_n"] = 0
    with pytest.raises(ValueError):
        check(record)
    trace = tmp_path / "trace.csv"
    trace.write_text("truncated\n1,0,0\n")
    with pytest.raises(ValueError, match="Incomplete"):
        measure(trace, inputs(*SCENARIOS["up"])[1])


@pytest.mark.parametrize(
    ("name", "count"),
    [("SSDrive_S01", 153), ("SSDrive_M01", 82), ("m04/SSDrive_M04", 118), ("SSDrive_L01", 67)],
)
def test_cad_pair(name, count):
    with ZipFile(HERE / f"{name}.FCStd") as model:
        assert model.testzip() is None
        xml = ET.fromstring(model.read("Document.xml"))
        assert len(xml.findall("ObjectData/Object")) == count
    assert (HERE / f"{name}.step").read_bytes().count(b"MANIFOLD_SOLID_BREP") == count


def test_bom_and_plate_follow_layout():
    with (HERE / "m08/bom.csv").open() as f:
        rows = list(csv.DictReader(f))
    expected = Counter(part[0] for part in layout(0, 0))
    assert {r["Kod"]: int(r["Adet"]) for r in rows if r["Kod"] in expected} == expected
    assert sum(expected.values()) == 118
    for dz in (-4, 0, 4):
        for lift in (0, M01["stroke_mm"]):
            parts = list(layout(lift, dz))
            assert Counter(p[0] for p in parts) == expected
            _, _, (_, _, z), (_, _, height), _ = parts[-1]
            assert z + height / 2 == M01["lowered_top_mm"] + lift
    with pytest.raises(ValueError):
        list(layout(56, 0))
    entities = (HERE / "m08/M08-02.dxf").read_text().split("0\nCIRCLE\n")[1:]
    assert len(entities) == len(HOLES) == 21
    for entity, (x, y, d) in zip(entities, HOLES):
        values = entity.splitlines()
        assert [float(values[i]) for i in (3, 5, 9)] == pytest.approx([x, y, d / 2])
    with (HERE / "m08/acceptance.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert {r["Kimlik"] for r in rows} == {f"A{i:02}" for i in range(1, 12)}
    for row in rows:
        if row["Sonuç"] != "Açık":
            assert all(row[key] for key in ("Kayıt", "Sorumlu", "Tarih"))


def test_host_supervisor(tmp_path):
    binary = tmp_path / "supervisor"
    subprocess.run(
        ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "supervisor.c", "test.c", "-o", binary],
        cwd=HERE / "m05",
        check=True,
    )
    subprocess.run([binary], check=True)


def test_recorded_ros_transfer():
    record = json.loads((HERE / "m06/results.json").read_text())
    assert [(e["action"], e["kg"], e["stroke_um"]) for e in record["events"]] == [
        ("lift", 500, 55000),
        ("drop", 500, 0),
        ("lift", 40, 55000),
        ("drop", 40, 0),
    ]
    for name, x in (("outbound", 6), ("return", 0)):
        leg = record[name]
        assert leg["points"] > 1 and leg["error_m"] <= 0.005
        assert leg["pose"][0] == pytest.approx(x, abs=0.005)
        assert leg["error_m"] < leg["nav_error_m"] <= 0.25
    header, size, maximum, grid = (HERE / "m06/cell.pgm").read_bytes().split(b"\n", 3)
    assert header == b"P5" and maximum == b"255" and math.prod(map(int, size.split())) == len(grid)
    assert grid.count(0) == record["occupied"] > 0 and grid.count(254) == record["free_cells"] > 0


def test_dispatch_matches_replay():
    with pytest.raises(ValueError):
        dispatch(520)
    run = dispatch(500)
    assert json.loads(json.dumps(run)) == json.loads((HERE / "m07/mission.json").read_text())
    replay = json.loads((HERE / "m07/isaac.json").read_text())
    assert run["sweep_m"] < run["traffic_gap_m"]
    assert run["loaded_m"] == 7.5 and run["total_m"] == 30
    assert len(run["frames"]) == replay["poses"]
    assert run["frames"][replay["frame"]]["loaded"]
    assert (HERE / "m07/M07.usdc").read_bytes().startswith(b"PXR-USDC")
