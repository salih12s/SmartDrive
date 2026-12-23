"""Generate dimensioned A3 sheets. Drawing coordinates are physical mm on the page."""

import matplotlib

matplotlib.use("Agg")
from drive import HERE, HOLES, LENGTH, WHEELS, WIDTH, calculate
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, Rectangle

matplotlib.rcParams["pdf.fonttype"] = 42
navy = "#152d40"
blue = "#127582"
red = "#ad3927"
pale = "#e8f2f3"
gold = "#f6cf80"
grey = "#b9c9d2"
r = calculate()


def line(x, y, u, v, col=navy, lw=0.7, ls="-"):
    ax.plot([x, u], [y, v], color=col, lw=lw, ls=ls)


def label(x, y, t, size=9, col=navy, align="center", bold=False, rot=0):
    ax.text(
        x,
        y,
        t,
        fontsize=size,
        ha=align,
        va="center",
        rotation=rot,
        color=col,
        fontweight="bold" if bold else "normal",
    )


def rect(x, y, w, h, fill="none", col=navy, lw=0.9):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fill, edgecolor=col, lw=lw))


def circle(x, y, radius, fill="none", col=navy, ls="-"):
    ax.add_patch(Circle((x, y), radius, facecolor=fill, edgecolor=col, lw=0.9, ls=ls))


def dim(a, b, base, at, t, vertical=False):
    def p(x, y):
        return (y, x) if vertical else (x, y)

    sign = 1 if at > base else -1
    for v in (a, b):
        line(*p(v, base), *p(v, at + sign * 2), blue, 0.45)
    ax.annotate(
        "",
        xy=p(b, at),
        xytext=p(a, at),
        arrowprops={"arrowstyle": "<->", "color": blue, "lw": 0.75, "shrinkA": 0, "shrinkB": 0},
    )
    label(*p((a + b) / 2, at + sign * 3.2), t, 9, blue, rot=90 if vertical else 0)


def note(x, y, title, lines):
    label(x, y, title, 11, blue, "left", True)
    for i, t in enumerate(lines, 1):
        label(x, y - i * 6.2, t, 9, navy, "left")


def page(num, title, scale):
    global ax
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 420), ylim=(0, 297))
    ax.axis("off")
    rect(8, 8, 404, 281)
    rect(8, 268, 404, 21, navy)
    label(16, 278, "SSDrive   /   M–09", 17, "white", "left", True)
    label(403, 278, title, 16, "white", "right", True)
    line(8, 25, 412, 25)
    label(15, 16, "ÖN TASARIM    •    İMALAT ONAYI AÇIK", 10, red, "left", True)
    label(210, 16, f"A3    /    mm    /    {scale}    /    %100 baskı    /    22.12.2026", 9)
    label(403, 16, f"M09–0{num}    •    REV C", 11, navy, "right", True)
    return fig


def plan(pdf):
    fig = page(1, "Alt şasi   /   Üstten görünüş", "1:3")
    X = lambda x: 210 + x / 3
    Y = lambda y: 154 + y / 3

    def block(x, y, w, h, col):
        rect(X(x - w / 2), Y(y - h / 2), w / 3, h / 3, col)

    for s in (-1, 1):
        block(s * 500, 0, 20, WIDTH, grey)
        block(0, 224 * s, 980, 2, red)
        block(0, 181 * s, 300, 68, "#ffdfd6")
        label(X(0), Y(181 * s), "SÜRÜCÜ / GÜÇ HACMİ", 9, red)
        block(90 * s, 0, 160, 268, grey)
        for i in range(8):
            block(90 * s, 29 * (i - 3.5), 149.1, 27.1, gold)
        block(0, s * 128, 980, 40, "none")
        block(s * 180, 0, 40, 216, "none")
    for x, y in WHEELS:
        s = 1 if y > 0 else -1
        block(x, y, 200, 60, navy)
        label(X(x), Y(y), f"X {x:+d}    Y {y:+d}", 9, "white", bold=True)
        block(x, s * 152, 140, 8, gold)
        block(x, s * 100.75, 94, 94.5, grey)
        block(x, -s * 29.5, 65, 166, pale)
        line(X(x), Y(-s * 116), X(x), Y(s * 160), blue, 0.5, "-.")
        label(X(x), Y(-s * 32), "BMD 65", 9, blue, rot=90)
    line(X(-510), 154, X(510), 154, blue, 0.6, "-.")
    line(210, Y(-225), 210, Y(225), blue, 0.6, "-.")
    dim(X(-510), X(510), Y(225), 254, str(LENGTH))
    dim(X(-390), X(280), Y(220), 240, "670")
    dim(Y(-225), Y(225), 380, 399, str(WIDTH), True)
    dim(Y(-190), Y(190), 40, 22, "380", True)
    dim(X(280), X(390), Y(-150), 65, "110")
    note(
        22,
        58,
        "01    /    YERLEŞİM",
        [
            "X ileri, Y sol. Orijin şasi merkezi.",
            "Ön ve arka motorlar 110 mm şaşırtıldı.",
            "Motor uzunluğu 166 mm varsayıldı.",
        ],
    )
    note(
        151,
        58,
        "02    /    ŞASİ",
        [
            "2 × 980 boyuna, 2 × 216 enine profil.",
            "40 × 40 × 3 profil üst düzlemi Z = 220.",
            "Araç eni yan korumaları içerir.",
        ],
    )
    note(
        280,
        58,
        "03    /    ERİŞİM",
        [
            "16 hücre, iki çekmece. Üst modül gizli.",
            "Kablo ve servis yolları henüz açık.",
            "Uç tamponları sensör içermez.",
        ],
    )
    pdf.savefig(fig)
    plt.close(fig)


