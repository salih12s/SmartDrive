# V6.0 · Üretim merkezi

[SmartDrive](../../README.md) · [V5 dijital ikiz](v5-twin.md) · [Vardiya raporu](results/v6/shift.json)

## İlk çalıştırma

Proje kökünde Python 3, NumPy ve OpenCV ile çalıştırın. Bu ekran için ROS 2, GPU veya fiziksel donanım gerekmez.

```bash
tools/v6/run.sh
```

[Üretim merkezini açın](http://127.0.0.1:3009/production). **Başlat** ile üç hatta ikişer adetlik örnek siparişler işleme alınır. Her adım fabrikada dört saniyedir. Varsayılan hızda bilgisayarda 0,65 saniyede bir adım ilerler. Simülasyon saati 19.56'da başlar ve 20.00'de gece vardiyasına geçer.

- **Yeni sipariş** bölümünden hat, adet ve öncelik seçin. Siparişler çalışma sırasında da eklenebilir. İlk parça hatalı seçilirse kamera modeli o parçayı reddeder. Sistem siparişi tamamlamak için yeni hammadde ayırır.
- **Otomatik sipariş** açıkken ilk sipariş bir adım sonra oluşturulur. Yeni sipariş aralığı gündüz 80, gece 128 simülasyon saniyesidir. Gündüz vardiyası 08.00 ile 20.00 arasındadır.
- **Arıza ver** makineyi ve bandı durdurur. Robotlara bu hat için yeni işler atanmaz. Önceden yola çıkanlar yüklerini ayrılmış tampon alanına bırakır. **Onar** işlemi kaldığı yerden sürdürür.
- **Otomatik lojistik** açıkken serbest stok ikiye düştüğünde ikmal planlanır. Raf 32 saniye sonra doldurulur. Ürünler 60 saniyelik aralıklarla sevk edilir. Otomatiği kapatırsanız **Stok ekle** ve **Sevk et** komutlarını kullanın. Dolu çıkış rafı sırasıyla bandı, tamponu ve yeni taşıma emirlerini bekletir.

**Duraklat** zamanı dondurur. Siparişler bitse de vardiya saati ilerler. Sunucu yeniden açıldığında son durum duraklatılmış olarak yüklenir. Üretim ve eski filo alıştırmaları aynı SQLite dosyasında ayrı kayıtlardır. Yeni bir deney için mevcut veriyi silmeden ayrı dosya ve port seçebilirsiniz.

```bash
tools/v6/run.sh --db build/v6/deney.sqlite3 --port 3010 --interval 0.25
```

## Stok ve taşıma

| Kaynak rafı | Ürün hattı | Makine işlem süresi |
|---|---|---:|
| A | X | 16 sn |
| B | Y | 24 sn |
| C | Z | 20 sn |

Her hattın sekiz hammadde yeri, iki tampon yeri, üç bant konumu ve dört ürün yeri vardır. Sipariş birimleri için taşıma emri açıldığında bir hammadde ve bir tampon yeri ayrılır. **Hammadde** serbest stoku gösterir. **Süreçte** ayrılmış, yolda olan, tampondaki ve banttaki parçaları içerir. **Üretilen** ürün rafına ulaşmış parçaların toplamıdır. **Sevk edilen** bu toplamın rafı terk eden kısmıdır.

Her adım sonunda malzeme ve sipariş miktarları ayrı ayrı kontrol edilir. Başlangıç stoğu ve ikmallerin toplamı, serbest stok, süreçteki parçalar, retler, ürün rafı ve sevkiyat toplamına eşit olmalıdır. Bir parça kimliği aynı anda iki bant konumunda bulunamaz.

## Saha modelinin sınırları

Üç robot, bir forklift ve bir yaya aynı zaman çizelgesinde hareket eder. Forklift ve yaya belirlenmiş iki geçişi periyodik olarak kullanır. Robotlar bu hareketleri önceden bilerek rota ayırır. Lojistik ikmali ve sevkiyat zamanlanmış stok işlemleridir. Forkliftin görevi geçiş trafiği oluşturmaktır. Çizimler şematiktir. Makine süreleri, kapasiteler ve vardiya talebi örnek senaryo değerleridir.

Bu ekran ayrık olay simülasyonu kullanır. Isaac Sim ve Gazebo deneyleri [V5 ekranından](http://127.0.0.1:3009/twin) izlenebilir. V6 ekranı bu ortamlara veya fiziksel bir robota komut göndermez.

## Doğrulama

```bash
tools/v6/run.sh test
```

Komut pytest ile testleri çalıştırır ve `build/v6/shift.json` oluşturur. Yalnız vardiya raporu için `python3 tools/v6/shift.py` yeterlidir. Senaryoda sekiz saat boyunca otomatik sipariş oluşturulur. Her saat ilk parçası hatalı bir sipariş gelir. Y hattı 180, Z hattı 120 saniye durur. Sekiz saatin ardından yeni sipariş alımı kapatılır ve son teslimatlara kadar geçen ek süre ayrıca ölçülür.

| Örnek koşu | Sonuç |
|---|---:|
| Sipariş / talep | 238 / 370 adet |
| Sekizinci saat sonunda üretilen / sevk edilen | 368 / 367 adet |
| Son üç ürünün sevk edilmesi için ek süre | 124 sn |
| Hatalı parça | 8 adet |
| Robotların toplam yolu | 6.410 m |
| Taşıma sırasında en yakın robot merkezleri | 1,25 m |
| Robot ile geçiş trafiği arasındaki en küçük merkez mesafesi | 1,25 m |

Tarayıcı testi için boş bir deneme veritabanıyla sunucuyu `--port 3012 --interval 0.12` seçenekleriyle açın. Playwright bağımlılıkları kuruluysa `mission-control/web` altında `node tests/production_live.mjs 3012` çalıştırın. Test Edge kullanır. Farklı tarayıcı kanalı için `CHROME_CHANNEL` ayarlanabilir.
