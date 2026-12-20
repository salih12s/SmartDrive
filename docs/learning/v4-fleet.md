# SmartDrive V4.0 · Üç robotlu fabrika simülasyonu

V4 aynı sahada üç robotu yönetir. Operatör A, B veya C girişinden X, Y veya Z çıkışına bir taşıma emri verir. Her emir için girişte yeni bir parça üretilir. Bir robot, kendi şarj yuvasından çıkar, parçayı görüntüyle kontrol eder ve uygun parçayı teslim ettikten sonra yuvasına döner. Kontrolden geçemeyen bir parçayı almaz. Bu durumda ayrılmış rotayı boş tamamlar.

![V4 filo paneli](figures/v4/fleet.png)

## Paneli çalıştırma

Ubuntu 24.04 üzerinde Python 3.12, NumPy ve OpenCV kullanılır. Aşağıdaki komutları depo kökünden çalıştır. ROS paketlerini kullanmayan bir bilgisayarda da panel ve toplu test çalışır.

```bash
python3 -m venv build/v4/env
build/v4/env/bin/python -m pip install numpy opencv-python-headless pytest
build/v4/env/bin/python mission-control/fleet/server.py
```

[Mission Control V4](http://127.0.0.1:3009) panelini aç. İlk kullanıma ait örnek akış aşağıdadır.

1. A → Z, C → X ve B → Y için **Kuyruğa ekle** düğmesiyle üç emir oluştur. Ek bir emir için **Yanlış parça** örneğini seç.
2. **Başlat** ile filoyu hareket ettir. Kesikli çizgiler her robotun sıradaki yedi adımını gösterir. Turuncu kare yük işaretidir. Her adım simülasyonda dört saniye, varsayılan olarak duvar saatinde 0,65 saniyedir.
3. **Duraklat** konumları, süreyi ve rezervasyonları dondurur. Ortadaki geçişi kapatmak için o geçişin boş ve rezervasyonsuz olması gerekir. Açık emirlerden yalnızca bekleyenler iptal edilebilir.
4. **Analiz** sekmesinde robot başına hareket, bekleme, enerji ve şarj değerlerini incele. **CSV indir** ile zaman damgalarını ve algılama skorlarını dışa aktar.
5. Ctrl+C ile kapat. Aynı SQLite dosyasıyla yeniden başlatıldığında işler, yük ve rotalar korunur. Hareketin devamı için **Başlat** gerekir.

V4 bağımsız bir yerel Mission Control profilidir. Sunucu yalnızca `127.0.0.1` üzerinde çalışır. Yerel operatör kimlik doğrulaması yoktur. V1–V3 ASP.NET ve PostgreSQL servislerini değiştirmez. Veriler varsayılan olarak `build/v4/fleet.sqlite3` içine yazılır. Ayrı test oturumları için `--db`, farklı port için `--port` kullanılabilir. Panel ROS, motor veya STM32 komutu göndermez.

## V3.1 · RevF1 mekanik modeli

`tools/v4/mechanics.py` depodaki RevF1 USD modelini ve genişletilmiş V2 URDF dosyasını kullanır. Her robota direk, altı döner eklem, takım koordinat sistemi ve iki doğrusal parmak ekler. URDF üzerinden kütleler, ataletler, eklem sınırları, tork sınırları ve çarpışma şekilleri okunur. Robotların tabanları serbesttir. Tahrik tekerlekleri ve kol eklemleri PhysX sürücüleriyle hareket eder.

Mekanik test üç robota 0,18, 0,12 ve 0,07 m/s tepe hızları verir. Hız kademeli artar ve azalır. Robotlar durduktan sonra altı eklemin hedefi değişir ve tutucular kapanır. Ölçüm 240 Hz'de 1.200 fizik adımı sürer. Eklem açıları dünya dönüşümlerinden, parmak açıklığı iki pedin merkezleri arasındaki uzaklıktan hesaplanır. [Mekanik ölçümler](results/v4/mechanics.json) test sırasında alınır.

İlk denemede konumları sıfırdan başlatılan eklemler ve ani hız geçişiyle en hızlı taban 0,528 m yana kaydı. URDF başlangıç duruşunu PhysX eklem durumuna yazan, hız rampası kullanan ve adımı küçülten sürüm tekrar sınandı. Temiz oturumda görülen başlatma farkı için test başlangıcında yeni USD sahnesi açılır. Bu düz sürüş deneyi, tam vardiyadaki bütün kavramaları veya dört tekerleğin sürekli zemin temasını doğrulamaz.

## V3.2 · RGB-D parça kontrolü

`workpiece.py` altı renk sınıfı için sınıf başına 512 sentetik ışık ve gürültü örneğinden ortalama ve kovaryans öğrenir. Kuadratik diskriminant analizi (QDA) renkleri karşılaştırır. Derinlik, üst yüzeyin doluluk oranı, 48 mm kenar, çalışma bölgesi ve kalibrasyon kontrolleri ayrıca uygulanır. Model skoru en az 0,95 olan tek uygun yüzey varsa merkez hesaplanır. Skor saha güvenilirliğinin ölçümü değildir.

Filo testinde sentetik üst kamera kullanılır. Gazebo'da aynı algılayıcı canlı RGB-D akışına bağlanabilir. [V3 kurulumunu](v3-factory.md) tamamla ve yeni dosyanın ROS kurulumuna eklenmesi için `bash tools/v2/run.sh --factory` çalıştır. Ardından iki terminal kullan.

```bash
bash tools/run_acceptance.sh gazebo-v3 services
SMARTDRIVE_VISION=learned bash tools/run_acceptance.sh gazebo-v3 gateway
```

```bash
python3 tools/v3/accept.py gazebo-v3 2
```

Varsayılan V3 davranışı korunur. [Canlı Gazebo testinde](results/v4/gazebo.json) aynı 80 g küp A'dan B'ye ve B'den C'ye sürtünmeli tutucuyla taşındı. Bırakma hataları 0,518 mm ve 0,694 mm oldu. Bu testte komutlar doğrudan Gazebo görev sürecine verildi.

## V3.3–V3.4 · Atama ve trafik

- Filo planlayıcısı 1,25 m aralıklı hücrelerde zaman boyutlu A* kullanır. Alım, teslim, her istasyondaki servis beklemeleri ve dönüş birlikte planlanır. Bir şarj yuvasına yalnızca sahibi girebilir.
- İki hareketin aynı anda birbirine en yakın olduğu nokta hesaplanır. 0,90 m'den yakın merkezler, aynı hücreye varma ve karşılıklı yer değiştirme engellenir. Ayrı denetleyici tüm hareketlerin başını, ortasını ve sonunu kontrol eder. Bu kontrol eksenlere paralel birim adımlar ve duruşlar için geçerlidir.
- Bekleyen işler 120 saniyelik oluşturulma dilimi ve üç öncelik seviyesiyle sıralanır. En yüksek sıradaki gruptan en fazla sekiz iş değerlendirilir. Her boş robot için tam tur adımları ve bekleme cezası hesaplanır. En düşük maliyetli eşleşme seçilir ve sonraki seçimde rezervasyonlar güncellenir. Algoritma küresel en iyi çözüm garantisi vermez.
- V3'ün 48 Wh enerji modeli kullanılır. 12 Wh altındaki robot, kendi yuvasında 180 W ile yeniden şarj olur. Boşta park tüketimi, dönüş ivmesi ve kolun yük altındaki gerçek akımı modellenmez.

## V3.5–V4.0 · Ölçüm ve tekrar

```bash
build/v4/env/bin/python tools/v4/validate.py
build/v4/env/bin/python -m pytest -q mission-control/tests/test_fleet.py
```

[Karşılaştırma](results/v4/fleet.json) 0–9 tohumlarıyla üretilen on sipariş dizisini iki yöntemle çalıştırır. Her dizide 120 doğru ve 6 yanlış parça bulunur. Her iki yöntem de aynı trafik, batarya ve öncelik kurallarını kullanır. İlk yöntemde sıradaki işi ilk uygun robot alır. Süre, bütün robotların son teslimattan sonra yuvalarına dönüşüne kadar ölçülür. Enerji değeri sürüş ve servis tüketimidir.

| On koşunun toplamı | İlk uygun robot | Rota maliyetli atama |
|---|---:|---:|
| Teslimat | 1.200 | 1.200 |
| Reddedilen yanlış parça | 60 | 60 |
| Simülasyon süresi | 57.876 sn | 49.336 sn |
| Yol | 25.765 m | 23.052,5 m |
| Robotların toplam trafik beklemesi | 4.604 sn | 2.712 sn |
| Enerji | 3.123,12 Wh | 2.826,93 Wh |

Bu iş yükünde süre %14,76, modellenen tüketim %9,48 azaldı. On koşunun her birinde toplam süre kısaldı. Sonuçlar aynı düzenin sentetik siparişlerinden elde edilmiştir. Filo testi hücre tabanlıdır. Nav2, lidar veya tekerlek dinamiği bu karşılaştırmanın parçası değildir.

### Isaac Sim'de yeniden üretme

V2 ROS kurulumundan sonra WSL üzerinden Windows masaüstündeki Isaac Sim 6.2 kurulumunu kullan. Ubuntu tarafında sistem Python'u için NumPy ve OpenCV gerekir.

```bash
bash tools/v4/mechanics.sh build/v4/release
```

- `revf1-fleet.usdc` başlangıçtaki üç fiziksel simülasyon modelini içerir.
- `trace.json` `seed=4` koşusunun siparişlerini, her dört saniyedeki robot koordinatlarını, yük durumlarını ve enerji kayıtlarını içerir.
- `factory-replay.usdc` aynı kaydı USD zaman çizelgesinde gösterir. Hareketler ve turuncu yük işareti kayıttan türetilir. Rota tekrarı sırasında dinamik gövdeler devre dışıdır. [Dışa aktarma denetimi](results/v4/replay.json) dosyayı yeniden açıp 3.618 konum ve yük durumunu kontrol eder.

### Tarayıcı kabulü

Edge ve Playwright bağımlılıkları kurulu bir test ortamında yeni bir SQLite dosyası seç. Sunucu çalışırken ikinci terminalde `mission-control/web` dizininden `node tests/fleet_live.mjs` çalıştır. Windows Node için `node.exe` kullan. Test yeni işler oluşturur, duraklatmayı, koridor kapatma ve açmayı, iptali, hatalı parçayı, CSV kaydını ve [mobil görünümü](figures/v4/fleet-mobile.png) kontrol eder.
