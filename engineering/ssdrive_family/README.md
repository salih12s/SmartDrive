# SSDrive ürün ailesi · Fabrika içi taşıma

22 Aralık 2026 · Rev C · Ön tasarım · İlk pilot **SSDrive M**

**[3B iç montajı aç](m04/viewer.html) · [Hesap ve yerleşim incelemesi](review.md)** · [Çevrimdışı yük karşılaştırması](index.html) · [M-02 yüklü Gazebo deneyi](m02/README.md) · [M-01 FreeCAD](SSDrive_M01.FCStd) · [M-01 STEP](SSDrive_M01.step) · [RevF2 kayıtları](../revf2/README.md) · [Mevcut fabrika senaryosu](../../docs/learning/v8-factory.md)

| Özellik | SSDrive S | SSDrive M | SSDrive L |
|---|---|---|---|
| Hedef brüt yük | 100 kg | 500 kg | 1.200 kg |
| Taşıyıcı ölçüsü | 600 × 400 mm | 800 × 600 mm | 1.200 × 800 mm |
| Kullanım | Küçük parçalar | Üretim hattı besleme | Ağır malzeme ve palet |
| Mekanizma | Sabit tabla | Kaldırılabilir tabla | Ağır yük platformu |
| Tasarım | Mevcut RevF2 temeli | Yeni alçak şasi | Yeni ağır yük şasisi |

**Yük hedefleri** ürün, ambalaj, taşıyıcı ve yükle hareket eden fikstürün toplamını kapsar. Sabit kaldırma modülü aracın kendi kütlesine dahildir. Tablodaki ölçüler taşıyıcının tabanını tarif eder. Üç aracın da fiziksel taşıma kapasitesi henüz doğrulanmadı.

## Rev C · Mekanik uygunluk ve ölçülü çizimler

