# SSDrive ailesi · Rev B tasarım incelemesi

[3B montajı incele](m04/viewer.html) · [Beş A3 pafta](m08/SSDrive_M08.pdf) · [Parça listesi](m08/bom.csv) · [Koordinatlar](m08/coordinates.csv) · [Sayısal sonuçlar](m04/review.json)

**Karar** — M için 500 kg brüt hedef korunuyor. 2,5 m yarıçaplı yüklü dönüşte yeni deney hızı 0,25 m/s. M-04 Rev B, iç yerleşim için güncel referans. M-01 dış görünüşü ile Isaac Sim kaydı ilk kavramı gösteriyor. Bu dosyaları üst üste bindirmek kabuk uyumunu kanıtlamaz. Hiçbir modelin fiziksel kapasitesi onaylanmış değil.

## 1 · Kasa, taşıyıcı ve palet

| Model | Bulgu | Değişiklik ve kalan pay |
|---|---|---|
| S | Kasa merkezi −150 mm iken X ve Y yönünde aynı anda 10 mm öne ve yana hata, taramaya yaklaşık 0,47° giriyor. | Kasa merkezi −165 mm. Dört hata köşesinde kontrol edildi. En küçük açı payı 0,91°. Nominal konumda 15 kaymaz şeride temas var. |
| M | 520 mm net giriş ile 460 mm şasi arasında her yanda 30 mm var. | Tabla kaplaması kalkarken 9 enine kirişten 7’sine temas ediyor. 2° açı ve 15 mm yana hatada şasinin dikdörtgen izdüşümü açıklığı aşıyor. İstasyon hizalaması gerekli. |
| L | 540 mm genişliğindeki eski kaplama dış kızakların başladığı ±280 mm’ye ulaşmıyordu. | Platform 1.060 × 660, kaplama 1.040 × 650 mm. Nominal dış kızak örtüşmesi her yanda 45 mm. Ray açıklığı 740 mm. |

L’de raylar arasındaki yan pay 40 mm. 2° açı ve 15 mm yana sapmayla platformun dikdörtgen izdüşümünden 6,70 mm kalır. 1.280 × 640 mm tampon için aynı durumda 12,86 mm kalır. Bu geometri örnek istasyon içindir. Yeni ray konumu paletin her iki yanında 30 mm nominal destek bırakır. [FreeCAD temas alanları](contacts.json) dış kızaklarda yaklaşık 46.573’er mm², orta kızakta 124.800 mm², istasyon raylarında 36.000’er mm² gösteriyor. Yüzey teması, yükün ahşapta nasıl dağıldığını tek başına göstermez. S’de kasa sabitlemesi, L’de palet sehimi ve her ikisinde gerçek taşıyıcı toleransları açık.

## 2 · M-04 Rev B iç yerleşimi

![Tabla ve üst kapaklar gizli, güç ve sinyal koridorları görünür](m04/internal.jpg)

X ileri, Y sol, Z yukarı. Z sıfırı tekerler nominal konumdayken zemin. CSV ve 3B görünümdeki numaralar FreeCAD parça sırasıyla aynı. 118 katının 16’sı kablo ve terminal alanı. Dosyada fiziksel parçalar, cihazlar için ayrılan hacimler ve kablo geçişleri birlikte gösterilir.

