# Milestone 3A · SmartDrive mekanik ve elektronik sistem tasarımı

SmartDrive, arka yuvarlanma desteği ve iki bağımsız tahrik tekerleği olan küçük bir endüstriyel AMR prototipi olarak boyutlandırıldı. Tasarım, düz iç mekân zemini için 0,50 m/s ve yerleşimi sınırlandırılmış 10 kg yük hedefler. 5° rampa ve 0,35 m/s² kalkış, boyutlandırma senaryolarıdır. Rampa, taşıma kapasitesi ve duruş mesafesi fiziksel kabul bekler. Lidar ve kamera için URDF’de yer ayrılmıştır. Bu aşamanın tasarımı özerk hareketi veya sertifikalı bir güvenlik fonksiyonunu devreye almaz.

| Bilginin kaynağı | Örnek |
| --- | --- |
| Repo tanımı | Ø160 × 35 mm tekerlek, 420 mm iz, ±80 RPM sınırı, 20 kHz PWM, 100 Hz kontrol, 2048 sayım/tur. |
| Simülasyon ve host kanıtı | 2C Wokwi’de 20 kHz PWM ve 508,344 ms komut timeout’u gözlendi. Bu zaman, son RPM yanıtının ilk bitinden EN düşüşüne kadardır. Host ve 3A hesap testleri yazılım sonuçlarıdır. |
| Üretici belgesi | Motor hız/tork anma noktası, encoder çözünürlüğü, konvertör ve batarya katalog değerleri. |
| Model varsayımı | 22,65 kg URDF boş kütlesi, CoM hedefleri, sürtünme, verim, görev oranı ve 10 kg tabla sınırı. |
| Fiziksel ölçüm | Milestone 3A için fiziksel ölçüm yapılmadı. Saha doğrulama tablosundaki maddeler açık. |

