"""Generate the L02 dimensioned A3 sheets."""

import json

from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle

if __package__:
    from . import transmission as tr
    from .loads import ROOT, solve
else:
    import transmission as tr
    from loads import ROOT, solve

navy = "#17334b"
teal = "#00695e"
wood = "#eac089"
steel = "#b6ccd7"
green = "#91d7c7"
orange = "#ca5429"


def txt(x, y, t, size=10, c=navy, bold=False, rot=0, ha="left"):
    plt.text(
        x,
        y,
        t,
        ha=ha,
        va="center",
        fontsize=size,
        color=c,
        fontweight="bold" if bold else "normal",
        rotation=rot,
    )


def line(x, y, X, Y, c=navy, ls="-", lw=0.75):
    plt.gca().add_line(Line2D([x, X], [y, Y], color=c, lw=lw, ls=ls))


def dim(x, y, u, v, p, label):
    vert = x == u

    def pt(a, b):
        return (b, a) if vert else (a, b)

    a, b, h = (y, v, x) if vert else (x, u, y)
    for i in (a, b):
        line(*pt(i, h), *pt(i, p + 2 * (1 if p > h else -1)), teal, lw=0.5)
        line(*pt(i - 1, p - 1), *pt(i + 1, p + 1), teal)
    line(*pt(a, p), *pt(b, p), teal)
    txt(
        *pt((a + b) / 2, p + (-3 if vert else 3)), label, 9, teal, True, 90 if vert else 0, "center"
    )


def panel(n, title, scale):
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.axis("off")
    ax.set(xlim=(0, 420), ylim=(0, 297), aspect="equal")
    txt(14, 280, "SSDrive   /   L02", 20, navy, True)
    txt(95, 280, title, 17, teal, True)
    txt(405, 280, f"0{n}    /    04", 12, navy, True, ha="right")
    line(14, 269, 406, 269, teal, lw=1.2)
    line(14, 24, 406, 24, teal, lw=1.2)
    txt(14, 15, "A3   •   mm   •   %100 baskı   •   " + scale, 10, navy, True)
    txt(
        405,
        15,
        "MEKANİK ÖN İNCELEME     /     İMALAT İÇİN KULLANILMAZ",
        10,
        orange,
        True,
        ha="right",
    )


def view(x0, y0, s):
    def rect(x, y, a, b, color="none", ls="-"):
        plt.gca().add_patch(
            Rectangle(
                (x0 + (x - a / 2) / s, y0 + (y - b / 2) / s),
                a / s,
                b / s,
                fc=color,
                ec=navy,
                lw=0.75,
                ls=ls,
            )
        )

    def circle(x, y, r, color="none"):
        plt.gca().add_patch(Circle((x0 + x / s, y0 + y / s), r / s, fc=color, ec=navy, lw=0.8))

    return rect, circle


def note(y, title, *rows):
    txt(274, y, title, 11, teal, True)
    for i, row in enumerate(rows):
        txt(274, y - 9 - 7 * i, row)


