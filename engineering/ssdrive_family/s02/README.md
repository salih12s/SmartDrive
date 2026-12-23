# SSDrive S–02 · RevF2 üzerinde sabit kasa adaptörü

**Ön tasarım, Rev C.** Hedef tek taşıyıcıyla 100 kg brüt yük. İncelenen ticari kasayla 35 kg ürün senaryosunda geometri uygulanabilir görünüyor. Kasanın yük sınırı, araç bağlantısı ve tahrik paketi nedeniyle imalat ve yüklü sürüş onayı açık.

[Üç A3 pafta](SSDrive_S02.pdf) · [Montaj STEP](SSDrive_S02.step) · [Montaj FreeCAD](SSDrive_S02.FCStd) · [Adaptör STEP](S02_Adapter.step) · [Adaptör FreeCAD](S02_Adapter.FCStd) · [Hesap kaydı](results.json) · [CAD ölçüleri](geometry.json)

## Taşıyıcı seçimi

[bekuplast contecline kataloğu, CL6422/5110](https://www.bekuplast.com/fileadmin/user_upload/Downloads/05_contecline_E.pdf#page=2) dış ölçüleri 600 × 400 × 220 mm, iç ölçüleri 565 × 368 × 199 mm, hacmi 40,9 L ve darası 2,19 kg olarak veriyor. [Üretici](https://www.bekuplast.com/en/company/news/intralogistics-series-contecline-expanded) bu serinin çevresi kapalı miniload tabanı için en çok 50 kg yük belirtiyor.

[Aile örneğindeki](../family.json) 35 kg ürün korununca bu kasayla brüt yük 37,19 kg oluyor. 100 kg brüt için aynı kasaya 97,81 kg ürün koymak üreticinin açıkladığı sınırı aşar. Tam hedef için aynı ayak izinde, gerçek destek ve ivme koşullarında 100 kg brütü karşılayan ayrı taşıyıcı gerekli. Ürünlerin tekil ölçüleri, yığılma şekli, tabana bastıkları alan ve bölücüler bilinmiyor. 35 kg için bile parça yerleşimi ve yerel taban dayanımı numuneyle doğrulanmalı.

### 100 kg brüt hedef için ikinci kasa

[BITO XL64221D 43-19031 ürün tablosu](https://shop.bito.com/en-gb/p/european-size-stacking-containers-xl-with-double-base-pv_6155/110867/585384) 600 × 400 × 220 dış, 559 × 359 taban içi ve 186 mm kullanılabilir yüksekliği veriyor. [BITO katalog s. 55](https://www.bito.com/fileadmin/user_upload/BITO_Product_Catalogue_ENG_-_More_than_5000_products_direct_from_the_manufacturer.pdf#page=55) genel EN 13117 yükünü 100 kg, otomatik küçük parça depolama (AKL) yükünü 50 kg olarak ayırıyor. İkisi farklı sehim koşullarına bağlı. Veriler 23 °C, düzgün yayılı yük ve uzun kenar yönündeki elleçleme koşulunda. 300 kg istif değeri taşınacak içerik için kullanılamaz.

[Altı paketli STEP](S02_6pack.step) · [FreeCAD](S02_6pack.FCStd) · [Üçüncü pafta](SSDrive_S02.pdf#page=3)

İçerik bilgisi bulunmadığı için her biri 160 × 165 × 160 mm, ambalajıyla 15 kg altı paket denendi. Dar iç kesitte bir yanda en az 13,5 mm, diğerinde 17 mm ve üstte 26 mm kalıyor. Kasada 90 kg ürün varsa dara, bölücüler ve kilit toplamı en fazla 10 kg olabilir. Kasa darası ölçülmedi. Kutuların noktasal yükü, taban esnemesi, gerçek koniklik ve iç radyüsler, kilit ve yükün hareketi doğrulanmalı. **AKL koşulunda bu örnek sınırı 40 kg aşıyor.** Ana araç CAD'i ilk kasayı gösterir. İkinci dosya ölçülü iç hacim denemesidir.

## Yerleşim ve temas

[S–01](../README.md) ile aynı eksenlerde +X ileri, +Y sol, +Z yukarı. Orijin zeminde dört teker merkezinin izdüşümlerinin ortası. Kasa X boyunca 400, Y boyunca 600 mm. Kasa merkezi X = −165 mm. S–01'in temsili 200 mm yüksekliğindeki kasasının yerine gerçek katalog ölçülerini çevreleyen köşeli bir katı kullanıldı. Bu katının hacminden dara hesaplanmıyor.

- 448 × 648 × 20 mm tek parça adaptörün üstünde 408 × 608 × 14 mm cep var. Taban 6 mm. Altındaki iki Ø18 × 2,5 mm boşaltma, mevcut arka başları 2,5 mm düşey payla geçiyor. Buralarda kalan et 3,5 mm.
- [RevF2](../../revf2/cad.py) tabla üstü 347 mm, kaymaz yüzey 349 mm, 15 çıkıntı 350,2 mm. CAD'de adaptör 15 çıkıntıya ve kasa zarfı cep tabanına temas ediyor. 154 katıda hacim çakışması bulunmadı. Adaptör arkada çıkıntıların sonundan 46 mm, yanlarda yaklaşık 38,5 mm taşar. Çevresel yük nedeniyle arka iki inceltilmiş bölge ve konsol sehimleri ayrıca incelenmeli.
- Kasanın kalıplı tabanının gerçek basma izi, alt çıkıntıları ve 14 mm yükseklikteki kesiti katalogda ölçülendirilmemiş. Numunede alt kontur ve koniklik ölçülmeli. Yüklü durumda temas filmiyle basma izi ve tabla esnemesi kontrol edilmeli. Cep konumlandırır. Yukarı kalkmayı önleyecek mandal, kasa varlık algısı ve kilit geri bildirimi henüz modellenmedi. Kilit ve taşan ürünler tarama alanına girmemeli.

### Yerleştirme ve tarama payı

[LiDAR modeli](../../../src/smartdrive_description/urdf/components/revf_sensors.xacro) için tarama merkezi (365, 0, 385) mm ve sınır ±135°. Adaptör üstü taramadan 14,8 mm aşağıda. Kasa tepesi 576,2 mm. En yakın köşe açısı atan2(300, −330) = 137,726°. Kasa merkezindeki kaçıklık ve dönmenin her işaret kombinasyonunda dört köşe test edildi. Cep payı köşenin yuvarlatılmış dikdörtgene en kısa işaretli mesafesidir.

| X ve Y kaçıklığı | Dönme | En küçük cep payı | Tarama payı |
|---|---:|---:|---:|
| 0 | 0° | 4,000 mm | 2,726° |
| ±2 mm | ±0,2° | 0,688 mm | 2,338° |
| ±3 mm | ±0,2° | −0,654 mm | 2,156° |

İlk R6 köşede ikinci durumda 0,029 mm girişim görüldü. R4 ile ikinci durum geçiyor, üçüncü durumda kasa sıkışabilir. Bu tarama örneklemesi kasa ölçü toleransı, sıcaklık, sensör eğimi, montaj ve şasi esnemesini içermiyor. S–01'deki optik yerleştirme payı cebe giriş toleransı olarak kullanılamaz.

## Yük ve bağlantı yolu

[URDF](../../../src/smartdrive_description/urdf/smartdrive_revf2.urdf.xacro) tahmini kütleleri 48 kg gövde ve 4 × 1,2 kg teker. Gövde merkezi (−25, 0, 150) mm. Sabit adaptör için 2700 kg/m³ varsayımı ve 2.312.951,55 mm³ işlenmiş hacim 6,245 kg verir. Bağlantı ve mandal kütleleri eksik. Ürün ve kasa merkezinin yerden 466,2 mm olduğu varsayıldı.

| Durum | Toplam kg | Ön aks N | Arka aks N | En yüklü teker N |
|---|---:|---:|---:|---:|
| Adaptörlü, kasasız | 59,045 | 249,02 | 330,01 | 165,01 |
| 35 kg merkezli ürün, duruş | 96,235 | 319,94 | 623,81 | 311,90 |
| 35 kg kaçık ürün, kalkış | 96,235 | 218,82 | 724,92 | 393,08 |
| Alternatif 100 kg brüt taşıyıcı, duruş | 159,045 | 439,71 | 1.119,99 | 560,00 |

Kaçık ürün örneğinde merkeze göre −80 mm X ve +80 mm Y, ivme (+1, −0,5) m/s². Düz zemin, rijit gövde ve eşit doğrusal teker yayları kabulüyle `u = (x − z·ax/g)/540`, `v = (y − z·ay/g)/670`. Burada x, y ve z toplam kütle merkezidir. Ön ve arka akslar `mg(½ ± u)`, tekil tekerler `mg(¼ ± u/2 ± v/2)`. Artı işaretler ön ve sol yönüne karşılık gelir. Eşik, darbe, eğim ve üç teker teması bu hesabın dışında. Aks yükleri ve denge gerçek tartım ve dinamik deney gerektirir.

### Donanım uyumu

- **Bağlama.** Dört aday eksen araçta X = −379 ve +49, Y = ±140 mm. Ø6,6 geçiş ve Ø13 × 7,5 mm silindirik baş yuvası var. [Accu DIN 912 M6 örneğinde](https://www.accu.co.uk/vented-socket-cap-head-screws/275730-SSCV-M6-10-A2) azami Ø10,22 × 6 baş için radyal pay 1,39 mm, üst pay 1,5 mm. Örneğin 10 mm boyu adaptördeki 12,5 mm sıkma kalınlığına bile yetmiyor. Bu ürün sadece baş ölçüsü referansı.
- **Şasi.** RevF2'de karşı delik bulunmuyor. Kaymaz katmanı yerel olarak boşaltıp 3,2 mm nominal metal ara burç ve 5 mm tabla altında şasiye bağlı karşı plaka öngörülüyor. Burç ve tabla dahil ilk sıkma boyu 20,7 mm. Gövde CAD'i dolu dış zarf. İç kablo, batarya, takım erişimi, karşı plaka, diş tutma boyu, ön yük ve yorulma doğrulanmadan tabla delinmemeli.
- **Tahrik.** [Blickle GEVN 160/25H7](https://www.blickle.com/wheels-castors/standard-range/drive-wheels/drive-wheels) Ø160 × 50, 60 mm göbek, 8 JS9 kama kanalı ve 4 km/saatte 300 kg katalog kapasitesine sahip. RevF2'nin Ø160 × 35 teker cebi eksen boyunca 368 − 306 = 62 mm. Mevcut 7 mm dış kapağı göbek sonuna eklemek 5 mm taşma yaratır. Merkezlenmiş 60 mm göbek içte 305 mm'ye iner ve 306 mm sınırını 1 mm aşar. Kesin göbek ofseti, mil tutucusu, yatak, redüktör ve fren paketi çözülmeden bu teker doğrudan takılamaz. CAD'deki Ø28 × 11,5 yatak temsili kapasite kanıtı sağlamaz.

## Tekrarlama

Bu dizinden ilk komut Windows FreeCAD 1.1 ve WSL ile montajı yeniden üretir. STEP dışa aktarımında her dosya tekrar açılır ve katı sayısı kontrol edilir. Kayıtlı CAD ölçüleriyle sonraki iki komut bağımsız çalışır. Hesap Python 3 standart kütüphanesini, PDF Matplotlib'i kullanır.

```bash
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/assembly.py")"
python3 study.py
python3 drawings.py
```

[Ölçü girdileri](spec.py) · [Montaj](assembly.py) · [Hesap ve sınır kontrolleri](study.py) · [Ölçülendirme](drawings.py)
