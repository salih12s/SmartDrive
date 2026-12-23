"""Lift sizing screen and A3 interface sheet. Run after module.py."""

import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

here = Path(__file__).resolve().parent
base = here.parents[1]


def read(fn):
    return json.loads(fn.read_text(encoding="utf-8"))


m = read(base / "family.json")["M"]
p = read(base / "m01.json")
with (base / "m08" / "coordinates.csv").open(encoding="utf-8-sig") as f:
    rows = {r["Kod"]: r for r in csv.DictReader(f)}


def z(key):
    return float(rows[key]["Z alt mm"])


s = p["stroke_mm"]
gross = m["target_kg"]
payload = gross - m["example"]["tare_kg"]
if (s, gross, payload, z("Deck"), z("Sill"), p["platform_mm"]) != (
    55,
    500,
    460,
    211,
    38,
    [640, 400],
):
    raise ValueError("Baseline changed, check all dimensions")
for u, r in read(here / "interference.json").items():
    if r["interferences"] or r["top_mm"] != 534 + float(u):
        raise ValueError("Regenerate CAD")
g = 9.80665
factor = 1.5
moment = payload * g * math.hypot(0.08, 0.04)
old_space = z("Deck") - 10 - z("Sill") - 8
old_force = (gross + 20) * factor * g
moving = 40
force = (gross + moving) * factor * g
speed = 0.020
rpm = speed * 1000 * 60
power = force * speed
margin = (260 - s - 100 - 77.5) / 2
old_pair = moment * factor / (4 * 0.06)
lower_mass = sum(float(rows[k]["Birim kg"]) for k in ("Deck", "Grip")) + 4 * (
    0.26 * 2.21 + 0.27 * 0.06 * 0.016 * 7850
)
seat = 370 + 112 + 5
tube = 370 - (69 + 65 + 5)
new_rack = 534 + p["rack_underside_mm"] - p["lowered_top_mm"]
rating = 27760
result = {
    "state": "concept_only",
    "inputs": {
        "gross_kg": gross,
        "offset_load_kg": payload,
        "offset_mm": [80, 40],
        "factor": factor,
        "g_m_s2": g,
        "moving_allocation_kg": moving,
        "speed_mm_s": speed * 1000,
    },
    "static_moment_Nm": moment,
    "factored_moment_Nm": moment * factor,
    "M04": {
        "required_N": old_force,
        "space_mm": old_space,
        "ZE_min_seat_without_protection_mm": 112 + 49 + s + 5,
        "ZE_min_seat_protected_mm": 112 + 69 + s + 5,
        "LMF20_pair_60mm_each_N": old_pair,
        "C0_N": 1370,
        "LMF20_required_rod_mm": s + 42 + 60,
        "rod_mm": 126,
        "rejected": True,
    },
    "M09": {
        "rack_underside_mm": new_rack,
        "rack_clearance_up_mm": 534 + s - new_rack,
        "top_mm": [534, 534 + s],
        "partial_moving_mass_kg": lower_mass,
        "design_N": force,
        "static_catalogue_difference_N": 10000 - force,
        "power_out_W": power,
        "min_efficiency_400W": power / 400,
        "input_rpm": rpm,
        "ideal_seconds": s / (1000 * speed),
        "screw_travel_mm": [5, 60],
        "tube_end_mm": tube,
        "tube_bottom_gap_mm": tube - 228,
        "seat_mm": seat,
        "tip_clearance_mm": 510 - seat - 20,
        "rail_end_margin_mm": margin,
        "C0_N": rating,
        "guide_per_block_by_active_pairs": {
            k: {
                "N": moment * factor / (k * 0.1),
                "C0_over_load": rating * k * 0.1 / (moment * factor),
            }
            for k in (1, 2, 4)
        },
    },
}
if (
    min(margin, tube - 228, 510 - seat - 20) <= 0
    or old_pair <= 1370
    or lower_mass <= 20
):
    raise ValueError("Recheck assumptions")
(here / "results.json").write_text(json.dumps(result, indent=2) + "\n")
ink = "#143045"
teal = "#006d70"
red = "#ba4317"
steel = "#d5e2eb"
green = "#afe0d7"
orange = "#ffd7b4"
fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
a = fig.add_axes([0, 0, 1, 1], xlim=(0, 420), ylim=(0, 297))
a.axis("off")


def rect(x, y, w, h, c="none", col=ink, style="-"):
    a.add_patch(Rectangle((x, y), w, h, fc=c, ec=col, lw=0.8, ls=style))


