# SSDrive M-09 · Tahrik, kaldırma ve taşıyıcı

**500 kg brüt hedef, yeni istasyon gerektiren ön tasarım.** [M-04](../review.md) alçak istasyon seçeneği ayrı duruyor. M-09'un istasyon kotu, tekerleri, kütlesi ve aksları değişti. Önceki simülasyon ve fren sonuçları bu araçta kullanılamaz.

[Üç A3 pafta](SSDrive_M09.pdf) · [K01 kaldırma paftası](lift/K01.pdf) · [Montaj STEP](SSDrive_M09.step) · [FreeCAD](SSDrive_M09.FCStd) · [Tahrik plakası STEP](M09-02.step) · [Plaka DXF](M09-02.dxf) · [Hesap](results.json) · [Geometri](assembly.json)

| Alt şasi, korumalar ve terminal hacimleri gizli | Birleşik araç, taşıyıcı gizli |
|---|---|
| ![Motor, hücre ve şasi yerleşimi](../M09-base.jpg) | ![Kriko, kılavuzlar ve tabla](../M09.jpg) |

## 01 · Ürün karşılaştırması

[M-04 taramasında](../m04/review.json) tek teker tepe kuvveti 2.558 N. İlk dönüşte ölçülen çevresel kuvvet değişmez kabul edilirse Ø160 için 1,5 katsayılı moment 25,357 × 80 / 70 = 28,98 Nm. Bu yalnız ilk eleme için bir dönüşüm.