- İki hücre tablası şasi merkezinin önünde ve arkasında. Aralarında kaldırma kirişi, açısal aktarma, yatay motor ve itici var. Sekiz hücreli her sıra için 29 mm adım kullanıldı. Aday hücreler arasında 1,9 mm ve ayrılmış terminal hacmine kadar 1,2 mm kalıyor. Bunlar geometrik boşluklar. Yalıtım, sıkıştırma, şişme, bağlantı ve bakım payı tedarikçiyle doğrulanmalı.
- Dört adet Ø20 × 126 mm mil, içi boş burçların içinde hareket ediyor. 55 mm strok sonunda en az 60 mm burç kavraması kalıyor. Ø34 × 108 mm itici için minimum örtüşme 38 mm, alt konumda dip payı 3 mm. Kaldırma alt kirişi yan plakalar üzerinden profillere oturuyor.
- Motor, redüktör, mil ve yatak için ayrı hacimler var. 60 × 82 × 60 mm motor ve 60 × 44 × 60 mm redüktör hacimleri tasarım hedefidir. Bu hacimlere uyan bir 250 W motor veya 40:1 redüktör seçilmiş değil. Göbek, rulman, bağlantılar, mil toleransları ve fren için üretici çizimleri gerekiyor.
- Öndeki iki dikey kutu bilgisayar ve STM32 için. Arkada dört sürücü var. Uçlardaki iki tarayıcı yalnızca navigasyon adayı. Tarayıcı optik merkezini hacim merkezinde varsayarsak komşu kutular tam ileri eksenden ±67,5° sonra görüşü kesebilir. İki uçtan yapılan bu basit yön hesabı yanlarda yaklaşık 45° boşluk gösteriyor. Gerçek optik merkez, taşıyıcı ayakları ve mesafe etkisi ayrıca incelenmeli. M-06’nın ideal 360° lazeri bu iki sensörle eşdeğer sayılmadı.
- Üst plakada merkez, dört kılavuz, sekiz bağlantı ve sekiz kablo geçişi için 21 delik var. Ø22 geçişlerde ayrılan Ø16 hacim çevresinde 3 mm radyal pay var. Güç ve sinyal kanalları ayrıldı. Kablo demeti, soket, bükülme yarıçapı, hareketli bağlantılar, havalandırma ve sökme sırası açık.

[Montaj kontrollerinde](m04/checks.json) kaldırma 0, 25 ve 55 mm, ortak teker hareketi −4, 0 ve +4 mm. Alt ve üst konumlarda ayrıca dört tekerin tüm bağımsız ±4 mm uç kombinasyonları var. Tekrarlanan durumlar çıkarıldığında 37 örnek elde edildi. M-04 ile 19 taşıyıcı katısı birlikte sınandı. 0,001 mm³ üstü ortak hacim bulunmadı. En küçük yatak–profil mesafesi 2 mm, lastik–profil mesafesi 4 mm, kapalı tabla–kapak mesafesi 11 mm. Bu örnekler sürekli hareket, yük altında esneme veya tolerans analizi yerine geçmez.

### Boyutlar için kullanılan referanslar

