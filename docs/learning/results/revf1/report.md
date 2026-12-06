# RevF1 Gazebo doğrulama raporu

Bu rapor `feature/revf1-integration` dalındaki RevF1 sayısal ikizine aittir. Milestone 4 referansı `801fc41` commit'idir. Tüm PASS sonuçları **yerel Gazebo Harmonic / ROS 2 Jazzy simülasyonunda** ölçüldü; fiziksel robot testi yapılmadı.

## Test koşuları

| Koşu | Sonuç | Kanıt |
|---|---|---|
| STEP ölçüm ve URDF | 652 × 555 × 419 mm, 520 mm iz, Ø160/Ø50 doğrulandı; `check_urdf` geçti | [parça ölçüleri](../../../../engineering/revf1/measurements/parts.json), [kütle modeli](../../../../engineering/revf1/measurements/mass_model.json) |
| İleri, geri, yerinde dönüş, EKF, dört zemin teması | 5/5 PASS | [drive.json](drive.json) |
| 270° LiDAR, 69° kamera, IMU | PASS; kamera 640 × 400, LiDAR 1081 örnek | [sensors.json](sensors.json) |
| SLAM ve harita kaydı | 4/4 PASS; 1628 dolu, 22338 boş hücre; 0,05 m çözünürlük | [mapping.json](mapping.json), [factory.yaml](factory.yaml), [factory.pgm](factory.pgm) |
| AMCL, Nav2 hedef, engel, iptal, sensör kesintisi, TF ve çarpışma | 15/15 PASS, son başlatma sıralamasıyla gerçek Gazebo koşusu | [navigation.json](navigation.json) |
| Isaac Sim'e aktarım dosyası | URDF/OBJ/manifest üretildi, `check_urdf` geçti; Isaac uygulamasında içe aktarma **çalıştırılmadı** | `python3 tools/revf1/prepare_isaac.py build/revf1/isaac` |
| Eski model uyumluluğu | `robot_variant` belirtilmeden eski Gazebo modeli açıldı; AMCL ve Nav2 yaşam döngüleri etkinleşti | `build/navigation/legacy-boot.log` (yerel, Git dışında) |

Temel sürüş koşusunda 0,25 m/s ileri komutla **0,414 m** gidildi, ters komut sonunda ilk konuma uzaklık **0,096 m**, yerinde dönüş **1,155 rad** ve dönüş sırasındaki kayma **0,070 m** ölçüldü. Son EKF konum hatası **0,101 m**, yön hatası **0,0055 rad** idi. Sol, sağ, ön ve arka tekerlek temas mesajlarının her birinde `ground_plane` çarpışması görüldü.

Son Nav2 koşusunda olağan hedef hatası **0,176 m / 0,193 rad**, yeniden planlanan hedef hatası **0,207 m / 0,222 rad** oldu. Eklenen engel global costmap'te 100 maliyetle işaretlendi, yeni yol engelden **0,704 m** uzaklaştı. Ulaşılamayan hedef `ABORTED` döndü. İptal sonrası durma **0,86 s**, LiDAR kesintisi sonrası durma **1,004 s** simülasyon süresinde gerçekleşti; sensör geri gelince hedefe ulaşıldı. `map → odom → base_link` TF kaynak sahipliği doğrulandı. Fabrika görevlerinde çarpışma mesajı yoktu; bilerek eklenen çarpışma probu ölçüm hattının çalıştığını gösterdi.

## Milestone 4 ile karşılaştırma

Tek koşu örnekleri karşılaştırılır; bunlar istatistiksel performans iddiası değildir. RevF1 modeli, footprint'i ve LiDAR görüş alanı referanstan farklıdır. Makine yükü de sabit tutulmadı. Sayılar [comparison.json](comparison.json) dosyasından tekrar üretilebilir.

| Ölçüt | Milestone 4 | RevF1 | RevF1 − M4 |
|---|---:|---:|---:|
| Normal hedef konum hatası | 0,185 m | 0,176 m | −0,009 m |
| Normal görev süresi | 31,767 s | 22,863 s | −8,904 s |
| Engel sonrası hedef hatası | 0,169 m | 0,207 m | +0,038 m |
| Engel sonrası görev süresi | 22,783 s | 20,319 s | −2,464 s |
| Engel etrafı yeni yol açıklığı | 0,639 m | 0,704 m | +0,065 m |
| LiDAR kesintisinde durma | 1,076 s | 1,004 s | −0,072 s |
| Ölçülen en yüksek doğrusal/açısal komut | 0,40 m/s / 1,0 rad/s | 0,40 m/s / 0,9 rad/s | açısalda −0,1 rad/s |

Bir ara tekrar koşusunda engel algısı ve alternatif yol üretimi görüldü, fakat daha sonra planner geçerli yol bulamadı ve `replanned_goal` **FAIL** oldu (`ABORTED`, hata kodu 208). Bu koşu GUI açıkken ve önceki görsel denemelerden kalmış 26 süreç CPU tüketirken yapıldı; hatanın nedeni kesin olarak ayrıştırılmadı. Eski süreçler temizlendikten sonraki iki başsız gerçek Gazebo koşusunda bu senaryo ve tüm diğer kontroller geçti. [Başarısız koşunun gözlem kaydı](stress-observation.json) ayrıca tutuldu. Uzun süreli/görev tekrarlı güvenilirlik ölçümü yapılmadı.

## Görseller

- [Gazebo: renkli RevF1 CAD modeli](gazebo-navigation.png)
- [RViz: RevF1 CAD modeli ve bağlantıları](rviz-model.png)
- [RViz: kayıtlı harita, AMCL ve Nav2 etkin](rviz-navigation.png)

## Tekrarlama komutları

```bash
source build/navigation/env.bash
source build/navigation/ros-install/local_setup.bash
SMARTDRIVE_ROBOT_VARIANT=revf1 bash tools/navigation/run_headless.sh build/navigation/validation-revf1 all
bash tools/revf1/run_drive_check.sh build/navigation/validation-revf1-drive
python3 tools/revf1/compare.py build/navigation/validation-revf1 docs/learning/results/revf1/comparison.json
```

Grafik kullanım ve Isaac aktarım adımları [Türkçe teknik eğitim belgesindedir](../../milestone-04c-revf1.md).

## Fiziksel donanım için bekleyen doğrulama

Gerçek kütle/ağırlık merkezi, dört temas yükü, destek yay davranışı, tahrik mili hızı ve torku, firmware `TwistStamped` zinciri, LiDAR optik düzlemi, kamera dış kalibrasyonu, güvenli durma mesafesi ve gerçek engel algısı **ölçülmedi**. Bu simülasyon raporu fiziksel kabul testi değildir.
