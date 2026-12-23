"""FreeCAD mm. M-10 direct tray layout, no four-legged carrier."""

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "m10_geometry", HERE.parent / "assembly.py"
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def revised(diameter=138, length=62):
    yield from (item for item in m.fixed() if not item[0].startswith("Steering drive"))
    for sign in (-1, 1):
        x = 400 * sign
        yield (
            "Steer gear envelope",
            "red",
            m.cylinder((x, 0, 220 + length / 2), diameter / 2, length),
        )
        yield "Steer motor envelope", "metal", m.cylinder((x, 0, 280 + length), 45, 120)


def rim(z):
    for s in (-1, 1):
        for axis in (0, 1):
            x, y = (s * 305, 0) if not axis else (0, s * 188)
            size = (24, 160, 20) if not axis else (160, 24, 20)
            yield "Stop", "gold", m.box((x, y, z + 10), size)
            # Outer foot bears on the metal plate, outside the friction sheet.
            centre = (s * 314, 0, z - 2) if not axis else (0, s * 195.5, z - 2)
            yield (
                "Stop seat",
                "oxide",
                m.box(centre, (6, 160, 4) if not axis else (160, 9, 4)),
            )


def main():
    report = []
    for dia, length in ((107, 52), (138, 62)):
        base = list(revised(dia, length))
        cached = set()
        m.validate(base, checked=cached)
        for opening in (0, 55):
            stack = list(m.upper(opening)) + list(rim(534 + opening))
            for angle in (0, -10.89, 10.89):
                parts = base + list(m.axles(angle)) + stack
                m.validate(parts, checked=cached.copy())
                report.append(
                    {
                        "diameter_mm": dia,
                        "stroke_mm": opening,
                        "angle_deg": angle,
                        "parts": len(parts),
                        "interferences": 0,
                    }
                )
                if dia == 138 and not angle:
                    m.export(parts, HERE / f"M10_tray_{534 + opening}.FCStd")
    (HERE / "geometry.json").write_text(json.dumps(report, indent=2) + "\n")
    print(len(report), report[-1])


if __name__ == "__main__":
    main()