def render(d):
    with PdfPages(ROOT / "L02.pdf") as pdf:
        panel(1, "Palet ve istasyon   /   Alt görünüş", "1:6")
        r, _ = view(137, 144, 6)
        for y, w in ((-350, 100), (0, 145), (350, 100)):
            r(0, y, 1200, w, wood)
        for y in (-395, 395):
            r(0, y, 1200, 50, steel)
        r(0, 0, 1060, 700, "none", "--")
        r(0, 0, 1040, 690)
        for y, w in ((-322.5, 45), (0, 145), (322.5, 45)):
            r(0, y, 1040, w, green)
        line(26, 144, 250, 144, teal, "-.")
        line(137, 62, 137, 224, teal, "-.")
        dim(37, 214, 237, 214, 247, "1200 ±3")
        dim(137 - 520 / 6, 201.5, 137 + 520 / 6, 201.5, 231, "1040")
        dim(37, 144 - 400 / 6, 37, 144 + 400 / 6, 20, "800 ±3")
        dim(237, 144 - 370 / 6, 237, 144 + 370 / 6, 256, "740")
        dim(137 + 520 / 6, 86.5, 137 + 520 / 6, 201.5, 213, "690")
        txt(
            37,
            49,
            "X →    /    +Y yukarı    •    Kesik çizgi tabla dış sınırı 1060 × 700",
            10,
            navy,
            True,
        )
        note(
            240,
            "01    EPAL 1   /   1200 × 800 × 144",
            "Ahşap alt tahtalar 100 / 145 / 100 × 22.",
            "Mavi raylar 50 × 40, eksen Y = ±395.",
            "Yeşil alanlar düz kaplama izdüşümüdür.",
            "Köşe pahları ve eğrilik gösterilmedi.",
        )
        note(
            182,
            "02    Yanal örtüşme",
            "Rayda nominal 30, kaplamada 45 mm.",
            "L01 kaplaması dış tahtada 25 mm bırakır.",
            "L02 her iki yana 20 mm ekler.",
            "Tabla ile ray arası nominal 20 mm.",
        )
        note(
            124,
            "03    Her arayüzde ±5 mm ve ±0,5°",
            f"Kaplama / dış tahta ≥ {d['pad_min_mm']:.1f} mm",
            f"Ray / dış tahta ≥ {d['dock_min_mm']:.1f} mm",
            f"Tabla / ray serbest aralık ≥ {d['side_clear_mm']:.1f} mm",
            "İdeal düz yüzey ve sıfır X kaçıklığında.",
            "Bunlar saha toleransı önerisi değildir.",
        )
        pdf.savefig()
        plt.close()
        panel(2, "Ağır şasi   /   Üstten ve aks detayı", "Plan 1:6   •   Detay 1:2")
        r, c = view(137, 161, 6)
        r(0, 0, 1280, 640, "none", "--")
        for k in (-1, 1):
            r(0, k * 200, 1200, 70, steel)
            for x in (-435, 0, 435):
                r(x, k * 216, 30, 182, wood)
                r(x, k * 277, 200, 50, navy)
                for y in (175, 225):
                    r(x, k * y, 90, 19, green)
            r(k * 305, 0, 160, 470, steel)
            for s in (-1, 1):
                r(k * 305, s * 95, 85, 128, wood)
                r(k * 305, s * 105, 60, 60)
        line(22, 161, 251, 161, teal, "-.")
        for x in (64.5, 137):
            dim(x, 207, x + 72.5, 207, 230, "435")
        dim(137 - 305 / 6, 200, 137 + 305 / 6, 200, 244, "610")
        dim(37, 161 - 277 / 6, 37, 161 + 277 / 6, 20, "554")
        dim(137 + 305 / 6, 143.5, 137 + 305 / 6, 178.5, 253, "210")
        txt(
            32,
            84,
            "Dış sınır 1280 × 640   /   X sağa, Y yukarı   /   Tabla, tahrik ve palet gizli",
            10,
            navy,
            True,
        )
        txt(32, 66, "6 × Ø200 × 50     •     2 × boyuna profil 1200 × 70 × 90 × 6", 10)
        txt(32, 54, "2 × köprü 160 × 470 × 20     •     Kriko eksenleri X ±305, Y ±105", 10)
        r, c = view(256, 145, 2)
        r(200, 190, 70, 90, steel)
        r(200, 190, 58, 78, "white")
        for y in (175, 225):
            r(y, 100, 19, 90, green)
            r(y, 100, 19, 72, steel)
        r(277, 100, 50, 200, wood)
        r(277, 100, 60, 60, steel)
        r(216, 100, 182, 30, navy)
        line(313, 195, 414, 195, teal, "-.")
        line(309, 145, 413, 145)
        dim(343.5, 173, 368.5, 173, 130, "50")
        dim(368.5, 173, 394.5, 173, 130, "52")
        dim(382, 145, 382, 245, 304, "Ø200")
        note(
            108,
            "Aks kesiti    /    +Y dışarı →",
            "Mil Ø30, göbek boyu 60, kama 8 JS9.",
            "6306 yatak eksenleri Y 175 ve 225.",
            "Profil alt yüzü Z145, aks Z100.",
            "Mil omuzları, keçeler ve gergi açık.",
            "Konsol yükü dış yatakta 2,04 katına çıkar.",
        )
        pdf.savefig()
        plt.close()
        panel(3, "Kaldırma   /   Kapalı konum ve delik düzeni", "Kesit 1:4   •   Detay 1:1")
        r, c = view(133, 58, 4)
        for k in (-1, 1):
            r(k * 395, 435, 50, 40, steel)
            r(k * 395, 207.5, 50, 415, steel)
            r(k * 200, 190, 70, 90, steel)
            r(k * 95, 292, 128, 74, wood)
            r(k * 105, 157, 50, 196, wood)
            r(k * 105, 337, 39, 16, steel)
            r(k * 105, 356, 20, 22, navy)
            r(k * 105, 381.5, 50, 29, green)
            c(k * 73, 292, 7, navy)
        r(0, 245, 150, 20, steel)
        for sign in (-1, 1):
            r(sign * 185, 245, 100, 20, steel)
        r(0, 406, 700, 20, steel)
        r(0, 418, 690, 4, green)
        for y, w in ((-350, 100), (0, 145), (350, 100)):
            r(y, 466, w, 22, wood)
        line(21, 58, 241, 58)
        for z, h in ((420, 25), (455, 17), (490, 9)):
            dim(45.5 if z != 455 else 28, 58, 45.5 if z != 455 else 28, 58 + z / 4, h, str(z))
        line(45.5, 180.5, 220.5, 180.5, orange, "--")
        dim(191.75, 58, 191.75, 121.75, 252, "255")
        dim(159.25, 58, 159.25, 72.75, 194, "59")
        txt(25, 242, "X = +305 kesiti   /   Y sağa, Z yukarı", 12, navy, True)
        txt(
            25,
            227,
            "Z490   •   tam açık kaplama (kesik)      Z455   •   ray      Z420   •   kapalı",
            10,
            teal,
        )
        txt(
            25,
            40,
            "Strok 70    /    İlk 35 boşluk, son 35 kaldırma    /    Yalnız alt tahtalar görünür.",
            10,
        )
        r, c = view(335, 176, 1)
        r(0, 10, 85, 128, wood)
        r(0, 0, 60, 60, "white")
        for x in (-35, 35):
            for y in (-46, 66):
                c(x, y, 4.25, "white")
        line(284, 176, 386, 176, teal, "-.")
        line(335, 116, 335, 254, teal, "-.")
        dim(300, 130, 370, 130, 109, "70")
        for y, Y in ((130, 176), (176, 242)):
            dim(370, y, 370, Y, 394, str(Y - y))
        txt(335, 165, "60 × 60", 11, navy, True, ha="center")
        note(
            88,
            "ZE-10-SN   /   Kriko alt bağlantısı",
            "4 × Ø8,5   •   Şablon 85 × 128",
            "Vida merkezi sıfır, yukarı araç içine.",
            "Karşı tarafta yönü 180° döndür.",
            "Delme öncesi sipariş resmiyle eşleştir.",
        )
        pdf.savefig()
        plt.close()

        panel(4, "Altı tahrik   /   Şaşırtmalı yerleşim", "X–Z izdüşümü 1:2   •   Sağ ve sol ayrı")
        for k, base in ((1, 144), (-1, 65)):
            # Outside drives at +X. Scale 1:2 in X,Z.
            x = 435
            left = 77
            scale = 2
            mx, z, c, pitch, wrap = tr.station(x, k)
            rect, circle = view(left, base, scale)
            rect(mx - x, z - 100, 90, 90, steel)
            circle(0, 0, tr.R, wood)
            circle(0, 0, 15, "white")
            circle(mx - x, z - 100, tr.r, wood)
            circle(mx - x, z - 100, 7.5, "white")
            for u, v in tr.tangent(x, k):
                line(
                    left + tr.R * u / 2,
                    base + tr.R * v / 2,
                    left + (mx - x + tr.r * u) / 2,
                    base + (z - 100 + tr.r * v) / 2,
                    teal,
                    "-",
                    1.6,
                )
            dim(left, base, left + (mx - x) / 2, base, base - 34, f"{mx - x:.2f}")
            txt(171, base + 18, "+Y   /   Yüksek" if k > 0 else "−Y   /   Alçak", 11, teal, True)
            txt(171, base + 8, f"Z = {z:.2f}   •   C = {c:.2f}")
            txt(171, base - 2, f"L = {pitch}   •   sarım {wrap:.1f}°")
            txt(171, base - 12, "Bölüm çemberleri gösterildi.")
        txt(22, 253, "Ön teker X = +435, Z = 100   /   Y ekseni boyunca bakış", 12, navy, True)
        txt(22, 241, "Arka çiftte X ve Y ters çevrilir. Orta iki motor alçak, X = ±114,32.", 10)
        note(
            250,
            "04    /    Paketleme",
            "Aynı eksende 350 > 330 mm.",
            "Uç çiftlerde Z farkı 103,97 mm.",
            "Gövde arası 13,97 mm kalır.",
            "90 × 90 × 137 zarf, çıkış Ø15 × 38.",
            "Çıkış ekseni ortada varsayıldı.",
        )
        note(
            189,
            "05    /    Aktarım geometrisi",
            "5 mm adım, 18 ve 72 diş, 4:1.",
            "Bölüm çapları Ø28,65 ve Ø114,59.",
            "Kayış ekseni |Y| = 143, en 15.",
            "Gergi ve dişler modellenmedi.",
            "Çekiş farkı yaklaşık 880 N.",
        )
        note(
            129,
            "06    /    Seçim açık",
            "Gevşek kol 100…600 N varsayımı.",
            f"Dış yatak en çok {max(a['outer_N'] for a in d['bearing_sensitivity']) / 1000:.2f} kN.",
            f"İç yatak en çok {max(a['inner_N'] for a in d['bearing_sensitivity']) / 1000:.2f} kN.",
            "Fren, muhafaza, montaj ayağı ve",
            "kablo bükümü yer ister.",
        )
        note(
            68,
            "07    /    Kaynaklar",
            "Motor boyutları StepperOnline",
            "F55B120-48GU-30S / 5GU50KB.",
            "Kayış ölçüleri tasarım varsayımı.",
        )
        pdf.savefig()
        plt.close()


if __name__ == "__main__":
    result = solve()
    (ROOT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    render(result)
