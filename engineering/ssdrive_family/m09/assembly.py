"""FreeCAD 1.1. Assembly envelopes and drilled drive interface at floor datum."""

import json
import sys
from pathlib import Path

import drive as d
from lift.module import parts as lift

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cad import Y, box, cylinder, export, preview, validate


def plate(x, s):
    shape = box((x, 152 * s, 125), (d.PLATE[0], d.PLATE[2], d.PLATE[1]))
    for u, v, diameter, _ in d.HOLES:
        shape = shape.cut(cylinder((x + u, 152 * s, 100 + v), diameter / 2, 10, Y))
    return shape


def base():
    for x, y in d.WHEELS:
        s = 1 if y > 0 else -1

        def part(start, end, r, x=x, s=s):
            return cylinder((x, s * (start + end) / 2, 100), r, end - start, Y)

        yield "M09-02", "gold", plate(x, s)
        flange = part(140, 148, 60)
        for u, v in d.TAPS:
            flange = flange.cut(cylinder((x + u, s * 144, 100 + v), 3.3, 10, Y))
        gear = part(d.GEAR_END, 140, 47).fuse(flange).fuse(part(148, 207.5, 47))
        yield "TQW070", "metal", gear
        yield "Wheel", "rubber", part(160, 220, 100).cut(part(159, 220 + 1, 77.5))
        yield "Rim", "oxide", part(160, 220, 77.5).cut(part(159, 207.5, 48))
        yield "BMD65", "red", box((x, s * (d.GEAR_END + d.MOTOR_END) / 2, 100), (65, d.MOTOR_L, 65))
        yield "Connector reserve", "glass", box((x, s * (d.GEAR_END - 70), 153.25), (65, 110, 41.5))
    for s in (-1, 1):
        rail = box((0, 128 * s, 200), (980, 40, 40)).cut(box((0, 128 * s, 200), (982, 34, 34)))
        for x, y in d.WHEELS:
            if s * y > 0:
                for u, v in d.FIX:
                    rail = rail.cut(cylinder((x + u, 128 * s, 100 + v), 4.5, 42, Y))
        yield "RHS", "oxide", rail
        yield (
            "Cross",
            "metal",
            box((180 * s, 0, 200), (40, 216, 40)).cut(box((180 * s, 0, 200), (34, 218, 34))),
        )
        yield "Bumper", "rubber", box((500 * s, 0, 200), (20, d.WIDTH, 40))
        yield "Guard", "red", box((0, 224 * s, 143), (980, 2, 144))
        yield "Tray", "metal", box((90 * s, 0, 34), (160, 268, 4))
        for j in (-1, 1):
            yield "Hanger", "oxide", box((166 * s, 126 * j, 108), (8, 16, 144))
        for i in range(8):
            yield "Cell", "bronze", box((90 * s, (i - 3.5) * 29, 83.4), (149.1, 27.1, 94.8))
        yield "Terminals", "glass", box((90 * s, 0, 146), (150, 232, 28))
        yield "Controls reserve", "red", box((0, 181 * s, 100), (300, 68, 120))
        yield "Control tray", "metal", box((0, 174 * s, 38), (300, 80, 4))
        for j in (-1, 1):
            yield "Bracket", "oxide", box((90 * j, 140 * s, 110), (24, 12, 140))


def upper(stroke):
    for i, p in enumerate(lift(stroke)):
        color = {0: "oxide", 3: "gold", 5: "red", 12: "red", 33: "gold", 34: "rubber"}.get(
            i, "metal"
        )
        yield f"Lift {i:02d}", color, p


def rack(gap):
    z = d.ENTRY + gap
    for s in (-1, 1):
        yield (
            "Rack rail",
            "gold",
            box((0, s * 280, z + 15), (800, 40, 30)).cut(box((0, s * 280, z + 15), (802, 34, 24))),
        )
        for k in (-1, 1):
            yield (
                "Rack leg",
                "oxide",
                box((380 * k, 280 * s, gap + d.ENTRY / 2), (40, 40, d.ENTRY)).cut(
                    box((380 * k, 280 * s, gap + d.ENTRY / 2), (34, 34, d.ENTRY + 2))
                ),
            )
    for j in range(-4, 5):
        yield (
            "Rack slat",
            "metal",
            box((j * 95, 0, z + 15), (40, 520, 30)).cut(box((j * 95, 0, z + 15), (34, 522, 24))),
        )


if __name__ == "__main__":
    core = list(base())
    report = {}
    for stroke in (0, 25, 27.5, 55):
        body = core + list(upper(stroke))
        load = list(rack(max(0, d.DECK + stroke - d.ENTRY)))
        validate(body + load)
        if abs(body[-1][2].BoundBox.ZMax - (d.DECK + stroke)) > 1e-5:
            raise ValueError("Lift datum")
        gap = min(body[-1][2].distToShape(s)[0] for name, _, s in load if name == "Rack slat")
        if abs(gap - max(0, d.ENTRY - d.DECK - stroke)) > 1e-5:
            raise ValueError("Rack clearance")
        rack_mass = sum(shape.Volume for _, _, shape in load) * 7850e-9
        contacts = sum(
            body[-1][2].distToShape(s)[0] < 1e-6 for name, _, s in load if name == "Rack slat"
        )
        if contacts != (7 if stroke >= 25 else 0) or rack_mass > d.RACK:
            raise ValueError((contacts, rack_mass))
        report[stroke] = {
            "solids": len(body + load),
            "gap_mm": gap,
            "interferences": 0,
            "rack_profiles_kg": round(rack_mass, 3),
            "contact_slats": contacts,
        }
        if stroke == 0:
            export(body + load, d.HERE / "SSDrive_M09.FCStd")
            preview("M09", body)
            preview("M09-base", core)
            export([core[0]], d.HERE / "M09-02.FCStd")
    (d.HERE / "assembly.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)
