# V5.0 · Simülasyon dijital ikizi

[SmartDrive](../../README.md) · [V4 filo planlama](v4-fleet.md)

## İlk çalıştırma

Python 3, NumPy ve OpenCV kurulu bir sistemde proje kökünden çalıştırın.

```bash
tools/v5/run.sh
```

[İkiz ekranında](http://127.0.0.1:3009/twin) deney seçin. **Oynat** ile başlayın veya zaman çubuğunu sürükleyin. Üç kayıt depoya dahildir. Bu mod ROS 2, Isaac Sim, ekran kartı ve robot donanımı gerektirmez. [Filo ekranı](http://127.0.0.1:3009/) önceki vardiyaları aynı SQLite dosyasında tutar.

**Canlı izle** seçili deneyin son ölçümünü okur. İlgili simülasyon çalışmıyorsa ekran veri bekler. **Kayda dön** ile son başarılı kaydı açabilirsiniz. Her deney kendi saatini ve koordinat sistemini kullanır. Filo ekranındaki siparişler ayrı bir planlama simülasyonunda çalışır. İkiz motorlara komut göndermez.

![Gazebo çalışırken LiDAR noktaları, EKF izi ve IMU verisi](figures/v5/live.png)

## Deneyleri yeniden çalıştırma

Ubuntu 24.04 ve ROS 2 Jazzy üzerinde [Gazebo, Nav2 ve MoveIt kurulumunu](v2-manipulation.md) hazırlayın. `transfer` ayrıca WSL, Windows PowerShell ve Windows masaüstündeki Isaac Sim 6.2 bağımsız kurulumunu kullanır. [V4 mekanik deneyi](v4-fleet.md) aynı kurulumla çalışır.

Panel açıkken ikinci terminalde önce `tools/v5/run.sh build` çalıştırın. Bu komut beş ROS paketini `build/v5/install` altına kurar. MoveIt için varsa yerel V2 bağımlılıklarını kullanır. Sonra istediğiniz deneyi başlatın.

| Komut | Kapsam | Çıktı, `build/v5/` altında |
|---|---|---|
| `tools/v5/run.sh test` | Python testleri ve C firmware testleri | `firmware/` |
| `tools/v5/run.sh transfer` | Üç robot ve üç parça, canlı PhysX görünümü | `transfer/transfer.json`, `transfer/physics.json` |
| `tools/v5/run.sh factory` | Gazebo kamerası, MoveIt ve arka arkaya iki teslimat | `pick/result.json`, `pick/trace.csv` |
| `tools/v5/run.sh stm32-pty` | Sanal seri portla sürücü ve motor tanısı | `stm32-pty/report.json` |
| `tools/v5/run.sh gazebo` | Haritalama, Nav2 ve canlı sensör görünümü | `navigation/mapping.json`, `navigation/navigation.json` |
| `tools/v5/run.sh all` | Derleme ve bütün deneyler sırayla | Yukarıdaki tüm çıktılar |

`factory` görüntü tanıma ve taşıma raporu üretir. Paneldeki Gazebo kaynağı `gazebo` komutuyla başlatılan navigasyon deneyidir. Bir profili aynı anda tek süreçte çalıştırın. Deney tekrarlandığında o profilin ham kayıtları yenilenir.

## V4.1 ve V4.4 · Üç robotlu sanal prototip

[Ölçüm raporu](results/v5/transfer.json) · [Kayıt](results/v5/transfer-replay.json)

Tek PhysX sahnesinde üç RevF1 şasisi, tekerlekler, altı eksenli kollar ve iki parmaklı tutucular bulunur. Her araç 48 mm kenarlı, 80 g kütleli serbest bir küpü sürtünmeyle kavrar. Fizik adımı 240 Hz, ölçüm 20 Hz'dir. Son saniyede her robot yükünün simülatörde ölçülen X konumuyla kendi tekerlek hızını düzeltir. Bu kontrol için parçanın gerçek simülasyon konumuna erişim gerekir.

| Ölçüm | AMR-01 | AMR-02 | AMR-03 |
|---|---:|---:|---:|
| Yüklü yol, m | 1,501 | 1,501 | 1,501 |
| Sürüşte en düşük kaldırma, mm | 158,60 | 158,69 | 158,63 |
| Bıraktıktan sonra en yüksek konum hatası, mm | 2,90 | 3,14 | 1,02 |

Sürüşte yük en az 100 mm yukarıda kalmalı, parmak aralığı 42–53 mm olmalı ve parça tutucu merkezinden 25 mm'den fazla uzaklaşmamalıdır. Doğrulama sırasında açık çene ve 10 mm altında üç boyutlu hata aranır. 23,1 saniyelik koşuda şasi merkezleri arasındaki en kısa mesafe 1,997 m oldu. Paralel hatların rotaları kesişmez. V4 koridor rezervasyonları ayrı test edilir.

## V4.2 · RGB-D parça tanıma

[Model ölçümleri](results/v5/training.json) · [Teslimat özeti](results/v5/factory.json)

Derinlik, fiziksel boyut ve istasyon sınırları aday parçaları belirler. İki gizli katmanlı ağ, 6 × 6 RGB kırpımını 108 → 32 → 16 → 6 boyutlarından geçirir. Altı boya sınıfı için ReLU ve softmax kullanılır. Turuncu skoru en az 0,95 olan tek bir aday gerekir. Birden fazla aday varsa robot kavramayı başlatmaz.

Aydınlatma ve gürültü değişimleriyle üretilen 5.400 örnekle eğitilen ağ, aynı üreticiden farklı tohumla alınan 1.800 örnekte %98,72 sınıflandırma doğruluğu verdi. Turuncu kabul eşiğinde bu test kümesinde yanlış kabul ve yanlış ret sayıları sıfırdı. Sonuçlar bu altı renk ve kalibre edilmiş kamera düzeniyle sınırlıdır. Ağırlıkları yeniden üretmek için `OPENBLAS_NUM_THREADS=1 python3 tools/v5/train.py` çalıştırın. Kabul koşulları sağlanırsa komut depodaki `part_mlp.npz` dosyasını günceller.

Gazebo turunda `SMARTDRIVE_VISION=deep` ile A ve B kameralarından alınan iki görüntü doğrulandı. Robot aynı parçayı A → B ve B → C boyunca toplam 10 m taşıdı. Bırakma hataları sırasıyla 1,541 ve 1,589 mm oldu. Geçiş yapan araç için durdu ve D'ye döndü. Tur 176,78 simülasyon saniyesi sürdü. Önceki QDA deneyi için `SMARTDRIVE_VISION=learned` seçeneği korunur.

## V4.3 · Sanal STM32 ve motor testi

[14 kontrolün raporu](results/v5/motors.json)

`ros2_control` STM32 eklentisi her çalıştırmada yeni bir Linux PTY üzerinden Python emülatörüne bağlanır. ROS alanı 88, keşif kapsamı yerel makinedir. İleri ve geri hareket, hız sınırları, enkoder geri bildirimi, bozuk paketler, sıkışma, ters yön, bağlantı kaybı ve tekrar bağlanınca hareketsiz kalma denetlenir. Panel tanı mesajlarındaki hedef ve ölçülen devirleri, PWM değerlerini ve tekerlek odometrisini gösterir.

C denetleyicisi ayrıca 17 masaüstü testinden geçti. STM32C0 için `board` ve `wokwi` profilleri çapraz derlendi. PTY emülatörü protokol ve motor davranışını modeller. ARM ikili dosyası bu testte yürütülmez. Fiziksel sürücü, motor ve sensör doğrulaması yapılmadı.

## V4.5 ve V5.0 · Navigasyon ve canlı veri

[Haritalama](results/v5/mapping.json) · [Navigasyon](results/v5/navigation.json)

RevF1 ile SLAM, harita kaydı, AMCL, EKF, Nav2 ve hareket sınırları denetlendi. Örnek koşuda haritalamada 4, navigasyonda 15 kontrol geçti. Engelle karşılaşınca rota yenilendi. İptal komutundan sonra 0,857 s ve Nav2'ye aktarılan taramaların iki saniye kesilmesinden sonra 0,941 s içinde duruş gözlendi. Panel ham `/scan` konusunu dinler. Test yalnızca Nav2'ye giden akışı kestiğinden ham LiDAR noktaları görünmeye devam edebilir.

`tools/v5/telemetry.py` yaklaşık 5 Hz hızında yerel anlık görüntü ve satır başına bir JSON kayıt yazar. Gazebo görünümünde konum `/odometry/filtered`, açısal hız `/imu/data` üzerinden gelir. Lazer noktaları RevF1 üzerindeki 211 mm ileri ofsetle odometri düzlemine taşınır. Çizim seyreltilmiş örnekler kullanır. Saat geri sarıldığında iz sıfırlanır ve son koşu oynatılır. PhysX kendi anlık görüntülerini doğrudan yazar.

Sunucu her kaynak için `latest.json` dosyasını okur. 1,5 saniyeden eski dosyaları canlı göstermez. ROS kaydı sırasında bir saniyeyi geçen sensör verileri, 2,5 saniyeyi geçen motor tanıları çıkarılır. Yerel `replay.json` yoksa [depodaki kayıtlar](results/v5/) kullanılır. Tarayıcı testini çalıştırmak için `mission-control/web` dizininde bağımlılıkları kurun ve panel açıkken `node tests/twin_live.mjs 3009` çalıştırın. Etkin deney varsa son argüman olarak `transfer`, `gazebo` veya `stm32-pty` ekleyin. Varsayılan tarayıcı Edge, alternatif Playwright kanalı `CHROME_CHANNEL` ile ayarlanır.