def adapter(pdf):
    fig = page(2, "Tahrik bağlantı plakası   /   Dört adet", "1:1")
    x, z = 116, 125
    rect(x - 70, z - 70, 140, 190, pale)
    circle(x, z, 54, "none", blue, "--")
    for u, v, d, _ in HOLES:
        circle(x + u, z + v, d / 2, "white")
        if d < 20:
            for i, j in [(0, 1), (1, 0)]:
                line(x + u - i * 6, z + v - j * 6, x + u + i * 6, z + v + j * 6, blue, 0.45)
    line(x, 48, x, 250, blue, 0.6, "-.")
    line(41, z, 191, z, blue, 0.6, "-.")
    label(x, z + 6, "Ø94 H7  *", 11, bold=True)
    label(x, z - 7, "O  (0, 0)", 9)
    dim(46, 186, 55, 39, "140")
    dim(55, 245, 46, 23, "190", True)
    dim(55, z, 46, 35, "70", True)
    dim(70, 162, 225, 255, "92")
    dim(z, 225, 186, 196, "100", True)
    rect(215, 55, 8, 190, pale)
    for height, d in ((0, 94), (100, 9)):
        for side in (-1, 1):
            line(215, z + height + d * side / 2, 223, z + height + d * side / 2, blue, 0.7, "--")
    label(219, 46, "t = 8", 10, blue)
    line(x + 49.89, z + 20.66, 201, 182, blue)
    label(190, 187, "M6", 9, blue)
    note(
        241,
        246,
        "A    /    ŞASİ TARAFI",
        [
            "2 × Ø9 geçiş. Merkezler (±46, +100).",
            "Profil karşı yüzünde de eş delik var. Ezilme burcu,",
            "cıvata boyu ve baş erişimi doğrulanacak.",
            "Plaka 140 × 190 × 8. Kütle ≈ 1,217 kg (çelik varsayımı).",
        ],
    )
    note(
        241,
        201,
        "B    /    TQW 070 GÖVDE FLANŞI",
        [
            "Ø108 bölüm dairesi, 8 × M6 geçişli diş.",
            "İlk açı +X’ten 22,5°, adım 45°. DXF çekirdeği Ø5.",
            "Karşı parça 8 × Ø6,6. Cıvata motor yönünden girer.",
            "Dişli gövde delik dizisi kullanılmıyor.",
            "Çıkıştaki Ø50 daire teker bağlantısına aittir.",
        ],
    )
    note(
        241,
        149,
        "C    /    KESİT BOYUNCA KOTLAR",
        [
            "Teker merkezi Z = 100. Sol tarafta dışa doğru +Y.",
            "Flanş Y = 140…148, plaka 148…156, teker 160…220.",
            "Dönen parçaya nominal pay 4. Yan kapakta 3.",
            "Sağ taraf Y = 0 düzlemine göre aynalanır.",
        ],
    )
    note(
        241,
        104,
        "*    /    ÜRETİCİ TEYİDİ",
        [
            "Ø94 h9 gövdeye H7 karşı delik çalışma önerisi.",
            "Gövde dönüş sınırı, pah, radyüs ve yüz toleransı açık.",
            "Montajdan önce anahtar, diş kavraması, ön yük,",
            "yorulma ve yanal kuvvet kontrolü gerekli.",
        ],
    )
    label(241, 41, "Kaynak    Bonfiglioli BlueRoll, TQW 070, s. 15", 9, blue, "left")
    pdf.savefig(fig)
    plt.close(fig)


