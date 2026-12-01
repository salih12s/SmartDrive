"""Render the dimensioned SmartDrive envelope and generate an editable OpenSCAD assembly."""

import argparse
import json
from pathlib import Path
import sys
import tomllib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from calculator import axle_loads, load_design, load_scenarios


PALETTE = {
    "battery": ("Batarya", "#13877f"),
    "left_motor": ("Motor", "#d58336"),
    "right_motor": ("Motor", "#d58336"),
    "controller": ("NUCLEO", "#3e70aa"),
    "left_bridge": ("H-köprü", "#9a546e"),
    "right_bridge": ("H-köprü", "#9a546e"),
    "logic_bay": ("5 V / kontrol", "#6d85b5"),
    "power_bay": ("Güç bölmesi", "#ac636a"),
}


def box(ax, center, size, **style):
    ax.add_patch(Rectangle((center[0] - size[0] / 2, center[1] - size[1] / 2), *size, **style))


def line_dimension(ax, start, end, label, offset):
    ax.annotate("", xy=end, xytext=start,
                arrowprops={"arrowstyle": "<->", "color": "#344258", "lw": .9})
    center = ((start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1])
    ax.text(*center, label, ha="center", va="center", fontsize=9,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})


def generate_figure(output, geometry, parts, design):
    g = geometry
    radius, track, wheel_x = g["wheel_radius_m"], g["wheel_track_m"], g["wheel_x_m"]
    support, support_r = g["support_x_m"], g["support_radius_m"]
    width, length, height = g["body_width_m"], g["body_length_m"], g["body_height_m"]
    body_z = g["body_center_height_m"]
    fig, (top, side) = plt.subplots(2, 1, figsize=(11, 10), layout="constrained",
                                    gridspec_kw={"height_ratios": [1.45, 1]})
    outline = dict(facecolor="#f4f7fb", edgecolor="#344258", lw=1.2)
    box(top, (0, 0), (length, width), **outline)
    box(side, (0, body_z), (length, height), **outline)
    top.add_patch(Polygon(((support, 0), (wheel_x, track / 2), (wheel_x, -track / 2)),
                          fill=False, ec="#13877f", ls="--", lw=1.4))
    top.add_patch(Circle((support, 0), support_r, fill=False, ec="#344258", ls=":"))
    side.add_patch(Circle((support, support_r), support_r, fc="#8b99a5", ec="#344258"))
    side.add_patch(Circle((wheel_x, radius), radius, fc="#d0d6df", ec="#344258"))
    side.axhline(0, color="#344258", lw=.8)
    for sign in (1, -1):
        y = sign * track / 2
        pulley_y = y - sign * (g["wheel_width_m"] / 2 + 15.5)
        motor_x = parts["left_motor" if sign == 1 else "right_motor"][0]
        box(top, (wheel_x, y), (2 * radius, g["wheel_width_m"]),
            facecolor="#344258", edgecolor="#222a36")
        top.plot([wheel_x, motor_x], [pulley_y] * 2, color="#b17536", lw=2, zorder=5)
        top.plot(wheel_x, y, marker="o", mfc="#13877f", mec="white", zorder=6)
    for name, (x, y, z, lx, ly, lz) in parts.items():
        label, color = PALETTE[name]
        box(top, (x, y), (lx, ly), fc=color, ec="white", alpha=.88)
        top.text(x, y, label, ha="center", va="center", color="white", fontsize=9)
        if name in ("battery", "left_motor", "controller"):
            box(side, (x, z), (lx, lz), fc=color, ec="white", alpha=.75)
            side.text(x, z, label, ha="center", va="center", color="white", fontsize=9)

    deck = (g["deck_length_m"], g["deck_width_m"])
    box(top, (g["deck_x_m"], 0), deck, fill=False, ec="#79869a", ls=":", lw=1.1)
    side.plot([g["deck_x_m"] - deck[0] / 2, g["deck_x_m"] + deck[0] / 2],
              [g["deck_center_height_m"]] * 2, color="#344258", lw=2)
    case = load_scenarios(HERE.parent / "scenarios.toml")["flat_cruise"]
    _, _, com, _ = axle_loads(design.vehicle, design.geometry, case, case.payload_kg,
                              case.linear_m_s, case.yaw_rad_s)
    for ax, y in ((top, com[1]), (side, com[2])):
        ax.plot(com[0] * 1000, y * 1000, marker="X", mfc="#e23e56", mec="white", ms=9, zorder=6)
        ax.annotate("10 kg ile varsayılan CoM", (com[0] * 1000, y * 1000),
                    xytext=(-9, 18), textcoords="offset points", ha="right", fontsize=8,
                    arrowprops={"arrowstyle": "-", "color": "#777"})

    line_dimension(top, (-length / 2, 265), (length / 2, 265), f"{length:.0f} mm gövde", (0, 9))
    line_dimension(top, (332, -track / 2), (332, track / 2), f"{track:.0f} mm iz", (25, 0))
    line_dimension(side, (332, body_z - height / 2), (332, body_z + height / 2),
                   f"{height:.0f} mm", (20, 0))
    top.annotate("+X ileri", (292, -252), (177, -252), fontsize=9, va="center",
                 arrowprops={"arrowstyle": "->"})
    for ax, label in ((top, "Üst görünüş · destek üçgeni ve bileşen hacimleri"),
                      (side, "Sol görünüş · z zeminden ölçülür")):
        ax.set(xlim=(-335, 400), aspect="equal", xlabel="x (mm)", title=label)
        ax.grid(alpha=.14)
    top.set(ylim=(-270, 288), ylabel="y (mm)")
    side.set(ylim=(-15, 315), ylabel="z (mm)")
    fig.savefig(output, bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    if output.suffix == ".svg":
        svg = output.read_text(encoding="utf-8")
        output.write_text("\n".join(line.rstrip() for line in svg.splitlines()) + "\n", encoding="utf-8")


def generate_scad(output, geo, parts):
    parameters = {key.removesuffix("_m"): value for key, value in geo.items()}
    text = ["// SmartDrive 3A packaging model. Millimetres, ground at z = 0.",
            "// Regenerate from design.toml and layout.toml using render_layout.py.", "$fn = 48;"]
    text.extend(f"{key} = {value:.8g};" for key, value in parameters.items())
    text.extend(f"{name} = {json.dumps(values)};" for name, values in parts.items())
    text.append("""
module envelope(p, hue) {
    color(hue) translate([p[0], p[1], p[2]]) cube([p[3], p[4], p[5]], center = true);
}
module motor(p) {
    color("darkorange") translate([p[0], p[1], p[2]]) rotate([90, 0, 0])
        cylinder(d = p[3], h = p[4], center = true);
}
module wheel(side) {
    color("dimgray") translate([wheel_x, side * wheel_track / 2, wheel_radius])
        rotate([90, 0, 0]) cylinder(h = wheel_width, r = wheel_radius, center = true);
}
module drive_axis(side, p) {
    color("silver") hull() {
        for (point = [[wheel_x, wheel_radius], [p[0], p[2]]])
            translate([point[0], side * (wheel_track / 2 - wheel_width / 2 - 15.5), point[1]])
                rotate([90, 0, 0])
                cylinder(r = 12, h = 10, center = true);
    }
}

envelope([0, 0, body_center_height, body_length, body_width, body_height], [0.68, 0.74, 0.83, 0.18]);
envelope([deck_x, 0, deck_center_height, deck_length, deck_width, 12], [0.32, 0.42, 0.53, 0.35]);
wheel(1);
wheel(-1);
color("silver") translate([support_x, 0, support_radius]) sphere(r = support_radius);
motor(left_motor);
motor(right_motor);
drive_axis(1, left_motor);
drive_axis(-1, right_motor);
envelope(battery, "teal");
envelope(controller, "royalblue");
envelope(left_bridge, "indianred");
envelope(right_bridge, "indianred");
envelope(logic_bay, "cornflowerblue");
envelope(power_bay, "rosybrown");
""")
    output.write_text("\n".join(text), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure", type=Path, required=True)
    parser.add_argument("--scad", type=Path, required=True)
    args = parser.parse_args()
    design = load_design(HERE.parent / "design.toml")
    with (HERE / "layout.toml").open("rb") as stream:
        parts = tomllib.load(stream)
    geo = {key: value * 1000 for key, value in vars(design.geometry).items()}
    with plt.rc_context({"svg.hashsalt": "smartdrive-3a", "svg.fonttype": "none"}):
        generate_figure(args.figure, geo, parts, design)
    generate_scad(args.scad, geo, parts)


if __name__ == "__main__":
    main()
