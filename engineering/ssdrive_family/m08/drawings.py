"""Generate review drawings, a nominal plate DXF and parts list from the M-04 CAD parameters."""

import csv
import itertools
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, Rectangle

from ..m04.layout import HOLES, KG, PLATE, ROUTES, layout
from ..m04.review import sheet
from ..study import ROOT

HERE = Path(__file__).parent
OUT = ROOT / "build/ssdrive_family/m08"
INK = "#192f42"
RED = "#b42d1c"
GRAY = "#51687a"
LINE = "#a9bdca"
PARTS = {
    "Rail": "Boyuna taşıyıcı",
    "Beam": "Enine taşıyıcı",
    "Tray": "Hücre tablası",
    "Cell": "LF32 ölçü referansı",
    "Clamp": "Yan tutucu",
    "Terminals": "Terminal alanı",
    "Cheek": "Kaldırma kirişi yan plakası",
    "Bearing": "Yatak hacmi",
    "LiftGear": "Açısal aktarma hacmi",
    "Sill": "Alt kaldırma kirişi",
    "Flange": "Burç flanşı",
    "Angle": "Yan konsol",
    "Support": "Kapak desteği",
    "SideShelf": "Yan raf",
    "Power": "Güç kanalı",
    "Signal": "Sinyal kanalı",
    "Branch": "Yan geçiş",
    "Feed": "Düşey kablo geçişi",
    "MCU": "STM32 kutusu",
    "IPC": "ROS bilgisayar kutusu",
    "Driver": "Tahrik sürücüsü",
    "BMS": "Batarya yönetimi",
    "DCDC": "Yardımcı besleme",
    "IO": "Giriş çıkış modülü",
    "Marker": "İstasyon algılayıcı",
    "Fuse": "Dağıtım ve koruma",
    "LiftCtrl": "Kaldırma sürücüsü",
    "Mount": "Sensör tablası",
    "Scan": "Navigasyon tarayıcısı",
    "Cover": "Üst kapak",
    "Rim": "Çevre tamponu",
    "Wheel": "Teker",
    "Gear": "Redüktör",
    "Motor": "Tahrik motoru",
    "Shaft": "Mil",
    "Truck": "Motor tablası",
    "Pad": "Elastomer hacmi",
    "Bridge": "Üst bağlantı plakası",
    "LiftDrive": "Kaldırma tahriki",
    "ScrewCase": "Vidalı mil gövdesi",
    "Ram": "İtici",
    "Bushing": "Kılavuz burç",
    "Rod": "Kılavuz mil",
    "Deck": "Hareketli tabla",
    "Grip": "Kaymaz kaplama",
}
colours = {
    "gold": "#edb032",
    "bronze": "#e8b974",
    "rubber": "#495864",
    "metal": "#bfceda",
    "red": "#d45140",
    "oxide": "#77343a",
    "glass": "#44738e",
    "lens": "#2d7894",
}


def bom():
    counts = Counter(row[0] for row in layout(0, 0))
    if PARTS.keys() != counts.keys() or PARTS.keys() != KG.keys():
        raise ValueError("Mismatch between layout, mass and parts list")
    with (
        (HERE / "bom.csv").open("w", newline="", encoding="utf-8") as f,
        (HERE / "coordinates.csv").open("w", newline="", encoding="utf-8") as loc,
    ):
        writer = csv.writer(f, lineterminator="\n")
        position = csv.writer(loc, lineterminator="\n")
        position.writerow(
            ["ID", "Kod", "X mm", "Y mm", "Z alt mm", "Z üst mm", "Birim kg", "Geometri"]
        )
        writer.writerow(["Kod", "Ad", "Adet", "Ölçü mm", "Toplam kg", "Durum"])
        sizes = defaultdict(set)
        for i, (low, high) in enumerate(zip(layout(0, 0), layout(55, 0), strict=True), 1):
            key, _, (x, y, z), size, kind = low
            sizes[key].add(("Ø" if len(size) == 2 else "") + " × ".join(f"{n:g}" for n in size))
            position.writerow([i, key, x, y, round(z, 4), round(high[2][2], 4), KG[key], kind])
        for key, desc in PARTS.items():
            writer.writerow(
                [
                    key,
                    desc,
                    counts[key],
                    " / ".join(sorted(sizes[key])),
                    round(KG[key] * counts[key], 4),
                    "Ayrılmış boşluk" if key in ROUTES else "Ön yerleşim ve kütle tahmini",
                ]
            )
        for k, desc in [
            ("STP", "Bağımsız durdurma sistemi"),
            ("ZPOS", "Strok ve sınır ölçümü"),
            ("LOAD", "Yük ve varlık algısı"),
            ("WIRE", "Kablo ve konektör seti"),
            ("FIX", "Bağlantı ve muhafaza detayları"),
            ("HOLD", "Yük tutma freni"),
        ]:
            writer.writerow([k, desc, 1, "", "", "Seçim ve yerleşim açık"])