def section(pdf):
    fig = page(3, "İstasyon   /   Enine izdüşüm ve yük sınırları", "1:4")
    X = lambda y: 141 + y / 4
    Z = lambda z: 66 + z / 4

    def block(y, z, w, h, col):
        rect(X(y - w / 2), Z(z), w / 4, h / 4, col)

    line(42, 66, 238, 66)
    for s in (-1, 1):
        block(280 * s, 0, 40, 559, grey)
        block(190 * s, 0, 60, 200, navy)
        block(128 * s, 180, 40, 40, grey)
        block(141 * s, 228, 22, 270, blue)
        block(92 * s, 240, 16, 270, grey)
    block(0, 559, 600, 30, grey)
    block(0, 220, 400, 8, navy)
    block(0, 510, 400, 24, gold)
    block(0, 358, 190, 12, grey)
    block(10, 370, 128, 74, "#f3a083")
    block(0, 444, 20, 66, navy)
    block(0, 231, 50, 127, pale)
    for s in (-1, 1):
        block(85 * s, 228, 12, 130, grey)
    dim(X(-300), X(300), Z(589), 251, "600")
    dim(X(-260), X(260), Z(0), 51, "520")
    dim(66, Z(559), 66, 30, "559", True)
    dim(66, Z(534), 191, 232, "534", True)
    dim(66, Z(220), 191, 211, "220", True)
    line(45, Z(589), 238, Z(589), red, 0.7, "--")
    label(142, 228, "Üst konumda tabla Z = 589", 10, red)
    label(141, 36, "Alçak konum   /   25 giriş payı   /   55 strok   /   30 ayak kalkışı", 10, blue)
    note(
        256,
        246,
        "01    /    GİRİŞ",
        [
            "800 × 600 taşıyıcı, 40 × 40 ayak.",
            "15 mm eksen hatası ve 2° sapmada yalnız",
            "2,34 mm yanal pay kalır. 1° için 11,13 mm.",
            "Eski istasyonun 250 mm alt kotu yetersiz.",
        ],
    )
    note(
        256,
        201,
        "02    /    YÜK MODELİ",
        [
            "500 kg brüt + 220 kg araç varsayımı.",
            "Ürün merkezi ±80 / ±40 mm, ürün boyu Z 900.",
            "5° eğim ve 0,35 / 0,10 m/s² ivme taraması.",
            f"108 durumda teker başına {r['min_n']:.0f}…{r['max_n']:.0f} N.",
        ],
    )
    note(
        256,
        156,
        "03    /    RADYAL YÜK",
        [
            "Katalog 4.100 N, 100 dev/dk, 20.000 saat.",
            f"1,5 katsayılı senaryo {r['radial_1p5_n']:.0f} N ile sınırı aşıyor.",
            "±40 / ±20 mm yük merkezlemesi varsayılırsa",
            f"aynı taramada 1,5 × tepe = {1.5 * r['reduced_offset_max_n']:.0f} N.",
        ],
    )
    note(
        256,
        111,
        "04    /    TAHRİK",
        [
            "5° kalkışta teker başına 38,95 N·m öngörüldü.",
            "0,50 m/s hızda 1.910 dev/dk motor girişi.",
            "Dönüş, fren, yanal yük ve kablo yolu açık.",
        ],
    )
    note(
        256,
        71,
        "05    /    ÇİZİM KAPSAMI",
        [
            "Farklı X kesitleri birlikte gösterildi.",
            "Kılavuzlar ve kriko için K01 paftasına bakın.",
            "Gövde ve destekler yerleşim zarfıdır.",
        ],
    )
    pdf.savefig(fig)
    plt.close(fig)


if __name__ == "__main__":
    with PdfPages(HERE / "SSDrive_M09.pdf") as pdf:
        plan(pdf)
        adapter(pdf)
        section(pdf)