**[11 A3 paftayı aç](SSDrive_RevC.pdf)** · [Aday parçalar ve açık kontroller](parts-revc.csv) · [Dört CAD görünüşü](index.html#revc)

| Model | İnceleme ve çizimler | Yeni yerleşim | Üretimi engelleyen konu |
|---|---|---|---|
| S-02 | [Rapor](s02/README.md) · [3 pafta](s02/SSDrive_S02.pdf) · [STEP](s02/SSDrive_S02.step) | RevF2 adaptörü ve [altı paketli kasa](s02/S02_6pack.step) | Kasa yük koşulu, bağlantı ve teker cebi |
| M-09 | [Rapor](m09/README.md) · [3 pafta](m09/SSDrive_M09.pdf) · [Kaldırma](m09/lift/README.md) · [K01 paftası](m09/lift/K01.pdf) · [STEP](m09/SSDrive_M09.step) | Şaşırtmalı motorlar, 16 hücre, yeni 559 mm taşıyıcı alt kotu | Eski istasyona sığmıyor. Kaçık yükte katsayılı radyal kuvvet aday sınırını aşıyor |
| L-02 | [Rapor](l02/README.md) · [4 pafta](l02/L02.pdf) · [STEP](l02/SSDrive_L02.step) | EPAL 1 temasları, 455 mm istasyon, altı kayışlı tahrik | Yatak ve motor çıkış yükü, kriko senkronizasyonu ve yük tutma |

Geometri kontrolleri yalnız modellenen katılar ve kaydedilen konumlar içindir. Katalog değerleri ve hesap varsayımları her raporda ayrıldı. Bu çizimler satın alma, imalat veya yük altında kullanım onayı vermez. S-01, M-01…08 ve L-01 aşağıda karşılaştırma için korunuyor. Eski istasyon, enerji ve simülasyon sonuçları yeni mekanik seçeneklere taşınmadı.

Aşağıdaki modeller M-09 için [montaj betiği](m09/assembly.py) çalıştıktan sonra `bash engineering/ssdrive_family/preview_revc.sh` ile yeniden görüntülenebilir. A3 dosyalarını birleştirmek için PyMuPDF ile `python3 engineering/ssdrive_family/sheets.py` çalıştırılır.

| S-02 · Sabit adaptör | M-09 · Üst modül gizli |
|---|---|
| ![S adaptör cebi](S02.jpg) | ![Şaşırtmalı motorlar ve hücreler](M09-base.jpg) |
| **M-09 · Kaldırma modülü** | **L-02 · Tabla ve palet gizli** |
| ![Yüksek istasyon seçeneği](M09.jpg) | ![L şasi ve krikolar](L02.jpg) |

## Önceki sekiz aşamada SSDrive M

**[M-03–M-08 deneyleri, sınırlar ve çalıştırma komutları](M03-M08.md)** · [Ön çizimler](m08/SSDrive_M08.pdf) · [Malzeme listesi](m08/bom.csv) · [Açık kabul maddeleri](m08/acceptance.csv)

| Aşama | Elde edilen çıktı | Açık konu |
|---|---|---|
| M-01 | [Kaldırma ve giriş geometrisi](SSDrive_M01.step) | Gerçek taşıyıcı toleransları |
| M-02 | [7 yüklü Gazebo koşusu](m02/README.md) | Aktarma ve enerji ölçümleri |
| M-03 | [10 eğim ve dönüş koşusu](m03/results.json) | Açık çevrim dönüş başarısız. Lastik verisi, fren ve devrilme doğrulaması gerekli |
| M-04 | [118 katılı iç yerleşim](m04/SSDrive_M04.FCStd) | Bağlantılar, dayanım ve süspansiyon |
| M-05 | [Elektrik arayüzleri](m05/system.svg) ve [C denetim kodu](m05/supervisor.c) | Kart, sürücü, sensör ve kablo seçimi |
| M-06 | [SLAM ve Nav2 ile gidiş dönüş](m06/results.json) | Gerçek algılama ve istasyon hizalaması |
| M-07 | [Mission Control görevi](m07/mission.json) ve [Isaac Sim sahnesi](m07/M07.usdc) | Canlı filo ve fizik bağlantısı |
| M-08 | [Beş A3 pafta](m08/SSDrive_M08.pdf), [plaka DXF](m08/M08-02.dxf) ve parça listesi | Üretim onayı, prototip ve saha kabulü açık |

M-02–03, M-06 ve M-07 ayrı deneylerdir. Aynı fizik motorunda kesintisiz çalışan bir fabrika çevrimi henüz kurulmadı. M için kaydedilen ölçümler S ve L için geçerli değildir.

| S-01 · Sabit tablada kasa | L-01 · Kaldırılmış palet |
|---|---|
| ![RevF2 üzerinde enine döndürülmüş kasa](S01.jpg) | ![Altı tekerli L, istasyon sehpası gizli](L01.jpg) |
| [FreeCAD](SSDrive_S01.FCStd) · [STEP](SSDrive_S01.step) | [FreeCAD](SSDrive_L01.FCStd) · [STEP](SSDrive_L01.step) |

## M-01 · Depodan hatta, boş taşıyıcıyla geri

| Tabla aşağıda | Ayaklı taşıyıcı kaldırılmış |
|---|---|
| ![M-01, alçak şasi ve tabla](m01-lowered.jpg) | ![M-01, ayakları zeminden ayrılmış taşıyıcı](m01-lifted.jpg) |

İlk çalışmada tek tip ayaklı taşıyıcı ve iki sabit istasyon kullandık. 800 × 600 mm dış ölçü [EPAL 6](https://www.epal-pallets.org/eu-en/load-carriers/epal-6-half-pallet) ile aynı. Ayaklar ve kirişler bu deneye özel. Standart bir paletin altına giriş ayrıca incelenmeli.

| [M-01 tasarım varsayımları](m01.json) | Nominal yerleşim |
|---|---|
| Tampon dahil şasi ve hareketli tabla | Şasi 900 × 460 × 190 mm, tabla 640 × 400 mm. Araç uzun eksen boyunca girer. |
| Dört adet 40 × 40 mm ayak | 600 mm en içinde 520 mm net giriş kalır. Ortalı girişte her yanda 30 mm boşluk vardır. |
| Tabla üstü 225 mm, kiriş altı 250 mm | İlk 25 mm hareket sonunda tabla kirişlere değer. |
| Toplam hareket 55 mm | Tabla 280 mm yüksekliğe çıkar. Taşıyıcı ayakları zeminden 30 mm ayrılır. |

[FreeCAD üreticisi](cad.py) giriş, temas ve tam kaldırma konumlarının her birinde 82 katıyı kontrol etti. 0,001 mm³ üzerinde ortak hacim bulunmadı. Tabla ile kirişler arasındaki en kısa mesafeler sırasıyla 25, 0 ve 0 mm çıktı. STEP tekrar açıldığında 82 katı okundu. CAD dosyaları kaldırılmış konumu gösteriyor. Kılavuzlar ve miller hareketin kapladığı alanı temsil ediyor. Güncel mil, güç aktarımı ve batarya yerleşimi [M-04 Rev B](review.md) dosyasında. M-01 ilk dış görünüşü korur.

**Hizalama önemli.** Dikdörtgen dış sınırlarla yapılan ön hesapta 2° açı hatası ve 15 mm yana kayma birlikte oluştuğunda 30 mm yan pay tükeniyor. Bu hesap yuvarlatılmış tamponun tam temas açısını vermez. İlk saha ölçümünde ayaklar arasındaki en dar açıklığı, en alçak kirişin yerden yüksekliğini, yüksüz ve yüklü sehimi, yaklaşma açısını ve yana sapmayı kaydet.

[Kinematik çalışma](study.py) 6 m düz gidiş ve aynı yol üzerinde 6 m boş dönüş varsayar. Robot taşıyıcıyı hatta bırakır. Ürünler boşaltılınca aynı taşıyıcıyı geri getirir. 40, 250, 440 ve 500 kg için 14’er konum kaydedildi. 40 kg boş taşıyıcıyı temsil eder. Kütle yalnızca hedef kontrolüne girer. Hareketler tüm yüklerde aynıdır. Teker kuvvetleri, kayma, frenleme, tüketim ve kaldırma kuvveti ölçülmedi.

**Örnek sipariş** için 40 kg taşıyıcıya 20’şer kg gelen 20 kasa yüklenirse toplam 440 kg olur. Bu, M hedefinin %88’i. 24 kasayla toplam 520 kg olur. 20 yuvalı taşıyıcı varsayımıyla 20 + 4 kasa iki seferde 440 ve 120 kg yapar. Tek parça 520 kg yük M için elenir. L’ye geçişte taşıyıcı ve istasyon uyumu ayrıca kontrol edilir.

## M-02 · Tahrik, kaldırma ve yüklü Gazebo deneyi

[Deney raporu](m02/README.md) · [Varsayımlar](m02/assumptions.json) · [Yedi koşunun sonuçları](m02/results.json)

M-01 ölçülerini kullanarak Gazebo’da 40, 250, 440 ve 500 kg brüt yükleri kaldırdık, düz zeminde 6 m taşıdık ve bıraktık. Kaçık yük, yüksek yük ve 40 kg boş dönüş ayrı koşularda denendi. 520 kg tek sefer sınırını geçtiği için simülasyona alınmadı.

500 kg ortalı yükte en düşük ayak açıklığı 27,55 mm oldu. Ürün merkezini 80 mm öne ve 40 mm sola kaydırmak en yüksek teker yükünü yaklaşık %34 artırdı. Bu bulgu teker ve yatak seçiminde yükün konumunu da hesaba katmayı gerektiriyor. Motor, redüktör, vidalı mil ve batarya değerleri karşılaştırma varsayımlarıdır.

## S-01 · RevF2 sabit tablasında kasa yönü

[RevF2](../revf2/README.md) tablası 864 × 690 mm, kaymaz alan 650 × 654 mm. [Yerleşim kontrolü](s01.py) mevcut FreeCAD dosyasının bir kopyasını ve sensörleri açık URDF’yi kullanır. İncelenen yerleşimlerde kasa köşeleri yuvarlatılmış kaymaz alan içindedir. Kasa ile araç arasında hacim çakışması görülmedi.

[ROS sensör tanımında](../../src/smartdrive_description/urdf/components/revf_sensors.xacro) LiDAR yatayda ±135° tarıyor. Tarama düzlemi kasa tabanının 34,8 mm üzerinde. Aşağıdaki hesap bu yüksekliğe ulaşan düz ve opak kasa duvarları içindir. X ekseni aracın önüne bakar, Y merkezi sıfırdır.

| Kasanın X × Y ölçüsü | Kasa merkezinin X konumu | LiDAR’dan en yakın köşenin açısı | Sonuç |
|---|---:|---:|---|
| 600 × 400 mm | −75 mm, kaymaz alanın merkezi | 124,99° | Taramanın iki ucunda 10,01° görüş kaybı olası. |
| 400 × 600 mm | −150 mm | 136,40° | Nominal tarama sınırının her yanında 1,40° pay kalır. |
| 400 × 600 mm | −165 mm, Rev B | 137,73° | Her iki eksende ±10 mm konum hatasıyla en az 0,91° pay kalıyor. |

S-01 modelinde üçüncü yerleşimi ve 200 mm yüksekliğinde açık bir kasayı kullandık. RevF2’nin kopyasıyla birlikte 153 katı kontrol edildi. Kasa sabitleme, konumlama yuvası, algılama, aks yükleri ve yerleşim toleransı birlikte kontrol edilmeli. P01’deki 80 g numune ve yüksüz Gazebo sürüşü, 100 kg hedefini doğrulamaz.

## L-01 · Yükseltilmiş istasyonlar arasında palet

İlk senaryo ham madde veya mamul paletlerini iki yükseltilmiş istasyon arasında aktarmak. [EPAL 1](https://www.epal-pallets.org/eu-en/load-carriers/epal-euro-pallet) yaklaşık 25 kg kabul edilirse 1.200 kg hedeften fikstürsüz ürün ve ambalaja yaklaşık 1.175 kg kalır.

1.200 × 800 mm palet kendi merkezi etrafında döndüğünde köşeleri yaklaşık 1.442 mm çapında bir çember çizer. Bu değer yalnızca paleti kapsar. V8’de RevF2 için kullanılan 1,18 m merkez aralığını L’ye aktarmıyoruz. Yeni şasiyi kesinleştirmeden önce istasyon yüksekliği, destek yüzeyleri, giriş yönü, yük taşması ve dönüş alanı ölçülmeli. Zeminden alma, raf istifleme ve pres kalıbı taşıma ayrı çalışmalar gerektirir.

[L-01 ön yerleşiminde](variants.py) altı adet Ø200 × 64 mm teker, 1.280 × 640 mm dış sınır ve 1.060 × 660 mm platform kullandık. Sabit raylar arasında 740 mm açıklık var. Platformun iki yanında nominal 40 mm kalıyor. [Temas kontrolünde](contacts.json) 650 mm genişliğindeki kaplamanın üç kızağa da değdiğini doğruladık. Tabla 300 mm’den 370 mm’ye yükseliyor. 335 mm’deki paleti son 35 mm’de kaldırıyor. Üç konumda 67 katı kontrol edildi. CAD dosyasında istasyon var, görselde tekerleri göstermek için gizlendi. Palet temsili. Tahrik, yük tutma, strok ve mukavemet için gerçek istasyon ve yük verileri gerekiyor.

## Tekrarlama

[family.json](family.json) model hedeflerini ve örnek siparişleri tutar. Hesaplayıcıyı çevrimdışı kullanmak için bu dizindeki `index.html` dosyasını tarayıcıda aç. Ölçüler değişince depo kökünden aşağıdaki komutlarla `study.js` ve `build/ssdrive_family/m01.csv` dosyalarını yenile ve testleri çalıştır.

```bash
python3 engineering/ssdrive_family/study.py
python3 -m pytest -q tests/engineering
```

WSL, Windows FreeCAD 1.1 ve Blender 5.3 ile `engineering/ssdrive_family/regenerate.sh` çalıştırıldığında M-01 için CAD ve iki görünüş de yeniden üretilir. `engineering/ssdrive_family/variants.sh` aynı araçlarla S-01 ve L-01 modellerini ve görsellerini üretir. S-01 sensör kontrolünü ROS 2 Jazzy ortamında ayrı çalıştırabilirsin.

```bash
colcon build --packages-select smartdrive_description --symlink-install \
  --build-base build/ssdrive_family/ros --install-base build/ssdrive_family/install
source build/ssdrive_family/install/setup.bash
xacro src/smartdrive_description/urdf/smartdrive_revf2.urdf.xacro sensors:=true > build/ssdrive_family/s.urdf
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/engineering/ssdrive_family/s01.py")"
```

Çalışmalar bağımsızdır. RevF2, P01, ürün sitesi, sürücüler ve görev dağıtıcısı mevcut biçimleriyle kalır. Bu araçlar fiziksel robota komut göndermez.

## Hangi taşımaları hedefliyoruz?

Birinci öncelik depodan üretim hattına kasa ve malzeme arabası götürüp boş taşıyıcıyı geri getirmek. İkinci öncelik işlenmiş metal parça ve bitmiş ürün paletlerini sabit istasyonlar arasında aktarmak. Bu sıralama, farklı fabrikalarda tekrar eden işleri ortak bir tasarımla karşılama ve ilk pilotun kapsamını sınırlama tercihidir.

[IFR’nin Eylül 2026 raporunda](https://ifr.org/ifr-press-releases/news/global-sales-of-professional-service-robots-surge-24-percent) 2025 için bildirilen 117.500 taşıma ve lojistik robotu, profesyonel hizmet robotu satışlarının %47’sini oluşturuyor. Bu grup fabrika dışındaki işleri de kapsıyor. İncelenen kaynaklar Türkiye’de hangi kilogram aralığının en çok satıldığını göstermiyor. Aşağıdaki örneklerden ülke çapında pazar payı çıkarılamaz.

| Fabrika ve kaynak | Sahada bildirilen iş | SSDrive için tasarım kararı |
|---|---|---|
| [Unilever Konya, Milvus vaka çalışması](https://milvusrobotics.com/tr/case-study/unilever-konya-hpc-factory) | 100’den fazla dağıtım noktası. Etiket kutuları için arabalar, şişe konteynerleri için 500 kg kapasiteli konveyörlü robot, ayrıca ambalaj ve boş palet akışı. | M ile dolu taşıyıcı teslimi ve boş dönüşü aynı görevde dene. 500 kg burada araç kapasitesi, her seferin ağırlığı bilinmiyor. |
| [BMW Regensburg, üreticinin açıklaması](https://newsroom.bmwgroup.com/global/intelligently-connected-factory-bmw-group-plant-regensburg-drives-digitalisation-and-automation-of-logistics-with-cloud-based-traffic-control-system/) | Küçük parçaları çekici trenler, bir tona kadar büyük bileşenleri alçak taşıma robotları getiriyor. Karma filo iş gününde yaklaşık 10 bin teslimat yapıyor. | Parça büyüklüğü, güzergâh ve teslim sırasına göre farklı araç kullan. Bir tonluk işi L ile incele. |
| [Cours, MiR vaka çalışması](https://mobile-industrial-robots.com/cases/cours) | Metal yüzey işleminde üç araçla günde yaklaşık 300 görev, taşınan yükler 200–1.100 kg. | Aynı tesiste M ve L sınıflarını birlikte değerlendirmek için somut bir örnek. |
| [Valeo, MiR vaka çalışması](https://mobile-industrial-robots.com/cases/valeo) | Otomotivde yaklaşık 18 palet/saat. Hat çıkışları, palet tipleri ve koridorlar farklı. | İlk keşifte palet tipi, yükleme biçimi, istasyon ve dönüş alanını birlikte ölç. |

- **Pazar kıyası** için [MiR600 palet modülü](https://mobile-industrial-robots.com/products/applications/mir-eu-pallet-lift-600) 500 kg, [MiR1350 palet modülü](https://mobile-industrial-robots.com/products/applications/mir-eu-pallet-lift-1350) 1.250 kg’a kadar yük belirtiyor. SSDrive hedefleri ayrı doğrulanacak. Ticari örneklerin motorları veya güvenlik sınırları doğrudan aktarılmayacak.

## Sıradaki deneyler

1. Bir vardiya boyunca her görev için zaman, başlangıç ve bitiş, taşıyıcı tipi, gerçek brüt kg, dış ölçü, ağırlık merkezi, boş dönüş, çevrim süresi ve teslim son saatini topla. L için zeminden alma ile istasyondan almayı ayrı say.
2. Taşıyıcı, istasyon veya güzergâh uyumsuzsa adayı ele. Uygun adaylarda öncelik sırasıyla geciken teslimat sayısını, boş kilometreyi ve teslimat başına enerjiyi azalt. Kasa sayısını artırırken hattı bekletme. Küçük ama hacimli işler için ölçü kısıtını koru.
3. M-03 dönüş modelini ölçülmüş yanal lastik kayması, yön değişimi ve teker yükleriyle karşılaştır. Gerçek taşıyıcının kirişlerini ve ölçülen yük merkezini modele aktar.
4. Geometri, aktarma, fren, akü, yük tutma ve sensör alanlarını model bazında doğrula. Fiziksel pilot öncesi yetkin ekip ile risk değerlendirmesi ve ilgili güvenlik gereklerini ele al. [ISO 3691-4](https://www.iso.org/standard/83545.html) sürücüsüz endüstriyel taşıtlar için bir başlangıç kaynağıdır.