def dxf():
    data = []

    def emit(*args):
        data.extend(map(str, args))

    emit(0, "SECTION", 2, "HEADER", 9, "$INSUNITS", 70, 4, 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES")
    a, b = PLATE[0] / 2, PLATE[1] / 2
    corners = [(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)]
    for (x, y), (u, v) in itertools.pairwise(corners):
        emit(0, "LINE", 8, "OUTLINE", 10, x, 20, y, 30, 0, 11, u, 21, v, 31, 0)
    for x, y, d in HOLES:
        emit(0, "CIRCLE", 8, "HOLES", 10, x, 20, y, 30, 0, 40, d / 2)
    emit(0, "ENDSEC", 0, "EOF")
    (HERE / "M08-02.dxf").write_text("\n".join(data) + "\n")


def page(title, n):
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    fig.text(0.05, 0.94, "SSDRIVE   /   M", color=RED, weight="bold", fontsize=15)
    fig.text(
        0.95,
        0.94,
        f"M08–0{n}    /    A3    /    mm    /    Rev B",
        ha="right",
        color=GRAY,
        fontsize=12,
    )
    fig.text(0.05, 0.875, title, color=INK, weight="bold", fontsize=24)
    fig.add_artist(plt.Line2D([0.05, 0.95], [0.08, 0.08], color=LINE))
    fig.text(
        0.05, 0.045, "ÖN TASARIM    /    ÜRETİM ONAYI YOK", color=RED, weight="bold", fontsize=12
    )
    fig.text(
        0.95,
        0.045,
        "Ölçüleri rakamlardan oku. Malzeme, tolerans, bağlantı ve dayanım doğrulaması açık.",
        color=GRAY,
        ha="right",
        fontsize=11,
    )
    return fig


def dimension(ax, a, b, text, xy):
    ax.annotate("", xy=b, xytext=a, arrowprops={"arrowstyle": "<->", "color": GRAY})
    ax.text(*xy, text, color=INK, ha="center", va="center", backgroundcolor="white", size=11)


def draw(pdf):
    for n in (1, 2, 3, 4):
        title = [
            "İç şasi yerleşimi",
            "Üst bağlantı plakası   /   Bridge",
            "Kaldırma ve teker hareketi",
            "Güç, sinyal ve kart yerleşimi",
        ][n - 1]
        fig = page(title, n)
        ax = fig.add_axes([0.05, 0.32, 0.9, 0.535])
        ax.set_aspect("equal")
        ax.set_xlim(-490, 490)
        ax.set_ylim((-245, 245) if n != 3 else (-55, 380))
        ax.axis("off")
        if n == 2:
            l, w, _h = PLATE
            ax.add_patch(Rectangle((-l / 2, -w / 2), l, w, fc="#edf4f7", ec=INK))
            for x, y, d in HOLES:
                ax.add_patch(Circle((x, y), d / 2, ec=INK, fc="white"))
                ax.plot(x, y, "+", color=RED, ms=4)
            ax.axhline(0, ls="-.", color=LINE, lw=0.8)
            ax.axvline(0, ls="-.", color=LINE, lw=0.8)
            dimension(ax, (-390, 190), (390, 190), "780", (0, 190))
            dimension(ax, (415, -160), (415, 160), "320", (415, 0))
            lines = [
                "Kalınlık 8 mm   •   Orijin plaka merkezi   •   +X ileri, +Y sol   •   Tüm delikler geçişli",
                "1 × Ø76 merkez     /     4 × Ø30    X ±221, Y ±110     /     8 × Ø22    X ±335 ve ±127, Y ±60",
                "8 × Ø9     X ±370 ve ±115, Y ±149          /          DXF koordinatları mm cinsindedir.",
            ]
        elif n in (1, 4):
            for name, color, (x, y, z), dims, kind in sorted(layout(0, 0), key=lambda v: v[2][2]):
                if name in ("Bridge", "Grip", "Deck", "Rod", "Ram", "Cover", "Rim") or (
                    n == 1 and name in ROUTES
                ):
                    continue
                if len(dims) == 2 and kind not in ("y", "bearing"):
                    shape = Circle((x, y), dims[0] / 2)
                else:
                    shape = Rectangle((x - dims[0] / 2, y - dims[1] / 2), *dims[:2])
                shape.set(facecolor=colours[color], edgecolor=INK, lw=0.85)
                ax.add_patch(shape)
                if name in (
                    ("Wheel", "Pad", "ScrewCase", "Scan", "LiftCtrl", "Fuse")
                    if n == 1
                    else ("IPC", "MCU", "Driver", "BMS", "DCDC", "Marker", "IO", "LiftCtrl", "Fuse")
                ):
                    ax.text(
                        x,
                        y,
                        name,
                        ha="center",
                        va="center",
                        rotation=90
                        if name in ("Driver", "IPC", "MCU", "Scan", "BMS", "DCDC", "Marker", "IO")
                        else 0,
                        color=INK if name == "ScrewCase" else "white",
                        fontsize=8,
                        bbox={"facecolor": INK, "edgecolor": "none", "pad": 1.8}
                        if n == 4
                        else None,
                    )
            dimension(ax, (-270, 232), (270, 232), "540", (0, 232))
            dimension(ax, (470, -190), (470, 190), "380", (470, 0))
            lines = [
                "Üstten görünüş   •   Üst plaka ve tabla gizli   •   Eksenler arası 540 mm   •   İz 380 mm",
                "16 hücre   •   2 hücre tablası   •   4 elastomer eleman",
                "Wheel   4 × Ø140 × 44 mm          ScrewCase   merkezde eşdeğer kaldırma mili",
            ]
            if n == 4:
                lines = [
                    "Sarı   güç hattı     /     Mavi   sinyal hattı     /     Gri   yan geçişler     /     8 düşey geçiş",
                    "Önde IPC ve MCU   •   Arkada dört sürücü   •   Uçlarda iki navigasyon sensörü",
                    "Kanal hacimleri ön yerleşim içindir. Kablo bükülme yarıçapı, fan ve servis boşlukları açık.",
                ]
        else:
            for name, color, (x, y, z), dims, kind in sorted(layout(55, 0), key=lambda v: -v[2][1]):
                if name in (
                    "Rim",
                    "Angle",
                    "SideShelf",
                    "LiftCtrl",
                    "Fuse",
                    "Cover",
                    "Support",
                    *ROUTES,
                ):
                    continue
                if kind in ("y", "bearing"):
                    shape = Circle((x, z), dims[0] / 2)
                else:
                    shape = Rectangle((x - dims[0] / 2, z - dims[-1] / 2), dims[0], dims[-1])
                shape.set(facecolor=colours[color], edgecolor=INK, lw=0.85)
                ax.add_patch(shape)
            ax.axhline(0, color=GRAY)
            ax.plot([-320, 320], [225, 225], color=RED, ls="--")
            dimension(ax, (468, 0), (468, 280), "280", (468, 140))
            dimension(ax, (345, 225), (345, 280), "55", (345, 252))
            dimension(ax, (-320, 315), (320, 315), "640", (0, 315))
            lines = [
                "Yandan görünüş   •   Tabla üstü 225–280 mm   •   Dört kılavuz   •   Toplam düşey hareket 55 mm",
                "Teker ekseni nominal 70 mm   •   Gövdeye göre ±4 mm hareket varsayımı",
                "Ø20 × 126 kılavuz mil   •   En az 60 mm burç kavraması   •   Kapak, yan raf ve tampon gizli",
            ]
        for i, line in enumerate(lines):
            fig.text(0.08, 0.249 - 0.055 * i, line, fontsize=13, color=INK)
        pdf.savefig(fig)
        fig.savefig(OUT / f"page{n}.png", dpi=72)
        plt.close(fig)


def calculations(pdf):
    r = sheet()
    fig = page("Mekanik ön hesaplar   /   500 kg brüt", 5)
    ax = fig.add_axes([0.05, 0.22, 0.90, 0.60])
    ax.axis("off")
    groups = [
        ("Boyuna profil, tek parça", "30 × 52 × 3", "rails"),
        ("Kaldırma alt kirişi", "92 × 16", "sill"),
    ]
    rows = [
        [
            name,
            section,
            f"{r[k]['span_mm']:.0f}",
            f"{r[k]['load_n']:.0f}",
            f"{r[k]['stress_mpa']:.1f}",
            f"{r[k]['deflection_mm']:.3f}",
        ]
        for name, section, k in groups
    ]
    rows.append(
        [
            "Yarım tabla, yayılı yük",
            "400 × 20",
            "320",
            rows[0][3],
            f"{r['deck']['stress_mpa']:.1f}",
            f"{r['deck']['deflection_mm']:.3f}",
        ]
    )
    table = ax.table(
        cellText=rows,
        colLabels=["Model", "Kesit mm", "Açıklık mm", "Kuvvet N", "Gerilme MPa", "Sehim mm"],
        colWidths=[0.27, 0.15, 0.14, 0.13, 0.16, 0.15],
        bbox=[0, 0.54, 1, 0.46],
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(12)
    for (i, _), c in table.get_celld().items():
        c.set_facecolor(INK if i == 0 else "#eff5f7" if i % 2 else "white")
        c.set_edgecolor("white")
        c.get_text().set_color("white" if i == 0 else INK)
    for i, line in enumerate(
        [
            "1,5 yük katsayısı   •   Profiller basit mesnetli, E = 210 GPa   •   Tabla ideal ankastre şerit, E = 70 GPa",
            "Tablanın tam genişliğe yayılan merkezi desteği idealize edildi. Noktasal yük, delik ve bağlantılar ayrıca incelenmeli.",
            f"Kaçık yüksek yük   /   108 birleşim   •   Teker başına {r['sweep']['min_n']:.0f}–{r['sweep']['max_n']:.0f} N   •   En küçük kenar payı {r['sweep']['min_margin_mm']:.1f} mm",
            f"Kaçık yük momenti {r['actuator']['offset_moment_nm']:.1f} N·m   •   60 mm kol ile eşdeğer kuvvet çifti {r['actuator']['equivalent_guide_couple_n']:.0f} N",
            f"Yaklaşık zemin payı {r['floor_sensitivity_mm']:.1f} mm   •   Strok, yay ve kiriş etkileri birlikte   •   Tolerans ve gerçek zemin hariç",
            "Tam kütle dağılımı, bağlantılar, fren ve fiziksel yük deneyi için kabul kaydı gerekli.",
        ]
    ):
        ax.text(0.005, 0.46 - i * 0.089, line, fontsize=12, color=INK)
    pdf.savefig(fig)
    fig.savefig(OUT / "page5.png", dpi=72)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    bom()
    dxf()
    with PdfPages(HERE / "SSDrive_M08.pdf") as pdf:
        draw(pdf)
        calculations(pdf)
