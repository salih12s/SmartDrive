# SSDrive M-02 · Yüklü sürüş ve kaldırma deneyi

[Ürün ailesi ve M-01 CAD](../README.md) · [Varsayımlar](assumptions.json) · [Gazebo sonuçları](results.json) · [Boyutlandırma hesabı](model.py)

**500 kg brüt yükle düz zeminde** taşıyıcıyı kaldırdık, 6 m ilerledik, durduk ve taşıyıcıyı zemine bıraktık. 40 kg boş dönüşü ayrı bir dünyada ters yönde çalıştırdık. Ana bulgu yükün yerleşimiyle ilgili. Ürün merkezini 80 mm öne ve 40 mm sola kaydırınca en yüksek teker yükü 1.628 N’dan 2.180 N’a çıktı. Teker ve yatak karşılaştırmasında merkezden kaçık yükü de hesaba katacağız.

## Gazebo Harmonic 8.15.0 sonuçları

| Brüt yük ve düzen | En az ayak açıklığı | En yüksek teker torku | Teker yükü aralığı | Yavaşlama mesafesi | Tahmini enerji |
|---|---:|---:|---:|---:|---:|
| 40 kg, boş taşıyıcı | 29,80 mm | 1,55 N·m | 373–409 N | 381 mm | 0,395 Wh |
| 250 kg, ortalı | 28,77 mm | 3,56 N·m | 844–964 N | 411 mm | 0,534 Wh |
| 440 kg, ortalı | 27,84 mm | 5,38 N·m | 1.270–1.468 N | 439 mm | 0,657 Wh |
| 500 kg, ortalı | 27,55 mm | 5,95 N·m | 1.405–1.628 N | 448 mm | 0,695 Wh |
| 500 kg, kaçık | 27,55 mm | 5,95 N·m | 878–2.180 N | 448 mm | 0,695 Wh |
| 500 kg, yüksek | 27,55 mm | 5,95 N·m | 1.375–1.657 N | 448 mm | 0,695 Wh |
| 40 kg, boş dönüş | 29,80 mm | 1,55 N·m | 378–405 N | 381 mm | 0,395 Wh |

Yedi koşu da aynı düz zemini, 0,50 m/s hız ve 0,35 m/s² ivme referansını kullanır. Taşıyıcı 40 kg. Kalan kütle taşıyıcıya rijit bağlı 600 × 480 mm tabanlı üründür. Ürün yüksekliği normalde 500 mm, yüksek senaryoda 900 mm. Kaçık senaryoda yalnızca ürünün yeri değişir. 520 kg için dünya üretilmez.

- Her koşu robot taşıyıcının altına hizalanmışken başlar. Taşıyıcı ve araç ayrı fizik modelleridir. Aralarında kısıtlayıcı eklem yoktur. M-01 kirişleri yerine düz bir temas yüzeyi ve dört ayak kullanıldı. Rev B’de [kütle ve atalet hesabı](../m04/mass.py) parçaların merkezlerini ve paralel eksen teoremini kullanır. Kütle dağılımı ve ürünün homojenliği varsayımdır.
- [Deney yazılımı](fixture.cc) her 1 ms’de dört teker eklemine tork, tek düşey ekleme kuvvet uygular. Konumu ve hızı Gazebo hesaplar. Sürtünme katsayısı 0,60 ve yuvarlanma direnci katsayısı 0,02 varsayıldı. Yuvarlanma direnci şasiye uygulanan yatay kuvvetle temsil edilir. Teker yükleri eklem tepkisinin düşey bileşenine teker ağırlığı eklenerek tahmin edilir.
- Yavaşlama mesafesi, hız referansının azalmaya başlamasından indirme öncesindeki beklemeye kadar ölçülür. Bu deney programlı duruşu kapsar. Acil duruş ve engel algılama gecikmesi denenmedi. Dönüş ve eğim M-03 kapsamında incelendi.
- Düz zeminde taşıyıcının araç merkezine göre yatay kayması ve son yerleştirme hatası 0,01 mm altında kaldı. İdeal giriş, düzgün yüzey ve simetrik tahrik bu sonucu etkiler. Saha hassasiyeti ölçülmedi.

## Tahrik ve kaldırma için ilk hesap

**Araç kütlesi** gövde 92 kg, dört teker toplam 8 kg ve hareketli tabla 20 kg olmak üzere 120 kg varsayıldı. Brüt 500 kg ile toplam 620 kg olur. Aktarma ve batarya kütlesi gövde bütçesinde. Paketleme, mekanik dayanım ve parça seçimi açık.