def line(x, y, X, Y, c=ink, ls="-"):
    a.plot([x, X], [y, Y], color=c, lw=0.55, ls=ls)


def t(x, y, s, size=9, c=ink, b=False, ha="left", r=0):
    a.text(
        x,
        y,
        s,
        fontsize=size,
        color=c,
        weight="bold" if b else "normal",
        ha=ha,
        va="center",
        rotation=r,
    )


def dim(x, y, X, Y, label):
    a.annotate(
        "",
        (x, y),
        (X, Y),
        arrowprops={
            "arrowstyle": "<->",
            "lw": 0.65,
            "shrinkA": 0,
            "shrinkB": 0,
            "color": teal,
        },
    )
    v = x == X
    t(
        (x + X) / 2 - 3 * v,
        (y + Y) / 2 + 3 * (not v),
        label,
        9,
        teal,
        True,
        "center",
        90 * v,
    )


def lines(x, y, labels):
    for i, s in enumerate(labels):
        t(x, y - 7 * i, s, 9.5)


rect(6, 6, 408, 285)
t(13, 281, "SSDrive M    /    Yükseltilmiş kaldırma modülü", 18, ink, True)
t(406, 281, "M09   •   K01    /    A3    /    mm    /    01", 11, teal, True, "right")
for h in (273, 137, 20):
    line(6, h, 414, h)
t(13, 266, "A    Üstten görünüş   •   tabla sökülmüş    1:4", 12, teal, True)
t(221, 266, "B    Önden görünüş   •   alt ve üst sınırlar    1:4", 12, teal, True)
rect(29, 149, 160, 100, steel)
for x in (-210, 210):
    for sign in (-1, 1):
        for y, w, d, c in (
            (141, 60, 22, steel),
            (117, 44, 26, orange),
            (92, 60, 16, green),
        ):
            rect(109 + (x - w / 2) / 4, 199 + (sign * y - d / 2) / 4, w / 4, d / 4, c)
rect(95.25, 175.25, 27.5, 47.5)
rect(91.5, 205.25, 35, 3.5, ink)
rect(98.375, 185.5, 21.25, 32, orange)
rect(126.5, 195.75, 60, 22.5, orange)
t(156.5, 207, "Motor rezervi", 9, ink, True, "center")
line(19, 199, 193, 199, teal, "-.")
line(109, 146, 109, 252, teal, "-.")
for x in (29, 189):
    line(x, 249, x, 257)
for y in (149, 249):
    line(20, y, 29, y)
dim(29, 255, 189, 255, "640")
dim(21, 149, 21, 249, "400")
dim(56.5, 164, 161.5, 164, "420")
for x in (56.5, 161.5):
    line(x, 164, x, 174)
dim(196, 174, 196, 224, "200")
for y in (174, 224):
    line(169, y, 197, y)
t(
    110,
    142,
    "Ray sırt düzlemleri Y = ±100    •    Kılavuz eksenleri X = ±210",
    9,
    teal,
    False,
    "center",
)


def front(x, z, w, h, c, style="-"):
    rect(313 + (x - w / 2) / 4, 155 + (z - 220) / 4, w / 4, h / 4, c, ink, style)


front(0, 220, 640, 8, steel)
front(0, 228, 110, 130, steel)
front(0, 231, 50, 139, orange)
front(0, 358, 110, 12, steel)
front(0, 370, 85, 74, orange)
front(0, 444, 60, 16, orange)
front(0, 460, 20, 27, orange)
front(0, 487, 52, 23, green)
front(190, 362, 240, 90, orange)
for x in (-210, 210):
    front(x, 228, 60, 270, steel)
    front(x, 240, 60, 270, green)
    front(x, 240, 20, 260, teal)
    for z0 in (308.75, 408.75):
        front(x, z0, 44, 77.5, orange)
front(0, 510, 640, 24, green)
front(0, 565, 640, 24, "none", "--")
line(230, 239.75, 396, 239.75, red, "--")
t(
    313,
    255,
    "Taşıyıcı altı   Z559   •   giriş payı 25   •   net kaldırma 30",
    10,
    red,
    True,
    "center",
)
dim(225, 155, 225, 233.5, "314")
dim(402, 233.5, 402, 247.25, "55")
for x, X, y in [
    (225, 233, 155),
    (225, 233, 233.5),
    (393, 402, 233.5),
    (393, 402, 247.25),
]:
    line(x, y, X, y)
