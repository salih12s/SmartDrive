"""Dimensioned A3 sheets. All graphics use paper coordinates in millimetres."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import spec as s
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyBboxPatch, Polygon
from study import calculate

ink = "#112e44"
teal = "#006b70"
rust = "#b44d16"
blue = "#d8e5ed"
white = "#ffffff"


def line(x, y, u, v, color=ink, style="-", width=0.7):
    ax.plot([x, u], [y, v], style, color=color, lw=width)


def txt(x, y, t, size=9, c=ink, b=False, align="left", angle=0):
    ax.text(
        x,
        y,
        t,
        fontsize=size,
        color=c,
        weight="bold" if b else "normal",
        ha=align,
        va="center",
        rotation=angle,
    )


def rect(x, y, w, h, r, fc, c=ink, style="-"):
    ax.add_patch(
        FancyBboxPatch(
            (x - w / 2, y - h / 2),
            w,
            h,
            boxstyle=f"round,pad=0,rounding_size={r}",
            facecolor=fc,
            edgecolor=c,
            linestyle=style,
            lw=1,
        )
    )


def dim(a, b, edge, d, label, vertical=False):
    def xy(i, j):
        return (j, i) if vertical else (i, j)

    for i in (a, b):
        line(*xy(i, edge), *xy(i, d + (1 if d > edge else -1) * 2), teal, width=0.4)
        line(*xy(i - 1.1, d - 1.1), *xy(i + 1.1, d + 1.1), teal, width=1)
    line(*xy(a, d), *xy(b, d), teal)
    txt(
        *xy((a + b) / 2, d + (-3 if vertical else 3)),
        label,
        9,
        teal,
        True,
        "center",
        90 if vertical else 0,
    )


def page(i, title):
    global fig, ax
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 420), ylim=(0, 297))
    ax.axis("off")
    rect(210, 148.5, 404, 281, 0, "none")
    txt(16, 279, "SSDrive  /  S–02", 16, teal, True)
    txt(99, 279, title, 15, ink, True)
    txt(404, 279, "ÖN TASARIM    /    İMALATA KAPALI", 10, rust, True, "right")
    line(8, 269, 412, 269)
    line(8, 23, 412, 23)
    txt(
        16,
        15,
        "SS–S02    /    REV C      •      A3   /   mm      •      %100 baskı      •      Ölçüleri çizimden çıkarmayın.",
        9,
    )
    txt(404, 15, f"MEKANİK     /     0{i}     /     03", 10, teal, True, "right")


def layout(pdf):
    page(1, "RevF2  /  sabit kasa yerleşimi")
    x, y = 148, 145
    u = x + s.X / 4
    rect(x, y, 966 / 4, 795 / 4, 149 / 4, "#edf3f5")
    rect(x, y, 864 / 4, 690 / 4, 99 / 4, white)
    rect(x - 75 / 4, y, 650 / 4, 654 / 4, 68 / 4, blue)
    for j in range(-7, 8):
        line(x + 224 / 4 + s.X / 4, y + j * 10, x + 193 / 4, y + j * 10, "#90b2bd", width=2)
    for i in (-1, 1):
        for j in (-1, 1):
            rect(x + i * 67.5, y + j * 83.75, 40, 8.75, 0, "none", ink, "--")
    rect(u, y, 112, 162, 7, "#f2c59f", rust)
    rect(u, y, 102, 152, 1.5, white)
    rect(u, y, 100, 150, 0, "#dcf1ea", teal)
    p = x + 365 / 4
    for j in (-1, 1):
        line(p, y, p - 104, y + 104 * j, rust, "--", 1)
    ax.add_patch(Circle((p, y), 4, color=rust))
    txt(p + 6, y, "L", 10, rust, True)
    line(18, y, 276, y, ink, "-.", 0.45)
    line(x, 48, x, 239, ink, "-.", 0.45)
    line(u, 64, u, 226, teal, "-.", 0.4)
    txt(u, 189, "CL6422/5110", 12, teal, True, "center")
    txt(u, 180, "400 × 600   /   +X yönünde 400", 9, teal, False, "center")
    txt(233, 154, "+X", 10, ink, True)
    txt(150, 218, "+Y", 10, ink, True)
    dim(u, x, 145, 123, "165")
    dim(x - 108, x + 108, 231.25, 256, "864")
    dim(x - 67.5, x + 67.5, 61.25, 34, "540")
    dim(y - 83.75, y + 83.75, x + 67.5, 278, "670", True)
    dim(y - 86.25, y + 86.25, x - 108, 17, "690", True)
    line(287, 23, 287, 269)
    txt(294, 256, "01     Üst görünüş    /    1:4", 12, teal, True)
    txt(294, 245, "Zemin izdüşümü O = akslar ve iz açıklığı merkezi.")
    txt(294, 237, "Kesikli dikdörtgenler tekerleri gösterir.")
    txt(294, 229, "L = (365, 0, 385)    •    kesikli ışınlar ±135°", 9, rust, True)
    txt(294, 221, "Kasa nominal açısal payı 2,73°    •    Z payı 14,8")
    txt(294, 204, "02     Yan görünüş    /    1:10", 12, teal, True)
    ox, oy = 347, 122
    line(293, oy, 401, oy)
    rect(ox, oy + 27.6, 93.6, 13.2, 2, blue)
    rect(ox, oy + 19.3, 96.6, 2.2, 1, ink)
    rect(ox, oy + 11, 91.8, 14, 1, "#eff2f5")
    for j in (-1, 1):
        ax.add_patch(Circle((ox + j * 27, oy + 8), 8, fc=white, ec=ink))
    rect(ox, oy + 34.5, 86.4, 0.5, 0, ink)
    rect(ox - 16.5, oy + 36.02, 44.8, 2, 0, "#f2c59f", rust)
    rect(ox - 16.5, oy + 46.62, 40, 22, 0, "#dcf1ea", teal)
    rect(ox + 36.5, oy + 35.2, 10.2, 1, 0, ink)
    rect(ox + 36.5, oy + 38.8, 8.4, 6.2, 0, blue)
    rect(ox + 36.5, oy + 39.1, 7.8, 3.2, 0, ink)
    line(ox + 36.5, oy + 38.5, 399, oy + 38.5, rust)
    dim(oy, oy + 57.62, ox - 36.5, 297, "576,2", True)
    txt(294, 109, "Z kotları    /    yerden", 11, teal, True)
    for k, (z, t) in enumerate(
        [
            ("347,0", "Metal tabla üstü"),
            ("350,2", "15 şerit ve adaptör altı"),
            ("356,2", "Kasa tabanı"),
            ("370,2", "Adaptör üst kenarı"),
            ("385,0", "Yatay tarama düzlemi"),
            ("576,2", "Kasa üst sınırı"),
        ]
    ):
        txt(294, 99 - 9 * k, z, 10, ink, True)
        txt(318, 99 - 9 * k, t, 10)
    txt(294, 37, "Kasa dış zarfı gösterilmiştir. Kapak ve taşan yük yok.", 9, rust, True)
    pdf.savefig(fig)
    plt.close(fig)


def detail(pdf):
    page(2, "S02_Adapter   /   cep ve bağlantı geometrisi")
    x, y = 126, 145
    rect(x, y, 448 / 3, 216, 28 / 3, blue)
    rect(x, y, 136, 608 / 3, 4 / 3, white)
    line(43, y, 206, y, teal, "-.")
    line(x, 32, x, 258, teal, "-.")
    for u, v in s.BOLTS:
        for d in (13, 6.6):
            ax.add_patch(Circle((x + u / 3, y + v / 3), d / 6, ec=ink, fc=white, lw=0.7))
    for u, v in s.RELIEFS:
        ax.add_patch(Circle((x + u / 3, y + v / 3), 3, ec=rust, fc="none", ls="--"))
    dim(y - 108, y + 108, x - 224 / 3, 21, "648", True)
    dim(y - 304 / 3, y + 304 / 3, x - 68, 36, "608", True)
    dim(y - 140 / 3, y + 140 / 3, x + 214 / 3, 213, "280", True)
    dim(x - 224 / 3, x + 224 / 3, 253, 261, "448")
    dim(x - 68, x + 68, 145, 218, "408")
    dim(x - 214 / 3, x + 214 / 3, 98, 29, "428")
    txt(91, 174, "A     /     CEP 14 DERİN", 10, teal, True)
    txt(91, 165, "Merkez (0, 0)    •    R4 iç    •    R28 dış")
    txt(91, 123, "B     /     4× KADEMELİ DELİK", 10, ink, True)
    line(192, 191.67, 203, 191.67, rust, "-.")
    txt(84, 63, "C     /     2× ALTTAN Ø18 × 2,5", 10, rust, True)
    line(83, 62, 69, 45, rust)
    line(222, 23, 222, 269)
    txt(230, 256, "Üst görünüş    /    1:3", 12, teal, True)
    txt(
        230,
        246,
        "Yerel merkez O′ = (−165, 0, 350,2)    •    +X sağa    •    +Y yukarı    •    +Z dışarı",
        10,
    )
    txt(
        230,
        228,
        "B     /     +X kenar kesiti    •    Y = +140    /    3:1     (dış yüz solda)",
        12,
        teal,
        True,
    )
    for points in [
        [(0, 0), (0, 20), (3.5, 20), (3.5, 12.5), (6.7, 12.5), (6.7, 0)],
        [(13.3, 0), (13.3, 12.5), (16.5, 12.5), (16.5, 20), (20, 20), (20, 6), (34, 6), (34, 0)],
    ]:
        ax.add_patch(
            Polygon([(265 + 3 * u, 147 + 3 * v) for u, v in points], fc=blue, ec=ink, hatch="//")
        )
    line(295, 142, 295, 215, teal, "-.")
    dim(275.5, 314.5, 207, 217, "Ø13")
    dim(285.1, 304.9, 147, 139, "Ø6,6")
    dim(147, 207, 265, 239, "20", True)
    dim(184.5, 207, 275.5, 253, "7,5", True)
    dim(147, 165, 367, 379, "6", True)
    dim(165, 207, 325, 393, "14", True)
    txt(230, 120, "İşlem", 10, teal, True)
    txt(290, 120, "Merkez (X, Y)", 10, teal, True)
    txt(345, 120, "Tanım", 10, teal, True)
    for i, (a, b, c) in enumerate(
        [
            ("A    Üst cep", "0, 0", "408 × 608 × 14"),
            ("B    Üstten 4 delik", "±214, ±140", "Ø6,6 geçiş · Ø13 × 7,5"),
            ("C    Alt boşaltma", "−171, ±300", "Ø18 × 2,5"),
        ]
    ):
        v = 108 - i * 12
        line(230, v + 6, 404, v + 6, teal, width=0.5)
        for u, t in zip((230, 290, 345), (a, b, c)):
            txt(u, v, t, 10)
    line(230, 78, 404, 78, teal, width=0.5)
    txt(
        230,
        67,
        f"Alüminyum varsayımı    /    2700 kg/m³    •    Net kütle {calculate()['adapter_kg']:.3f} kg",
        10,
        ink,
        True,
    )
    txt(
        230,
        53,
        "B deliklerinde araç tarafı, ara burç ve karşı plaka henüz tanımsız.",
        10,
        rust,
        True,
    )
    txt(
        230,
        43,
        "C boşaltmaları arka iki baş içindir. Cep tabanının yerel kalınlığı 3,5 mm’ye iner.",
    )
    txt(230, 34, "Bağlantı, malzeme sınıfı, toleranslar ve yük emniyeti kapanmadan işlem yapmayın.")
    pdf.savefig(fig)
    plt.close(fig)


def alternative(pdf):
    page(3, "BITO XL64221D   /   örnek ürün yerleşimi")
    data = calculate()["BITO_43_19031"]
    x, y = 117, 143
    rect(x, y, 400 / 3, 600 / 3, 0, blue)
    rect(x, y, s.INNER[0] / 3, s.INNER[1] / 3, 0, white)
    for i, (u, v) in enumerate(s.SLOTS, 1):
        rect(x + u / 3, y + v / 3, s.PACK[0] / 3, s.PACK[1] / 3, 0, "#dcf1ea", teal)
        txt(x + u / 3, y + v / 3 + 3, f"P{i}   /   15 kg", 10, ink, True, "center")
        txt(x + u / 3, y + v / 3 - 5, "160 × 165", 9, teal, False, "center")
    dim(x - 200 / 3, x + 200 / 3, 243, 257, "400")
    dim(y - 100, y + 100, x - 200 / 3, 30, "600", True)
    dim(x - s.INNER[0] / 6, x + s.INNER[0] / 6, y - s.INNER[1] / 6, 31, "359")
    dim(y - s.INNER[1] / 6, y + s.INNER[1] / 6, x + s.INNER[0] / 6, 197, "559", True)
    for top, title, rows in [
        (
            248,
            "01    /    ÜST GÖRÜNÜŞ    •    1:3",
            [
                "+X sağa, +Y yukarı. Orijin kasa merkezinde.",
                "Dış ölçü 400 × 600 × 220. Taban içi 359 × 559.",
                "İç yükseklik 202, kullanılabilir yükseklik 186.",
            ],
        ),
        (
            196,
            "02    /    ALTI AMBALAJ    •    VARSAYIM",
            [
                "160 × 165 × 160 mm, her biri 15 kg.",
                "X = ±86. Y = −180, 0, +180. Aralar 12 ve 15 mm.",
                "Kenar payı X 13,5 / Y 17 mm. Üst pay 26 mm.",
                "Bölücü, iç radyüs, koniklik ve sabitleme açık.",
            ],
        ),
        (
            139,
            "03    /    KÜTLE BÜTÇESİ",
            [
                f"Ürün {data['sample_kg']} kg. Kasa, bölücü ve kilide en çok 10 kg.",
                "Üretici satırı 100 kg, AKL koşulu 50 kg.",
                "90 kg için yerel taban yükü ve taşıma onayı gerekli.",
                "Kasa darası ölçülmeden brüt değer kapanmaz.",
            ],
        ),
        (
            82,
            "04    /    KAPSAM",
            [
                "43-19031 için dış zarf ve dar iç kesit kullanıldı.",
                "35 kg örneği birinci paftadaki farklı kasaya aittir.",
                "Üretici kaynağı ve yük koşulları S02 raporunda.",
            ],
        ),
    ]:
        txt(220, top, title, 12, teal, True)
        for i, row in enumerate(rows, 1):
            txt(220, top - 8 * i, row, 10)
    pdf.savefig(fig)
    plt.close(fig)


if __name__ == "__main__":
    # Datum callouts and the enlarged machined section are specific to revision A.
    if (
        s.OUTER,
        s.WELL,
        s.BASE,
        s.POCKET_RADIUS,
        s.RIM_RADIUS,
        s.CARRIER,
        s.X,
        s.BORE,
        s.THROUGH,
        s.DEPTH,
        s.RELIEF_D,
        s.RELIEF_Z,
    ) != ((448, 648, 20), (408, 608), 6, 4, 28, (400, 600, 220), -165, 13, 6.6, 7.5, 18, 2.5):
        raise ValueError("Update section and dimensions before publishing a changed revision")
    with PdfPages(s.HERE / "SSDrive_S02.pdf") as pdf:
        layout(pdf)
        detail(pdf)
        alternative(pdf)
