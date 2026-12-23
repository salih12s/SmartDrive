# SSDrive L02 • Palet, yürüyüş ve kaldırma arayüzleri

[Dört A3 pafta](L02.pdf) · [Açık konum STEP](SSDrive_L02.step) · [Hesap sonuçları](results.json) · [Katı kontrolü](geometry.json) · [L01](../variants.py)

**L02, yeni bir istasyon gerektiren ön tasarım.** 1.200 kg hedefe palet ve ambalaj dahil. [EPAL 1](https://www.epal-pallets.org/eu-en/load-carriers/epal-euro-pallet) yaklaşık 25 kg olduğunda ürün ve ambalaja 1.175 kg kalıyor. Zeminden alma ve istifleme kapsam dışı. Üretim, satın alma ve yük altında kullanım onayı yok.

## 01 · Palet altındaki gerçek yük yolu

[EPAL teknik resmi, Ek 1](https://www.epal-pallets.org/fileadmin/user_upload/ntg_package/Presse/EN/Supporting_material/PPWR-Conformity-declaration_EPAL-1_EN.pdf#page=6) ile L01'in temsili paletini karşılaştırdık. X uzunlamasına, Y enine, Z zeminden yukarı. Ölçüler mm.

| Arayüz | L01 | L02 |
|---|---|---|
| Alt tahtalar | 3 × 120, kalınlık 20 | 100 / 145 / 100, kalınlık 22 |
| Paletin diğer katmanları | 100 takoz, 7 tahta | 9 takoz × 78 yükseklik, 3 enine ve 5 üst tahta × 22 |
| Tabla ve kaplama | 1060 × 660 ve 1040 × 650 | 1060 × 700 ve 1040 × 690 |
| EPAL dış tahtasında nominal bindirme | 25 | 45 |
| 740 ray açıklığında tek yan tabla boşluğu | 40 | 20 |
| Kapalı / ilk temas / açık kotları | 300 / 335 / 370 | 420 / 455 / 490 |

Palet 1200 ±3 × 800 ±3 × 144 (+7/0). Dış alt tahta 100 ±3, orta tahta 145 (+5/−3). Dış tahtalar kenara sıfır, orta tahta merkezde kabul edilirse iki aralık ayrı ayrı nominal 227,5 ve en dar 220,5. Kaplama bunları köprüler. Orta tahta ve iki dış şeride yük aktarılır. İstasyonda yalnız dış tahtalar 30'ar mm oturur. Palet altına yayılı basınç varsaymak hatalı olur.

L01'de 15 mm yanal ve 2° açısal hata örneğinde dış tahta bir uçta 8,35 mm açıkta kalabilir. L02 için her arayüzde **ayrı ayrı** ±5 mm ve ±0,5° bağıl hata, sıfır boyuna kaçıklık denedik. Tahta boyut toleransları dahil kaplama bindirmesi 30,95, ray bindirmesi 18,24 ve tabla ile ray arasında 10,39 mm kalır. Kaplamanın boyuna uç payı 75,51 mm. Örneğin kaplama için en dar izdüşüm 345 cos θ − 520 sin θ − 5 − (401,5 − 97). Araç ve palet bağımsız sapıyorsa bağıl hata yeniden hesaplanmalı. Pahlar, çivi, aşınma, tahta konumu, sehim ve ray montaj sapmaları dahil değil. Gerçek temas, hasarlı palet reddi ve istasyon taşıma kapasitesi ölçülmeli.

## 02 · Teker, yatak ve tahrik

Altı temas noktasında aynı düşey rijitlik, düz yüzey, 500 kg merkezli araç ve 1.200 kg yük varsaydık. Yük merkezi X +100, Y +60 mm. Birleşik merkez yüksekliği 800 mm. 3° boyuna eğim, 0,25 m/s² boyuna ve 0,1 m/s² yanal ivmenin yük transferini aynı köşede artırdığı örnek kullanıldı. 1,5 çarpanı bu çalışmanın varsayımı.

- Normal kuvvet N ve etkin merkez (ex, ey) ile her tekerde R = N [1/6 + x ex/(4 × 435²) + y ey/(6 × 277²)]. Kuvvet ve iki moment dengesi kodda sınanır. 997–4554 N bulunuyor. Çarpanlı tepe 696,4 kg eşdeğeri. Rijit altı teker zemindeki bir basamakta bu dağılımı korumayabilir. Dengeleme mekanizması ve ayrı teker tartımı gerekiyor.
- [Blickle GTHN 200/30H7](https://www.blickle.com/product/gthn-200-30h7-459859) Ø200 × 50, göbek boyu 60, Ø30 H7 ve 8 JS9 kamalı. 4 km/sa için 900 kg katalog değeri var. L01'in Ø44 kısa aksı uymuyor. Yeni merkezler Y ±277, göbek ile profil arası 12, dış sınıra 13 mm. Göbek dış çapı temsili. Mil omzu, kama, tutucu, geçme ve montaj sırası açık.
- Teker kuvveti dış yataktan 52 mm ötede. 50 mm yatak aralığında dış reaksiyon 2,04 katına çıkıyor. Çarpanla 13,94 kN, içte ters yönde 7,10 kN. [SKF 6206](https://www.skf.com/productcatalogue?designation=6206&language=EN&location=) için C₀ 11,2 kN yetersiz kaldı. Modele [SKF 6306](https://www.skf.com/group/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-6306) 30 × 72 × 19, C₀ 16 kN yerleştirildi. Statik oran yalnız 1,15. Milde nominal eğilme 134 MPa. Kama çentiği, yanal kuvvet, darbe ve ömür doğrulanmadan seçim kapanamaz.
- Düz sürüşte yuvarlanma katsayısı 0,02 ile toplam 1631 N, eşit dağıtılırsa çarpanlı 40,77 Nm/teker gerekiyor. [StepperOnline F55B120-48GU-30S/5GU50KB](https://www.omc-stepperonline.com/48v-120w-60rpm-geared-brushless-dc-motor-12-61nm-1785-73oz-in-50-1-spur-gearbox-f55b120-48gu-30s-5gu50kb) 48 V, 12,61 Nm, 60 d/dk, 90 × 90 × 137 gövde, Ø15 × 38 kamalı çıkış. Doğrudan bağlanamaz. Altı motor ve ilave 4:1 aktarım, %90 verimle 45,4 Nm ve 0,157 m/s verir. Karşılıklı iki motor 350 mm ister, profillerin arasında 330 mm var. Bu nedenle karşılıklı gövdeler farklı kotlara alındı. Dönüş sürtünmesi ve düşük yüklü tekerde patinaj ayrıca incelenmeli.

### Altı tahrikin yerleşimi ve kayış kuvvetleri

![L02 tahriki ve açık krikolar, tabla ve istasyon gizli](../L02.jpg)

[StepperOnline boyut tablosu](https://www.stepperonline.co.uk/48v-120w-60rpm-geared-brushless-dc-motor-12-61nm-1785-73oz-in-50-1-spur-gearbox-f55b120-48gu-30s-5gu50kb.html) gövde ve çıkış boylarını veriyor. CAD'de çıkış ekseni gövde merkezinde varsayıldı. Gerçek eksen kaçıklığı, çevre flanşı, kama, konnektör ve montaj delikleri üreticinin ölçülü resmiyle kontrol edilmeli.

Ön sol ve arka sağ motor Z203,97, diğerleri Z100. Uçlarda karşılıklı motor gövdeleri arasında 13,97 mm düşey pay var. Orta çiftin X koordinatları ±114,32. Kayış düzlemi |Y| = 143. [Geometri hesabı](transmission.py) dış teğet uzunluklarından iki merkez uzaklığını çözüyor. 5 mm adım, 18 ve 72 diş, 15 mm kayış eni, 3 mm dış pay ve 20 mm kasnak genişliği çalışma varsayımları. STEP'te dişler yerine bölüm çemberleri ve kayışın kaplayacağı hacim var.

| Yerleşim | Adet | Bölüm boyu | Merkez arası | Küçük kasnak sarımı |
|---|---:|---:|---:|---:|
| Alçak | 4 | 470 mm | 114,32 mm | 135,84° |
| Yüksek | 2 | 540 mm | 151,36 mm | 147,01° |

12,61 Nm girişte iki kolun çekiş farkı 880 N. Gerçek ön gerilme bilinmediği için gevşek kolu 100, 300 ve 600 N kabul ettik. İki teğetteki kuvvetler vektörel toplandı. Kasnak merkezinin iç yataktan mesafesi 32 mm, dış yataktan teker merkezine mesafe 52 mm. Tekerden gelen kuvvet vektörü G, kayış kuvveti B için dış reaksiyon (32 B − 102 G) / 50. İç reaksiyon toplam kuvveti dengeler. Her tekerde en büyük katsayılı düşey yük, 408 N boyuna kuvvet, iki çekiş yönü ve iki kayış yönü birlikte tarandı. Yönlerin bağımsız değişmesi muhafazakâr bir zarf oluşturur.

| Yerleşim | En büyük kayış bileşkesi | Dış yatak tepe | İç yatak tepe |
|---|---:|---:|---:|
| Alçak | 1,96 kN | 14,30 kN | 8,45 kN |
| Yüksek | 2,01 kN | 13,67 kN | 6,53 kN |

6306 için C₀ / en büyük dış reaksiyon **1,12**. Bu oran ömür veya emniyet onayı sağlamaz. Motor çıkışının yaklaşık 2 kN kayış yükünü taşıyabildiği belgelenmedi. İzinli konsol yükü düşükse bağımsız yataklı ara mil gerekir. Motor ayağı, gergi, kayış kapasitesi, fren ve muhafaza açık. Sayılar kayış gerginliği ayarı olarak kullanılmamalı.

## 03 · Kriko ve ağır şasi

[ZIMM ZE-10-SN teknik resmi ve çevrim eğrisi](https://zimm.com/wp-content/uploads/2024/12/S-Trapezoidal-screw-ZE-series-10kn.pdf#page=1) üzerinden dört kriko X ±305, Y ±105 yerleştirildi. Tr20×4, 4:1, girişte 1 mm/tur, Ø14 k6, kama 5 h9. Uç M14 × 20. 70 mm strok için 70 giriş turu gerekir. Alt bağlantıda 4 × Ø8,5, eksenden X ±35 ve içe +66 / dışa −46. Koruma borusu geçişi 60 kare.

Flanş Z255 + gövde 74 + bilezik 16 + omuz 22 + taslak yuva 29 + çelik tabla 20 + kaplama 4 = Z420. Dönme emniyeti ve ESSET ile boru ve kapak 121 + 70 + 5 = 196 mm, zemine 59 kalır. L01 kotuna indirmek boruyu zemine 61 mm sokar. Yeni istasyon rayı Z455. Yük yalnız son 35 mm yükselir.

Çelik tabla 116,5 kg (7850 kg/m³). Hareketli toplam 140 kg araç bütçesine dahil. Yatay ve durgun kaldırmada eşit rijitlik kabulüyle her krikoda R = g/4 × [1340 + 1200 (100/x + 60/y)]. 0,64–5,93 kN, çarpanlı en yüksek 8,90 kN. 10 kN katalog sınırı tek başına yeterli değil. Ortak tahrik, kılavuzlar, senkron kaybı, mekanik yük tutma, üst bağlantı ve çevrim sıcaklığı çözülmeli.

70 × 90 × 6 içi boş boyuna profilin 435 mm basit açıklık ortasına tek 8,90 kN yük uygulanırsa M = PL/4 ve δ = PL³/(48EI) ile 22,2 MPa ve 0,037 mm bulunur (E = 210 GPa). Bu yerel kıyas köprü deliklerini, tabla konsolunu, kaynakları, burulmayı ve diğer yükleri içermez. Gerçek mesnetlerle yapı analizi ve kontrollü doğrulama gerekli.

## Yeniden üretim

Bu dizinde Python 3 ve Matplotlib ile ilk komutu, WSL ve Windows FreeCAD 1.1 ile ikinci komutu çalıştır.

```bash
python3 study.py
bash build_cad.sh
```

[Hesap betiği](loads.py) aile hedefini okur. [Çizim betiği](study.py) sonuçları ve paftaları üretir. [CAD betiği](cad_l02.py) 0, 35 ve 70 mm'de 132 katının geçerliliğini ve hacimsel çakışmalarını sınar, STEP'i tekrar açıp katı sayısını denetler. Üç örnekte çakışma bulunmadı. Kaporta, batarya, kontrol kutusu, kablolar, sensörler, kılavuzlar ve bağlantı elemanları dahil değil. Tam strok, bakım erişimi ve üretici katılarıyla doğrulama açık.