t(
    313,
    144,
    "Taban Z220    /    Kriko yüzeyi Z370    /    Tabla üstü Z534 → 589",
    10,
    teal,
    True,
    "center",
)
t(13, 130, "C    ZIMM ZE-10-SN    /    F düzlemi    1:2", 12, teal, True)
rect(28, 25, 55, 95, steel)
rect(34.25, 45.5, 42.5, 64, "none", ink, "--")
rect(40.5, 57.5, 30, 30, "white")
rect(43, 60, 25, 25, orange)
for x in (38, 73):
    for y in (49.5, 105.5):
        a.add_patch(Circle((x, y), 2.125, fc="white", ec=ink, lw=0.75))
line(25, 72.5, 86, 72.5, teal, "-.")
line(55.5, 23, 55.5, 122, teal, "-.")
dim(38, 35, 73, 35, "70")
for x in (38, 73):
    line(x, 35, x, 49.5)
dim(19, 49.5, 19, 105.5, "112")
for y in (49.5, 105.5):
    line(18, y, 38, y)
lines(
    90,
    115,
    [
        "Plaka 110 × 190 × 12",
        "4 × Ø8,5 geçiş • M8",
        "X ±35   /   Y +66 ve −46",
        "Merkez boşluğu 60 × 60",
        "Koruma borusu 50 × 50",
        "Giriş Ø14 k6 • Y32 • Z407",
        "Motor alanı Ø90 × 240",
        "X70 … 310 • seçim açık",
    ],
)
t(90, 49, "Yük yolu", 10, teal, True)
lines(
    90,
    41,
    [
        "Tabla → adaptör → Tr20×4",
        "Kriko → iki gövde sacı → taban",
        "Yan yük → ray çiftleri → dikmeler",
    ],
)
line(201, 20, 201, 137)
t(208, 130, "D    HIWIN HGR20R + HGH20CA   /   ray görünüşü    1:3", 12, teal, True)
rect(229, 27, 20, 90, green)
rect(239 - 10 / 3, 27, 20 / 3, 260 / 3, "white")
for j in range(5):
    for d in (9.5, 6):
        a.add_patch(
            Circle((239, 27 + (10 + 60 * j) / 3), d / 6, fc="none", ec=ink, lw=0.6)
        )
for zz in (347.5, 447.5):
    y = 27 + (zz - 240) / 3
    rect(239 - 22 / 3, y - 38.75 / 3, 44 / 3, 77.5 / 3, orange)
    for i in (-1, 1):
        for j in (-1, 1):
            a.add_patch(
                Circle(
                    (239 + i * 16 / 3, y + j * 18 / 3),
                    0.83,
                    fc="white",
                    ec=ink,
                    lw=0.65,
                )
            )
    line(231, y, 261, y, teal, "-.")
dim(218, 27, 218, 27 + 260 / 3, "260")
for y in (27, 27 + 260 / 3):
    line(217, y, 235, y)
dim(260, 27 + 107.5 / 3, 260, 27 + 207.5 / 3, "100")
lines(
    270,
    116,
    [
        "4 hareketli ray • 8 sabit araba • görünüşte tek çift",
        "Ray 20 × 17,5 × 260 • 5 delik • 10 + 4 × 60 + 10",
        "Ø6 geçiş • Ø9,5 yuva derinliği 8,5 • M5 × 20",
        "Araba 44 × 77,5 • montaj yüksekliği 30",
        "4 × M5 derinlik 6 • akslar 32 × 36",
        "Merkez Z347,5 / 447,5 • uç payı 13,75",
        "Hareketli sırt 60 × 16 × 270 • dikme 60 × 22 × 270",
    ],
)
t(270, 61, "Ön boyutlandırma   /   yalnız statik kaçık yük", 10, teal, True)
lines(
    270,
    52,
    [
        f"Eksenel kuvvet {force / 1000:.2f} kN   •   moment {moment * factor:.1f} Nm",
        f"İki çift etkinse araba başına {moment * factor / 0.2 / 1000:.2f} kN",
        "Duruş freni, düşme kilidi ve bağlantılar açık.",
        "Kaynak ve varsayımlar için README.md dosyasına bakın.",
    ],
)
t(13, 13, "KONSEPT    /    İMALAT İÇİN KULLANILMAZ", 10, red, True)
t(
    405,
    13,
    "Sabit taban ve dikmeler mavi    •    Hareketli sırt ve tabla yeşil    •    Motor hacmi turuncu",
    9,
    ink,
    False,
    "right",
)
fig.savefig(here / "K01.pdf", metadata={"CreationDate": None})