[2C eğitim ve pin tablosu](milestone-02c-stm32.md) · [2C sonuçları](../../PROGRESS.md#milestone-2c--stm32-embedded-firmware)

## Mekanik sistem ve yük yolu

![Ölçülendirilmiş üst ve yan görünüş, tekerlekler, destek üçgeni ve bileşen hacimleri](figures/mechatronics/layout.svg)

- Gövde referansı **600 × 400 × 160 mm**, tabla **420 × 320 mm**, tekerlek dıştan dışa **455 mm**. Tekerlek sehim ve koruyucuları bu zarfın dışında ayrıca kontrol edilir. URDF eksenleri +X ileri, +Y sol ve +Z yukarıdır.
- Tahrik aksı `x=+10 mm`, tekerlek merkezleri `y=±210 mm`, arka destek noktası `x=−245 mm`. Destek bilyesi Ø66 mm. Zemin üzerinden tekerlek mili **80 mm**, model gövde merkezi **175 mm**. Üç temas noktası destek üçgenini tanımlar.
- İç lastik kenarı `|y|=192,5 mm`, gövde dış kenarı `|y|=200 mm`. Fiziksel gövdede her tarafta en az 7,5 mm’lik geometrik çakışmaya ek olarak salınım, montaj ve tolerans açıklığı için tekerlek cebi gerekir. Cep, yatak ve kayış koruyucusunun toleransları mekanik çizimde kapanacak.
- Yük tabladan traverslere, sonra iki tahrik mili yatağına ve arka desteğe aktarılır. Tekerlek mili iki yatakla taşınır. Öngörülen 1:1 dişli kayış aktarımı, tekerlek yük yolunu redüktör milinden ayırır. Kayış ön yükünün redüktör radyal yük sınırıyla uyumu, mil ve kama hesabı, cıvata/bağlantı rijitliği, muhafaza, zemin takılması ve yorulma açıktır.
- Batarya alçak ve arkaya yakın, güç ve kontrol hacimleri ayrı. Batarya zarfı, terminal ve söküm boşluğu dahil fiziksel karton maketle kontrol edilecek. Kablo çıkışı ve soğutma, bileşen kutuları çevresinde ayrılır. Aday motordaki Ø60 × 152 mm gövde, 12 mm çıkış mili ve 30,5 mm çıkıntı; miller, kayış ve lastik cebi birlikte kontrol edilerek yerleştirilir.
- Boş prototip için hedef `x=−90 mm, y=0, h=175 mm`. 10 kg yük için senaryo merkezi `x=−60 mm, y=0, h=300 mm`. Bu ikisiyle birleşik ağırlık merkezi yaklaşık **x=−80,8 mm**, **h=213,3 mm**. Tabla merkezi `x=+25 mm` olduğundan yükün bağlama konumu tablaya işaretlenir. Sahada boş ve yüklü üç temas yükü tartılır. Kütle tahmini gerçek ağırlık dağılımını belirlemez.

[Geometri kaynağı](../../src/smartdrive_description/urdf/smartdrive.urdf.xacro) · [Düzenlenebilir OpenSCAD](../../engineering/mechatronics/design/layout.scad) · [Yerleşim girdileri](../../engineering/mechatronics/design/layout.toml)

## Diferansiyel kinematik ve hız sınırı

İki tekerlek aynı çevresel hızı görürse robot düz gider. Sol ve sağ hız farklıysa gövde döner. Yarıçap `r`, iz `b`, gövde hızı `v` ve yaw hızı `ω` için bağıntılar şöyle yazılır.

```text
uL = v − ω b / 2                 uR = v + ω b / 2
nL,R [RPM] = uL,R · 60 / (2πr)
v = (uR + uL) / 2                ω = (uR − uL) / b
scale = min(1, 80 / max(|nL|, |nR|))     ikisi sıfırsa scale = 1
```

Düz **0,50 m/s → 59,68 RPM**. İki tekerlekte **80 RPM → 0,670 m/s** kinematik üst sınırdır. ROS’taki **0,50 m/s + 1,0 rad/s** birleşik isteği **34,62 / 84,75 RPM** ister. Hesap aracı iki hızı aynı katsayıyla ölçeklediğinde **32,68 / 80,00 RPM**, **0,472 m/s** ve **0,944 rad/s** çıkar. Bu işlem eğrilik oranını korur. Adayın varsayılan yüklü zarfı 75 RPM olduğu için bu senaryo ayrıca hız zarfını aşar. Bu ölçekleme 3A aracı ve üst düzey haberleşme tasarımı içindir. Mevcut ROS veya MCU sürüş koduna eklenmedi.

Hesapların çıktısındaki motor hızı 1:1 son aktarım nedeniyle **redüktör çıkış devridir**. Motorun iç rotor devri için üreticiden gerçek redüksiyon oranı ve tork-devir eğrisi alınır. Sıfır doğrusal hızda iki tekerlek zıt işaretle dönmeye devam edebilir. Boyutlandırma tork modeli yerinde dönüşteki lastik sürtünme ve yaw ataleti torkunu kapsamaz. Bunlar ayrıca ölçülür.

## Tork, çekiş ve taşıma hesabı

Bir tekerleğin yere uyguladığı kuvvet torkun yarıçapa bölünmesidir. Düz sürüşte simetrik tork paylaşımı kabulüyle toplam kuvvet yarıya bölünür. Yerçekimi ivmesi `g=9,80665 m/s²`, rampa açısı `θ`, yuvarlanma katsayısı `Crr`, saha tutunma katsayısı `μ`.

```text
Ntotal = m g cos θ
F = m (a + g sin θ) + sign(v) Crr Ntotal
T_wheel = |F| r / 2
T_design = 1.50 T_wheel
xe = xCoM − h (a + g sin θ) / (g cos θ)
ye = yCoM − h v ω / (g cos θ)
front_fraction = (xe − xrear) / (xaxle − xrear)
NL,R = Ntotal (front_fraction / 2 ± ye / b)
Nrear = Ntotal (1 − front_fraction)
F_grip = 2 μ min(NL, NR)
```

İleri sürüşte `F` pozitifken çekiş, negatifken frenleme gerekir. Durağan modelde yuvarlanma yönü ivmeden alınır. Eğim boyunadır. Yuvarlanma için `Crr=0,025`, nominal tutunma için `μ=0,55`, düşük tutunma örneği için `μ=0,22` varsayıldı. Model rijit gövde, düzlemsel temas ve eşit sağ/sol boyuna tork kabul eder. Yanal kayma, banket, engel darbeleri, gövde esnekliği, motor eğrisi ve aktarım boşluğu fiziksel tasarımda ayrıca değerlendirilir.

32,65 kg modelde 5° yukarı kalkış için **47,31 N**, tekerlek başına **1,89 N·m** ve 1,50 katsayıyla **2,84 N·m** gerekir. Varsayılan 3,0 N·m tekerlek sınırında bu senaryoda matematiksel olarak 10 kg tabla sınırına ulaşılır. Temas için her tekerleğin/desteğin toplam normal kuvvetten payı en az %5, çekiş için `|F| ≤ F_grip` kabul edildi. Aracın yük aralığı bu doğrusal eşitsizliklerin, tork sınırının ve tabla sınırının kesişimiyle hesaplanır. `off_center_payload` senaryosundaki **−24,59 N** arka reaksiyon, üç temas varsayımının o yerleşimde koptuğunu gösterir. Aynı koşulda yaklaşık **5,84 kg** model üst sınırı, yapısal ya da fiziksel taşıma kapasitesi anlamına gelmez.

## Redüktörlü DC motor ve H-köprü seçimi

1. Sürekli düz sürüş, rampa ve kalkış için tekerlek hızını ve kuvvetini hesapla. Üretici eğrisinde **aynı çalışma noktasında** hız, tork, akım ve termal görev sınıfını karşılaştır.
2. Mil torkunu kayış aktarımı ve verimle geri taşı. Başlangıç ve kilitli rotor akımını üretici verisiyle veya akım sınırlamalı tezgâhta belirle. Torkun kısa süreli mi sürekli mi olduğunu kontrol et.
3. Giriş geriliminin en düşük ve en yüksek durumunda hız, sürücü akımı, redüktör radyal yükü ve frenleme enerjisini doğrula. Boşta hız ve stall torku çalışma noktası seçiminde ayrı sınır değerleridir.

**Aday motor** Frankhumotor 60WS92-24V-S100 için üretici 24 V, 75 RPM anma hızı, 3,5 N·m anma torku, 3,5 A anma akımı ve 100 RPM boşta hız veriyor. 75 RPM ile 3,5 N·m’nin çarpımından hesaplanan anma noktasındaki mekanik çıkış yaklaşık 27,5 W. 22,4 V paket kesim tasarımında 24 V motor rayı için yüksek akımlı buck-boost tasarlanıyor. Tam tork-devir eğrisi, sürekli çalışma sınıfı, stall akımı ve montaj çizimi satın alma öncesi açık. Pololu #4695’in tavsiye edilen sürekli yükü 10 kgf·cm ≈ 0,98 N·m ve bu rampa hedefini karşılamıyor. [Frankhumotor ürün teknik tablosu](https://www.frankhumotor.com/24v-100rpm-3-5nm-60mm-geared-dc-motor-reduction-planetary-gearbox) · [Pololu #4695 üretici verileri](https://www.pololu.com/product/4695)

![Kontrol akışı, iki geri besleme kanalı ve bağımsız sürüş izni](figures/mechatronics/system.svg)

**Aday H-köprü** motor başına Pololu G2 24v21. Katalogda 40 V mutlak üst sınır, dalgalanma payıyla yaklaşık 34 V güvenli üst giriş önerisi ve 100 kHz’e kadar PWM belirtilir. 20 kHz sign-magnitude modu aday arayüzle uyumlu. PWM büyüklüğü belirler, DIR işareti seçer. PWM düşükken bu kartın fren modu ile SLP düşükken güç katının devre dışı olması farklı durumlardır. Kart SLP’yi kendi üzerinde yukarı çeker. Harici arayüzde EN ve donanım izni aktifken SLP yüksek olur. Aksi durumda yerel baskın aşağı çekme veya düşük sürme tasarlanır. MCU sökülü, reset veya 3,3 V kaybı halinde SLP seviyeleri osiloskopla doğrulanacak. Kartın varsayılan 50 A chopping eşiği prototip paketi için uygun bir koruma varsayımı oluşturmaz. VREF, sigorta, kablo ve BMS eşikleri ölçülen akımla koordine edilecek. [Pololu 24v21 pin tablosu ve akım sınırlama](https://www.pololu.com/product/2995)

## Encoder, STM32 ve UART

![Kontrol pinleri, 5 V encoder tamponu ve iki sürücüye giden bağlantılar](figures/mechatronics/wiring.svg)

- Same Sky AMT102-V adayında 512 PPR seçilip doğrudan tekerlek milinin eş eksenli ucuna takılır. A/B iki kanalın dört kenarı `512 × 4 = 2048` sayım/tur verir. Encoder redüktör girişine bağlanırsa redüksiyon sayımı değiştirir. Adayın uyumlu göbek çapı ve hizalama aparatı için ölçülen mil geometrisi gerekir. 5 V encoder A/B sinyalleri kısa kabloda 3,3 V ile beslenen 5 V giriş toleranslı TI SN74LVC244A tamponuna alınır. Kablo uzarsa diferansiyel hat sürücüsü ve 3,3 V alıcı değerlendirilir. [AMT10 üretici datasheet’i](https://www.sameskydevices.com/product/resource/amt10-v.pdf#page=4) · [TI SN74LVC244A](https://www.ti.com/product/SN74LVC244A)
- 100 Hz’de bir sayım **2,93 RPM**. 80 RPM’de örnek başına **27,31 sayım** beklenir. 2C’nin **50 sayım/örnek** denetimi ani sayaç farkına karşıdır. Encoder bağlantısı kopunca sabit sayı geçerli bir sıfır hız örneğine benzeyebilir. Hareket isteği, örnek zamanlaması ve akım/bağımsız hareket ölçüsüyle tutarlılık denetimi açık FMEA maddesidir.
- Sol encoder `PA8/PA9 TIM1`, sağ `PB4/PB5 TIM3`. Sol `PA6 PWM / PA0 DIR / PB0 EN`, sağ `PA7 PWM / PA1 DIR / PB1 EN`. `PA5` zamanlama test noktasıdır. JST/terminal ve kart jumper eşlemesi gerçek MB1717 revizyonunda doğrulanacak. 5 V NUCLEO beslemesi için uygun E5V/JP5 seçimi ve ST-LINK USB’nin geri besleme yolu kontrol edilir. `FLT` ve `CS` harici test noktalarıdır, 2C’de bu sinyallere ayrılmış MCU pinleri bulunmuyor. [MB1717 kart kılavuzu](https://www.st.com/resource/en/user_manual/um2953-stm32c0-nucleo64-board-mb1717-stmicroelectronics.pdf#page=13) · [ST revizyon B-02 şeması](https://www.st.com/resource/en/schematic_pack/mb1717-c031c6-b02_schematic.pdf) · [Kablo tablosu](../../engineering/mechatronics/design/wiring.csv)
- UART 115200 8N1, PA2 TX ve PA3 RX. Tezgâhta ST-LINK VCP yolu ve ilgili solder bridge’ler kart revizyonuna göre kontrol edilir. Harici 3,3 V kablolu alıcı seçilirse aynı hatta iki aktif TX bağlanmaz. ST-LINK ve harici transceiver birbirini dışlayan yollar olarak çizilir. Seri protokol satır sonlandırmalı `ENABLE`, `RPM L R`, `DISABLE`, `RESET`, `STATUS` ve `TIMING` komutlarını taşır. Host tek yazar olmalı, hareket hedeflerini yaklaşık 100 ms’de yenilemeli ve hatada otomatik ENABLE göndermemeli. CRC ve sıra numarası mevcut ASCII çerçevesinde yok. Sahada gürültü ve yeniden bağlanma davranışı doğrulanacak. ROS–UART bağlantısı 3A’da arayüz tanımıdır.
- 500 ms komut gözetimi, 0,50 m/s sabit hızla yaklaşık **0,25 m** gecikme mesafesine karşılık gelir. Gerçek toplam duruş mesafesine sürücü kesme, temas durumu ve mekanik yavaşlama eklenir. Wokwi çıkış kapanış kaydı saha duruş mesafesine çevrilmez.

## Batarya, güç dağıtımı ve termal bütçe

![Batarya, sigortalar, ayrı güvenlik ve mantık rayları ile seri tahrik kontaktörleri](figures/mechatronics/power.svg)

- Aday UPOWER UE-24Li10 **25,6 V, 10 Ah, 256 Wh** LiFePO₄ paket. Üretici 29,2 ±0,2 V şarj sınırı, 10 A standart ve 25 ±5 °C’de 15 A azami deşarj, 30 A/3 s darbe bildiriyor. Yaklaşık **150 × 68 × 135 mm** zarf ve 2,6 kg referans ağırlık yerleşim girdisidir. Tasarım düşük gerilim eşiği **22,4 V** varsayımıdır. Paket ve yük altındaki BMS davranışı test edilecek. Uygun CC/CV şarj cihazı, sıcaklık aralığı ve şarj sırasında donanımsal hareket kilidi ayrı seçilir. [UPOWER UE-24Li10 üretici datasheet’i](https://www.upowerbatteries.com/pdfs/UE-24Li10.pdf)
- Batarya artı ucuna yakın DC sigorta ve servis ayırıcıdan yıldız dağıtım noktasına çıkılır. DC ana ayırma, kısa devre kesme kapasitesi ve F_MAIN/F_TRACTION/F_L/F_R seçiciliği terminal ve BMS verileriyle kapatılacak. Motor gidiş-dönüşü bükümlü taşınır. Güç dönüşleri kısa ve ayrı tutulur. Mantık dönüşünün yıldız referansı, ST-LINK USB kalkanı ve şasi bağının toprak döngüsü etkisi yerinde ölçülür.
- Tahrik dalında iki seri DC ana kontak ve **24 V regüle motor rayı** vardır. Tam dolu paket motorun 24 V anma değerinin üstüne çıkar. Stok firmware tam duty üretebildiğinden ham paket gerilimi motor uçlarında bir varsayım olarak kullanılmadı. Buck-boost’un başlangıç akımı, akım sınırı ve ters enerji kabulü açık. Yerel ray kapasitansı, aktif dump ve deşarj yolu, BMS açsa bile rejeneratif enerjiyi güvenle karşılamalı. İnruş için ön şarj gerekirse E-stop sırasında açık kalan bir bypass oluşturulmaz.
- Mantık rayı hedefi **5 V / 17 W (3,4 A)**. NUCLEO, encoder ve arayüzler için 5 W, host ve yardımcılar için 12 W varsayıldı. Güvenlik rayı hedefi **24 V / 6 W (0,25 A ortalama varsayımı)**. Röle ve iki kontaktör bobininin gerçek tutma/çekme akımları bu bütçeye karşı ölçülecek. Aday MEAN WELL DDR-30G-5 **5 V/6 A** ve DDR-30G-24 **24 V/1,25 A**, G serisi giriş 9–36 V. Katalogdaki tipik verimler sırasıyla %85 ve %89. Kalkış akımı, regülatör çıkış adımı ve düşük gerilim açılışı doğrulanacak. [MEAN WELL DDR-30 üretici datasheet’i](https://www.meanwell.com/Upload/PDF/DDR-30/DDR-30-SPEC.PDF#page=2)

```text
Pmech = F · v
Ptraction = max(Pmech, 0) / (η_motor+aktarim · η_köprü · η_DC/DC) + 3 W
Paux = 17 W / 0,85 + 6 W / 0,89
Pavg = Paux + drive_fraction · Ptraction
Eusable = Vnom · Ah · 0,80 · 0,90
runtime = Eusable / Pavg
Ah_required = desired_hours · Pavg / (Vnom · 0,80 · 0,90)
```

Motor+aktarım %35, H-köprü %95, tahrik regülatörü %90 ve %60 hareket oranı model varsayımlarıdır. 184,32 Wh kullanılabilir enerji hesabı yaşlanma ve kullanılabilir doluluk payını içerir. Frenleme negatif mekanik güç olarak raporlanır. Çalışma süresine geri kazanım kredisi eklenmez. Güç tahmini ortalama çalışma noktası içindir. Kalkış, tıkanma, röle çekmesi, BMS kesmesi veya tekrarlı fren pikleri kablo ve bileşen seçiminde ayrı değerlendirilir.

İki 24 V / 3,5 A anma noktası aynı anda kullanılırsa motor uçlarında 168 W, H-köprü kaybıyla tahrik rayında yaklaşık **176,84 W / 7,37 A** gerekir. Diğer yükler ve konvertör kaybıyla paket tarafı yaklaşık **226,23 W**, 22,4 V’ta **10,10 A** çıkar. Aday paketin standart 10 A değeri bu hesapta aşılır. Tahrik dönüştürücüsü ve batarya seçimi için 4,86 A aktif rampa hesabının yanında pik ve sürekli akım limitleri ile termal derating de doğrulanacak.

Isı hesabında motor kaybı elektrik girişinden çıkış mekanik gücü çıkarılarak, kablo/conta/anahtar kaybı `Irms²R` ile değerlendirilir. Örneğin 5 A ve 60 mΩ toplam kablo döngüsü **0,30 V** düşüm ve **1,50 W** ısı verir. Bu direnç örnek girdidir. Nominal mantık regülatörü kaybı yaklaşık **3 W**, güvenlik regülatörü kaybı **0,74 W**. H-köprüde PWM anahtarlama ve frenleme kayıpları ayrıca vardır. Kapalı kutuda motor gövdesi, sürücü, dönüştürücü, sigorta yuvası ve krimpler için ortam/sıcaklık ölçümü yapılır. Termal derating, havalandırma, montaj yüzeyi ve vardiya çevrimi sonuçla belirlenir.

## Donanımsal acil durdurma ve yeniden başlatma

1. Mekanik kilitlemeli, pozitif açmalı iki NC kanallı buton bağımsız güvenlik rölesine girer. Aday Schneider XPSUAF13AP için iki NC acil durdurma girişi ve izlenen başlatma modları belgelenmiştir. Kesme gerilimi/akımı ve ayna geri bildirimi doğrulanmış K1/K2 iki ayrı seri tahrik kontağı olarak seçilecek. Ayna kontakları harici cihaz izleme döngüsünde (EDM) tutarsızsa reset engellenir. [Schneider XPSUAF13AP teknik dokümanı](https://iportal2.schneider-electric.com/Contents/docs/SQD-XPSUAF13AP_DATASHEET.PDF)
2. İzin kesildiğinde iki motor sürücüsünün SLP girişi donanım üzerinden düşük zorlanır ve K1/K2 bobinleri bırakır. Mantık beslemesi teşhise açık kalır. Bağımsız arayüzün açık drençli NRST hattıyla MCU’yu yeniden başlatması ve eski hedefleri temizlemesi tasarım gereksinimidir. Gate düşükken kapasitör enerjisi clamp/deşarj yolu ile güvenli sınıra iner. İzin hattı, röle, bobin koruması ve NRST davranışı hata enjeksiyonuyla sınanacak.
3. Butonu bırakmak hareket başlatmaz. Yerel izlenen reset, EDM ve kapalı şarj kilidi doğrulandıktan sonra kontaktörler hazırlanır. MCU açılışı ve sıfır çıkışları doğrulanırken sürüş inhibit’i tutulur. Ayrı yerel hareket onayı sonrasında host yeni oturumda ENABLE ve yeni RPM gönderebilir. Açılış, UART kablo takılması veya fault RESET komutu tek başına motor çalıştırmaz. Mekanik servis ayırıcısı bakım izolasyonu içindir.
4. Enerji kesildikten sonra tekerlekler serbest kalabilir. Eğimde geriye yuvarlanma tehlikesi bağımsız tutma freni veya uygun saha kısıtı gerektirir. Düz zemindeki kontrollü prototip testleriyle başlanır. Duruş kategorisi ve hedeflenen PL/SIL, risk değerlendirmesi ve gerçek güvenlik devresi doğrulamasıyla belirlenecek. Bu tasarım için elektriksel güvenlik ve endüstriyel güvenlik sertifikasyonu yapılmadı. [ISO 3691-4](https://www.iso.org/standard/83545.html) · [ISO 13850](https://www.iso.org/standard/59970.html)

## BOM, entegrasyon ve FMEA

[Düzenlenebilir BOM](../../engineering/mechatronics/design/bom.csv) üreticiyi, aday durumunu ve açık seçim kriterini içerir. Aday parçalar bu aşamada satın alınmadı. [Kablo listesi](../../engineering/mechatronics/design/wiring.csv) bağlantı yönünü, gerilim alanını ve pin kabul kontrolünü tarif eder. DOT şemaları ve CAD bileşen zarfı üzerinden mekanik ve elektrik ekipleri aynı arayüzü inceleyebilir. Kart şeması, kablo kesitleri ve üretim resimleri bileşen seçimi ve fiziksel tolerans doğrulaması sonrasında hazırlanacak.

| Sıra | Donanım entegrasyon adımı | Kabul kanıtı |
| --- | --- | --- |
| 1 | Gövde, bağlantılar, tekerlek cepleri, kablo rotası, numaralı konnektör ve fiziksel koruyucuları gözden geçir. | Ölçü raporu, yük ankrajı ve serbest dönme, kablo çekme/mesafe kontrolü. |
| 2 | Motor çıkışları ayrıyken akım sınırlı kaynaktan kutuplama, 5 V/24 V raylar, ST-LINK ve şarj kilidini doğrula. | Gerilim ve akım osiloskop kaydı, USB geri besleme kontrolü, inhibit altında SLP düşük. |
| 3 | Güvenlik devresini düşük enerjili fikstürde test et. Tek kanal açılması, EDM ve kontaktör geri bildirimi, brownout, NRST ve yeniden başlatma sırasını kapsa. | K1/K2 düşme, SLP, ray deşarjı ve yeniden hareket engeli ölçümü. |
| 4 | Tekerlek havadayken board ELF yükle, UART ve IWDG, encoder işareti, 2048/tur, 20 kHz ve 100 Hz’i doğrula. | Her iki yön ve pin dalga biçimleri, üretici sınırlarıyla karşılaştırma. MCU reseti sırasında iki EN güvenli. |
| 5 | Düz zeminde düşük hızla ölç. Boş ve sabit yükte üç temas kuvveti, gerçek hız, motor ve yatak sıcaklığı, akım, kablo düşümü ve fren mesafesini kaydet. | Tartı, takometre, osiloskop, akım ve sıcaklık verisi. En kötü yükte tekrar ölçüm. |
| 6 | Akım, termal ve duruş sınırları kapanınca korumalı rampada enerji emişi, tutma ve kalan çalışma süresini ölç. | BMS/rail transient, rampa fren ve tutma kaydı, son güvenlik değerlendirmesi. |

[FMEA](../../engineering/mechatronics/design/fmea.csv) 15 arıza modu içerir. Başlangıçta şiddet, oluşma ve tespit güçlüğü 1–5 uzman tahminiyle puanlandı. RPN bu üç puanın çarpımıdır. Puanlar ölçülmüş olasılık değildir. En yüksek öncelikler karşılanamayan rejenerasyon ve eğimde tutma kaybı (**60**), encoder kaybı (**48**) ve yük kayması/brownout (**45**). Şiddeti 5 olan maddeler RPN’den bağımsız kabul kapısıdır. Bütün satırların fiziksel kanıtı açık.

## Hesap aracını çalıştır ve sonuçları oku

Python 3.11+ standart kütüphanesi hesap için yeterli. Girdileri [design.toml](../../engineering/mechatronics/design.toml) ve [scenarios.toml](../../engineering/mechatronics/scenarios.toml) içinden değiştir. CSV ve JSON çıktılarında her sonuç `model_estimate` olarak işaretlenir. `--scenario` ile tek durum seçebilirsin. Hesap koşuları başarısız tasarım kriterlerini de raporlar. Regresyon testleri beklenen karşı örnekleri denetler.

```bash
python3 engineering/mechatronics/calculator.py --output build/mechatronics/calculations
python3 -m unittest discover -s engineering/mechatronics/tests -v
```

| Senaryo | Tasarım torku / teker | Model sonucu |
| --- | ---: | --- |
| 10 kg düz seyir | 0,48 N·m | 0,50 m/s. Ortalama 36,57 W, **5,04 saat**, üç saat için **5,95 Ah**. |
| 10 kg 5° rampa, sabit hız | 2,15 N·m | Ortalama 64,51 W, **2,86 saat**. Üç saat için **10,50 Ah**. |
| 10 kg 5° rampa ve kalkış | 2,84 N·m | Aktif **108,79 W**, 22,4 V’ta **4,86 A model akımı**. Bu yük noktası görev çevrimine yayılırsa **12,36 Ah** gerekir. |
| 5° aşağı frenleme | 1,88 N·m | Tekerleklerde yaklaşık **−15,68 W** mekanik güç. Enerji sönümleme/hold doğrulaması açık. |
| Birleşik ROS isteği | 0,48 N·m boyuna | 80 RPM’ye orantılı sınırlama. 75 RPM varsayılan yüklü zarf aşıldı. |
| Öne ve yana kaymış 10 kg yük | 1,88 N·m | Arka temas kaybı. Aynı CoM konumunda model üst sınırı **5,84 kg**. |
| Düşük tutunmalı rampa | 2,84 N·m | **47,31 N** talebe karşı **37,95 N** çekiş sınırı. Varsayılan aralıkta uygun yük yok. |

Düz seyir süresi bir görev modeli tahminidir. 10 Ah adayının rampa ağırlıklı üç saat hedefi için yetersiz kalması, kapasite ve kütle seçiminin yeniden birlikte hesaplanmasını gerektirir. 10 kg fiziksel kapasite olarak yayımlanmaz. Yük, güvenlik ve ısıl kabul kanıtları [PROGRESS.md](../../PROGRESS.md#milestone-3a--mechanical--electronic-system-design) altında takip edilir.

### Odometri deneyinde 0,257 m nasıl oluştu?

0,20 m/s komutu 1,500 simülasyon saniyesi boyunca gönderildi. Robot yaklaşık sıfır hızdan başladı. Mevcut ROS kontrolcüsü 0,50 m/s² ile sınırlandırıldığından 0,20 m/s’ye çıkış en az 0,40 s sürer. Bu rampanın alanı 0,040 m, kalan 1,10 s sabit hız bölgesinin alanı 0,220 m eder. Tekrar koşusunda ilk ve son `/odom` damgaları arasındaki 1,490 s pencerenin rampa tahmini 0,258 m, ölçülen odometri 0,25701 m oldu. Komut damgası, kontrol adımında uygulanma anı ve odometri örneği farklı olaylardır. Yaklaşık 1 mm kalan farkın kaynağı doğrudan ölçülmedi. Bu deney Gazebo tekerlek odometrisini gözler. Fiziksel yerdeğiştirme veya 3A tahrik modeli için kabul ölçümü yapılmadı.

Şekilleri üretmek için Matplotlib ve Graphviz kullanılır. OpenSCAD kaynak dosyası doğrudan açılabilir. Aşağıdaki komutlar düzenlenen TOML ve DOT girdilerinden şekilleri tekrar üretir.

```bash
python3 engineering/mechatronics/design/render_layout.py \
  --figure docs/learning/figures/mechatronics/layout.svg \
  --scad engineering/mechatronics/design/layout.scad
for graph in system power wiring; do
  dot -Tsvg "engineering/mechatronics/design/$graph.dot" -o "docs/learning/figures/mechatronics/$graph.svg"
done
```