| Aday | Katalog ve uyum kararı |
|---|---|
| [Bonfiglioli BlueRoll TQW 060, s. 14](https://www.bonfiglioli.com/_default_upload_bucket/BR_CAT_AGV_STD_ENG_R00_1_3.pdf#page=14) | Ø160, i = 40, 30 Nm. Radyal sınır 2.300 N olduğu için eski yük durumunda elendi. |
| [Kinco iSMK80D-100, GW11A160M1](https://www.kincoautomation.com/product/robot/285) | Ø160, radyal 6.000 N. 33,9 Nm değeri 10 dakikada %60 S3 içindir. S1 için %70 ile 23,73 Nm kalır. Sürekli momentle yapılan ön elemede 28,98 Nm'yi karşılamıyor. Gerçek görev çevrimi ve fren ayrıca değerlendirilmeli. |
| [Bonfiglioli TQW 070, s. 15](https://www.bonfiglioli.com/_default_upload_bucket/BR_CAT_AGV_STD_ENG_R00_1_3.pdf#page=15) | Ø200 × 60, i = 40. Anma 60 Nm, giriş 4.000 dev/dk, radyal 4.100 N, devrilme momenti 281 Nm. Son iki değer 100 dev/dk çıkış ve 20.000 saat referansında. M-09 yerleşimi bunun üzerinden çalışıldı. |
| [BlueRoll BMD 65, s. 17](https://www.bonfiglioli.com/_default_upload_bucket/BR_CAT_AGV_STD_ENG_R00_1_3.pdf#page=17) | 48 V DC bara serisinde 1,70 Nm durma, 1,60 Nm anma, 3.000 dev/dk, 500 W, 12,8 A RMS sargı akımı. [BMD ölçü tablosu, s. 25](https://www.bonfiglioli.com/_default_upload_bucket/BR_CAT_BMD_STD_ENG_R04_1_.pdf#page=25) üzerinden frenli RES2/SEN için 166 mm boy ayrıldı. Düşük gerilimli tam sipariş kodu, adaptör, resolver ve frenin birlikte sunulduğu teyit edilmedi. |

Dört motor için toplam 2 kW mekanik anma gücü, %80 motor ve sürücü verimi ve 50 W yardımcı yük varsayımında seyir barası 2.550 W, 51,2 V'ta 49,8 A eder. Kaldırma, tepe akımı ve rejenerasyon hariç. M-05'teki sürücü ve sigorta seçimleri aktarılamaz. Hücreler M-04'ten boyut referansıdır. Sıkıştırma, izolasyon, şarj sonu gerilimi, BMS, fren enerjisi, soğutma, kablo ve erişim doğrulanmalı.

## 02 · Ölçü zinciri ve montaj

- +X ileri, +Y sol, Z zeminden. 1.020 × 450 mm alt gövde. Dört tekerin (X, Y) merkezleri (+280, +190), (+390, −190), (−390, +190), (−280, −190). Her yanda aks arası 670. Yükleme modeli bu paralelkenarı kullanır.
- Solda teker Y160…220 ve flanş dış yüzü Y148. Maksimum 154 mm redüktör boyu ile motor yüzü Y53,5, motor arkası Y−112,5. Aynı eksende iki paket için en eksikliği 225 mm. 110 mm boyuna şaşırtma ile gövdeler ayrılıyor. Sağ tarafın enine ölçüleri aynalı. Servo ve fişler sadeleştirilmiş hacimler. Üretici CAD'i ve kablo bükümü gerekli.
- [M09-02](M09-02.FCStd) plaka 140 × 190 × 8. Ø94 h9 gövde için önerilen Ø94 H7 merkezleme. Ø108 dairede 22,5° başlangıçlı 8 × Ø6,6 flanş geçişine karşılık M6 diş öngörüldü. DXF ve STEP'te diş çekirdekleri Ø5. Gövdenin diğer sekiz M6 deliği kullanılmıyor. Göbek çıkışındaki Ø50 bağlantı ayrıdır. Diş tutma boyu, pilotun sabit yüzeyi, delik toleransları, kafa ve anahtar erişimi açık.
- Profil bağlantısı iki Ø9 geçiş, 92 mm aks arası. Dışta dönen lastik ile plaka arası 4, korumayla 3 mm. 40 × 40 × 3 profilin yerel ezilmesi, burç, plaka eğilmesi, yorulma, ön yük ve kaynak hesabı açık. Süspansiyon yok. Teker uyumluluğu ve zemin bozukluğu tartımla ölçülmeli.
- [K01 seçimi ve alternatifleri](lift/README.md) üst yüzeyi Z220 olan şasiye oturuyor. 800 × 600 taşıyıcıda dört 40 × 40 × 3 ayak ve 40 × 30 × 3 yatay profiller var. Profillerin CAD hacmi 7.850 kg/m³ ile 26,724 kg eder. 40 kg dara bütçesinde bağlantı, ayak altlığı ve kaplama için 13,276 kg kalıyor. Dokuz enine kaydın yedisi kaymaz yüzeye temas ediyor. Ayak altlığı, yük sabitleme ve üst yüzeyde noktasal yükler henüz modellenmedi.
- M-04'ün Z250 alt açıklığı yerine Z559 gerekiyor. Tabla Z534…589. Girişte 25 mm, kaldırılmış ayakta 30 mm boşluk var. 520 mm geçitte 15 mm merkez hatasıyla tek taraflı pay (520 − 450 cos θ − 1.020 sin θ)/2 − 15. 2° için 2,34 mm, 1° için 11,13 mm. Toleranslar hariç. 30 mm çevre payıyla araç dönüş çapı 1.174,85 mm. Nominal V8 dairesi için kalan yaklaşık 5 mm çap farkı saha uygunluğunu göstermiyor.

## 03 · Yük ve aktarma hesabı

[Hesap betiği](drive.py) 180 kg sabit bölümün merkezini Z180, 40 kg hareketli bölümün merkezini tabla üstünden 35 mm aşağıda varsayıyor. Dört plaka, motor, teker ve redüktörün tahmini toplamı 51,67 kg. Katalog motor ağırlığı fren hariç. Sabit bütçenin kalanı tartılmadı. Taşıyıcı için 12 kg ayak grubu ve 28 kg üst grup, ürün için 460 kg ve 900 mm yükseklik varsayıldı. Tam kaldırmada toplam 720 kg, birleşik ağırlık merkezi Z787,4.

Dört eş düşey rijitlik ve düzlemsel destek varsayımında zemin bileşkesinin koordinatları cx = x − z(ax + g sin θ)/(g cos θ) ve cy = y − z ay/(g cos θ). v = cy/190, u = (cx + 55v)/335. Her tekerde N = mg cos θ × (1 ± u ± v)/4. İşaretler tekerin X ve Y işaretleri. Kod her satırda düşey kuvvet ve iki moment dengesini sınar.

| Yük merkezi sınırları | 108 durumdaki en yüksek teker | 1,5 × tepe | 4.100 N'a göre |
|---|---:|---:|---:|
| ±80 / ±40 mm | 2.899 N | 4.348 N | 248 N fazla |
| ±40 / ±20 mm | 2.627 N | 3.940 N | 160 N pay |

Her taramada boyuna eğim −5/0/+5°, boyuna ivme −0,35/0/+0,35 ve yanal ivme −0,10/0/+0,10 m/s². 1,5 katsayısı ön inceleme varsayımı. **İlk senaryo için seçim açık.** İkinci senaryo merkezlemeli fikstürün etkisini gösterir. Fikstür kütlesi 500 kg brüt yükün içinde kalmalı. Yanal sürükleme, tutunma, birleşik yük, darbeler, aşınma ve sıcaklık ayrıca doğrulanmalı.

Teker, motor ve redüktörün çıkışa indirgenmiş toplam ataleti teker başına (258,9 + (0,4 + 0,81) × 40²) × 10⁻⁴ kg·m². Fren ataleti hariç. Yuvarlanma 0,02, 5° yokuş, 0,35 m/s² ivme, eş paylaşım ve 1,5 çarpanıyla 38,95 Nm/teker gerekir. %85 verimle 1,60 × 40 × 0,85 = 54,4 Nm tahmini. 0,5 m/s hızda motor 1.910 dev/dk. Dört teker eşit paylaşıyorsa 5° duruşta katsayısız 15,38 Nm/teker gerekir. Bu değer fren seçimi için yeterli değildir. Kayıp enerji, tek arıza, mekanik düşme önleme, statik tutma ve duruş deneyleri açık.

## Yeniden üretim

Bu dizinde WSL, FreeCAD 1.1 ve Matplotlib kullanılır. [K01](lift/README.md) hesapları ayrıca üretilebilir.

```bash
python3 drive.py
python3 drawings.py
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/assembly.py")"
```

[Montaj betiği](assembly.py) 0, 25, 27,5 ve 55 mm konumlarında katı geçerliliği, 0,001 mm³ üzeri hacim kesişimleri, temas sayısı ve boşluğu kontrol eder. STEP'i tekrar açıp katı sayısını sınar. Sipariş öncesinde gerçek parça modelleri, mukavemet, tolerans zinciri, servis erişimi ve tüm strokta hareket doğrulaması gerekir.