**Tahrik** için teker başına bir motor, 40:1 redüktör ve %85 dişli verimi varsayıldı. Ø140 mm teker 0,50 m/s hızda 68,21 dev/dk, motor 2.728 dev/dk gerektirir. Düz zemin hesabında yuvarlanma direnci ve ivme kuvvetine dört dolu silindir tekerin dönme ataleti dahil. 500 kg’da hesaplanan 5,95 N·m ile Gazebo'daki tepe tork uyuştu. Her iki hesap da aynı direnç ve kütle varsayımlarını kullanıyor.

| Teker başına karşılaştırma | Tork |
|---|---:|
| Düz zeminde 1,5 katsayıyla hesaplanan ihtiyaç | 8,93 N·m |
| 5° çıkışta aynı ivme ve 1,5 katsayıyla hesaplanan ihtiyaç | 22,82 N·m |
| 3.000 dev/dk, 200 W motor için varsayılan çıkış | 21,65 N·m |
| 3.000 dev/dk, 250 W motor için varsayılan çıkış | 27,06 N·m |

5° analitik hesap [M-03](../M03-M08.md) ile karşılaştırıldı. 200 W seçeneği bu koşulda hedeflenen payı karşılamıyor. Deneyde 250 W seçeneğinin tork sınırını kullandık. Motorların anma torkunu istenen devre kadar verebildiği varsayıldı. Gerçek tork-devir eğrisi, redüktör çıkış sınırı, ısıl davranış ve tutunma ölçülmeli.

**Kaldırma** için tek eşdeğer vidalı mil, 5 mm/dev ilerleme, 10:1 redüktör, %70 vida verimi ve 400 W motor varsayıldı. 20 mm/s referans için 2.400 dev/dk gerekir. 520 kg hareketli kütlede (500 kg brüt + 20 kg tabla) statik ihtiyaç 5.099 N, 1,5 katsayıyla 7.649 N, varsayılan kuvvet sınırı 9.520 N. Ortalı koşuda tepe komut 5.441 N oldu. Düşey eklemin oransal kazancı 2.000.000 N/m. Yalnızca tablanın kendi ağırlığı telafi edildiği için ek 500 kg yükte konum hatası yaklaşık 2,45 mm. M-01’in 30 mm nominal açıklığı bu nedenle 27,55 mm’ye düşüyor. Şasi sehimi modellenmedi. Vida, yük tutma, kılavuzlar ve kaçık yükte oluşan moment ayrıca incelenmeli.

**Batarya** için [Rev B yerleşimine](../review.md) göre 51,2 V × 32 Ah ve %80 kullanılabilir enerji ile 1.311 Wh varsayıldı. [Enerji hesabı](evaluate.py) pozitif mekanik işi, dişli ve vida kayıplarını, %80 motor ve sürücü verimini ve 50 W yardımcı yükü içeriyor. 500 kg gidiş ile boş dönüşün toplamı yaklaşık **1,09 Wh**. İki koşu toplam 43,36 simülasyon saniyesi sürer. Yük tutma akımı, istasyon beklemesi, yaklaşma, dönüş, rejenerasyon, gerilim düşümü ve sıcaklık etkileri dışarıda kaldı. Bu sonuçla vardiya süresi veya paket akım sınırı belirlenemez.

## Tekrar çalıştırma

Ubuntu 24.04 ve ROS 2 Jazzy ortamında Gazebo Sim 8 geliştirme dosyaları, C++17 derleyicisi, pkg-config, nlohmann-json3-dev, Python 3 ve NumPy kullanıldı. Depo kökünden çalıştır.

```bash
source /opt/ros/jazzy/setup.bash
engineering/ssdrive_family/m02/run.sh
python3 -m pytest -q tests/engineering
```

Betik Gazebo’yu ayrı bir simülasyon bölümünde başsız çalıştırır. ROS düğümüne veya fiziksel sürücüye komut göndermez. Her koşunun `world.sdf`, `control.json` ve `trace.csv` dosyaları `build/ssdrive_family/m02/<koşu>/` dizininde oluşur. Yeni özet `build/ssdrive_family/m02/results.json` dosyasına yazılır. Buradaki [kayıt](results.json) karşılaştırma için saklanır.

[Kontroller](evaluate.py) zaman dizisini, referans yolu, kaldırmayı, sürüşte ayak açıklığını, teker tepkilerini, kuvvet ve tork dengesini, duruşu ve bırakmayı denetler. Eşikler simülasyon regresyonlarını saptamak içindir. Fiziksel kapasite ve güvenlik doğrulaması açık.