| Aday | Tasarım girdisi | Karar |
|---|---|---|
| [EVE LF32 çizimi ve Tablo 3](https://www.dnkpower.com/wp-content/uploads/2025/03/EVE-LF32-Prismatic-Battery-Datasheet.pdf#page=10) | 3,2 V, 32 Ah, 730 ±50 g. Tablodaki üst boyutlar 149,1 × 27,1 × 94,8 mm. | Daha geniş toleranslı tabloyu kullandık. Kalınlık belirtilen basınç ve doluluk koşuluna bağlı. Serbest paket ölçüsü ayrıca gerekli. |
| [STM32 Nucleo-64 MB1360, UM2324](https://www.st.com/resource/en/user_manual/um2324-stm32-nucleo64-boards-mb1360-stmicroelectronics.pdf#page=13) | Kart yüzü 70 × 82,5 mm | 100 × 90 mm yüz içinde. Konnektörler dahil 38 mm derinlik açık. |
| [Raspberry Pi 5 çizimi](https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008347-DS-1-raspberry-pi-5-mechanical-drawing.pdf) | Kart yüzü 85 × 56 mm | IPC için mekanik örnek. Soğutucu, kablo ve işlem kapasitesi ayrı doğrulanmalı. |
| [Hokuyo UST-10LX](https://www.hokuyo-aut.jp/dl/UST-10LX_Specification.pdf#page=3) | Sensör gövdesi 50 × 50 × 70 mm | İki konum. Kablo ve koruyucu alan doğrulaması kapsam dışında. |

## 3 · Kütle, teker yükleri ve devrilme göstergesi

[Parça hesabı](m04/mass.py) her cismin ağırlık merkezini kütlesiyle ağırlıklandırıyor. Ataletler ortak merkeze paralel eksen teoremiyle taşınıyor. Gazebo’ya çapraz terimler de aktarılıyor. Cihazların iç dağılımını bilmiyoruz, boyutlarını eşdeğer homojen kutu olarak kullandık. Tekerler Gazebo’da silindir. 40 kg dara için dört ayak toplam 12 kg, iki boyuna kiriş toplam 10 kg ve dokuz enine parça toplam 18 kg varsayıldı.

| Bütçe | kg |
|---|---:|
| Parçalara dağıtılan tahmini kütle | 94,744 |
| Gövde bütçesinin henüz dağıtılmamış kısmı | 22,150 |
| Hareketli tabla bütçesinin henüz dağıtılmamış kısmı | 3,106 |
| Araç toplamı | 120 |
| Taşıyıcı ve ürünle toplam | 620 |

Kalan kütle bütçelerini gövde ve tablanın merkezine yerleştirdik. Sonuçlar tartıma duyarlı. 500 kg ortalı, 500 mm yüksek ürün senaryosunda toplam kütle merkezi Z = 456 mm. 900 mm yüksek ürün 80 mm ileri ve 40 mm sola alındığında toplam merkez yaklaşık (59, 30, 605) mm oluyor.

[108 hesap durumu](m04/loads.csv) dört farklı ürün kaçıklığını, −5° / 0° / +5° eğimi, ±0,35 ve 0 m/s² boyuna, ±0,10 ve 0 m/s² enine ivmeyi birleştirir. Bunlar analitik taramadır. [Gazebo koşuları](m03/results.json) ayrı tutulur.

Eşit düşey rijitlikli dört destek için a = 270 mm, b = 190 mm. Eğim θ, araç merkezinin yüksekliği z ve ivmeler ax, ay ise bileşke merkezi cx = x − z(ax + g sin θ)/(g cos θ) ve cy = y − z ay/(g cos θ). Her teker tepkisi Nᵢ = mg cos θ × (1 + xᵢ cx/a² + yᵢ cy/b²)/4. Hesap toplam kuvvet ile iki momenti kontrol eder. Bir teker tepkisi sıfırın altına inerse dört temas varsayımı geçersizleşir.

Tarama sonucu teker başına **471–2.558 N** ve destek dikdörtgenine en az 135 mm kenar payı çıktı. Elastomerlerin eşit çalışması varsayıldı. En yüksek tepkinin tamamı 4 mm’ye sığdırılsaydı doğrusal model yaklaşık 640 N/mm gerektirirdi. Önyük ve yaysız kütle dahil gerçek yay seçimi yapılmadı. Basitleştirilmiş eşit tahrik paylaşımında gereken sürtünme katsayısı yaklaşık 0,46. Yanal sürüklenme, darbe ve farklı zeminler bu değeri değiştirebilir.

**Teker mili.** 22 mm dolu mil ve yatak merkezinden teker ortasına 44 mm çıkma varsaydık. Taramanın en yüksek 2.558 N tepkisini ve 25,36 N·m tasarım torkunu aynı anda uygulayan örnekte eğilme gerilmesi 107,7 MPa, burulma kayma gerilmesi 12,1 MPa ve eşdeğer von Mises gerilmesi 109,7 MPa çıktı. Kama kanalı, çentik, yorulma, yatak ömrü ve malzeme dayanımı henüz hesaba katılmadı.

## 4 · Tahrik, enerji ve kaldırma

Dönüş için iki yük düzeninde yüksek çıkan tepe torkunu kullandık. Varsayılan teker torku limiti 250 W / (3.000 × 2π / 60) × 40 × 0,85 = **27,06 N·m**.

| 2,5 m yarıçapta hız | Tepe | 1,5 ile | Değerlendirme |
|---|---:|---:|---|
| 0,45 m/s | 19,48 N·m | 29,22 N·m | Pay yetersiz |
| 0,32 m/s | 18,49 N·m | 27,73 N·m | Pay yetersiz |
| 0,25 m/s | 16,90 N·m | 25,36 N·m | Deney için seçildi |

M-05’in yazılım modelinde dönme komutuyla birlikte doğrusal hız 0,25 m/s ile sınırlandı. Düz sürüşte 0,50 m/s kaldı. Gazebo’daki yön geri beslemesi M-05'in içinde çalışmıyor. Keskin dönüşler, yerinde dönme ve ani komut geçişleri için bu hesap yeterli değil. 5° rampada eşit paylaşımla yalnız eğimi tutmak için teker başına 9,27 N·m çıkar. Bu değer park freni seçimi için tek başına kullanılamaz.

Önceki 40 Ah varsayımı yerine yerleşimdeki 16 adet 32 Ah hücre adayının nominal enerjisi 1.638,4 Wh. %80 kullanılabilir payla 1.310,72 Wh. Dört motor anma gücündeyken ve kaldırma kapalıyken varsayılan giriş 1.300 W, nominal gerilimde 25,39 A. Hücre, BMS, sigorta, ısı ve rejenerasyon limitleri henüz doğrulanmadı.

Kaldırmada tasarım kuvveti 1,5 × 520 × 9,80665 = 7.649 N. Vida tarafında 5 mm ilerleme ve %70 verimle yaklaşık 8,70 N·m gerekir. Varsayımsal 16 mm çekirdek, 180 mm serbest boy, K = 2 ve E = 210 GPa ile ideal Euler yükü 51,45 kN. Bu, gerçek vida kapasitesi değildir. [THK seçim rehberi](https://www.thk.com/eu/en/products/ball_screw/selection/0006/) doğrultusunda basma, burkulma, gerçek yataklama ve üretici izinleri ayrı değerlendirilmelidir. Kaçık ürün yaklaşık 403 N·m moment oluşturuyor. 60 mm kol üzerinden taşınması durumunda kuvvet çifti yaklaşık 6,72 kN olur. Bu yükü dört burca eşit bölmedik.

## 5 · Sehim ve yerden açıklık

[Ön hesapta](m04/review.py) merkezden tekil yük alan basit mesnetli kirişler için δ = F L³/(48 E I) kullanıldı. [MIT kiriş deplasmanları](https://ocw.mit.edu/courses/3-11-mechanics-of-materials-fall-1999/13534abb67b86d2fb8ee11a1f4f2b8c4_MIT3_11F99_bdisp.pdf) bu ideal mesnet durumunu açıklar. Her yarım tabla için tam genişlikte ankastre bir şeride eşit yayılan yük varsayıldı ve δ = F L³/(8 E I) uygulandı.

| Eleman | Model | Gerilme | Sehim |
|---|---|---:|---:|
| Tek boyuna profil | 30 × 52 × 3 mm, açıklık 540 mm | 85,6 MPa | 0,381 mm |
| Kaldırma alt kirişi | 92 × 16 mm, açıklık 256 mm | 124,7 MPa | 0,405 mm |
| Yarım tabla | 400 × 20 mm, kol 320 mm | 22,9 MPa | 0,839 mm |

Profillerde 210 GPa, tablada 70 GPa varsayıldı. Başlangıçtaki 30 mm açıklıktan yaklaşık 2,45 mm denetim sapması, 4 mm teker hareketi ve üç sehimi çıkardığımız örnekte **21,92 mm** kalıyor. Bu bir duyarlılık hesabı. Merkezi iticinin gerçek temas alanı, noktasal yükler, burç rijitliği, bağlantılar, delikler, gövde ağırlıkları, toleranslar ve zemin profili için ayrıntılı çözüm gerekiyor. Sonlu elemanlar analizi veya saha ölçümü yapılmadı.

## 6 · Tekrarlama ve açık işler

[Deneyleri yeniden çalıştırma](M03-M08.md) · [11 açık kabul maddesi](m08/acceptance.csv). Çizim, kütle ve parça listesi aynı [yerleşim tanımından](m04/layout.py) türetilir. M-02 ve M-03 koşularının ürettiği yeni sonuçları referansla karşılaştırdıktan sonra ilgili kayıtları güncelle. Aşağıdaki komutlar kayıtlı M-03 sonuçlarını kullanır.

```bash
python3 -m engineering.ssdrive_family.m04.review
python3 -m engineering.ssdrive_family.m08.drawings
engineering/ssdrive_family/m04/viewer.sh
python3 -m pytest -q tests/engineering
```

3B görünümü yeniden üretmek için M-04 FreeCAD çıktısı ve Mission Control web bağımlılıkları gerekir. Hazır görünüm tarayıcıda çevrimdışı açılır. Gerçek bileşen seçimi, kart yüklemesi, prototip, fren ve yük deneyi, koruyucu sistemlerin doğrulanması ve imzalı saha kabulü açık. [ISO 3691-4](https://www.iso.org/standard/83545.html) kapsamına göre yetkin ekiple inceleme yapılmalı.
