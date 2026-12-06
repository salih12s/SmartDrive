# Milestone 3B · LiDAR, IMU ve sensör füzyonu

SmartDrive’ın sensör oturumu ROS 2 Jazzy, Gazebo Harmonic ve `gz_ros2_control` üzerinde çalışır. Tekerlek sürüşü, 80 mm yarıçap ve 420 mm iz önceki aşamadan gelir. Yeni oturum 2B LiDAR ve IMU üretir, tekerlek odometrisini saklar ve `robot_localization` ile yerel odometri hesaplar. Mekanik montaj konumu, sensör modeli, gürültü ve sonuçlar simülasyona aittir.

![Gazebo sensörlerinden ROS topic’lerine, EKF ve ayrı değerlendirme yoluna giden veri akışı](figures/sensor-fusion/architecture.svg)

## Sensörler ve bağlantıları

| Sensör | Simülasyon modeli | ROS 2 çıkışı |
| --- | --- | --- |
| 2B LiDAR | Harmonic `gpu_lidar`, Ogre2, 720 yatay örnek, −π…+π, 0,12–12 m, 10 Hz. Gauss menzil gürültüsü σ=0,005 m. | `/scan` · `sensor_msgs/LaserScan` · `laser_link` |
| IMU | 50 Hz gyro, spesifik kuvvet ve yön quaternion’u. Nominal gyro σ=0,01 rad/s, ivme σ=0,04 m/s². Pozdan üretilen IMU yönü görselleştirmede ve IMU doğrulamasında kullanılır. | `/imu/data` · `sensor_msgs/Imu` · `imu_link` |
| Tekerlek | `diff_drive_controller` simüle eklem konumlarını okur. İki tekerleğin ortalaması ilerlemeyi, farkı dönüşü belirler. Ham odometri poz ve twist taşır. | `/odometry/wheel` · `nav_msgs/Odometry` · 50 Hz |
| Referans | İsteğe bağlı `OdometryPublisher` Gazebo model pozunu ve hareketini yayınlar. `evaluation:=true` ile ROS’a köprülenir. | `/ground_truth/odometry` · 50 Hz · `world`/ `ground_truth_base` |

LiDAR sensör düzlemi, arka tavan braketi üzerindedir. `laser_link`, `lidar_mount_link` üzerinde 105 mm yukarıda bulunur. Braket ile birlikte `base_link`’e göre yeri `(-0,225, 0, 0,185) m`. IMU `base_link`’in 40 mm üstünde, dönüklüğü sıfır olan bir montajdır. REP 103 eksenlerinde +X ileri, +Y sol, +Z yukarıdır. IMU hareketsiz ve düzken yerçekimine karşı ölçülen +Z spesifik kuvveti yaklaşık +9,81 m/s²’dir. Ön duvarın yakın yüzü dünya X=2,90 m’de ve sol duvarın yakın yüzü Y=2,90 m’de bulunur. Robot başlangıçta düzken LiDAR ön ışını için beklenen mesafe 3,125 m’dir.

Gazebo Imu ve Sensors sistemleri sensör dünyasında yüklenir. `ros_gz_bridge` SDF topic’lerini ROS topic’lerine tek yönlü aktarır ve ROS mesaj başlığındaki frame kimliklerini açıkça atar. LiDAR ve IMU best effort / volatile kullanır. RViz ve EKF abonelikleri sensör QoS’u ile eşleşir. Ham tekerlek odometrisi reliable / transient local, filtre odometrisi ve `/clock` reliable / volatile ölçüldü. RSP, EKF, RViz ve denetleyici simülasyon zamanına uyar. [Harmonic sensör sistemleri](https://gazebosim.org/docs/harmonic/sensors/) · [Jazzy köprü yapılandırması](https://github.com/gazebosim/ros_gz/blob/jazzy/ros_gz_bridge/README.md) · [Gazebo değerlendirme odometrisi](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1OdometryPublisher.html)

## EKF ve TF

![Odometry frame yalnızca EKF tarafından base_link’e bağlanır. Sensörler sabit mafsallarla robot modeli üzerinde kalır](figures/sensor-fusion/tf.svg)

EKF önce hareket durumunu tahmin eder, sonra gelen ölçümlerin belirsizliğine göre bu tahmini düzeltir. `two_d_mode: true`, düz zemin için z, roll ve pitch durumlarını düzlemsel modele bağlar. Filtre tekerlek `vx`, kinematik `vy=0` kısıtı, tekerlek `wz` ve IMU gyro `wz` kullanır. Tekerleğin zaten entegre ettiği konum ve yaw aynı bilgiye ikinci kez ağırlık kazandırmamak için seçilmedi. IMU quaternion’u ve ivmesi de filtre girdisi olarak seçilmedi. LiDAR `odom` hesabına bağlı değildir. [robot_localization yapılandırma rehberi](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/doc/configuring_robot_localization.rst) · [EKF parametreleri](https://github.com/cra-ros-pkg/robot_localization/blob/3.8.4/doc/state_estimation_nodes.rst)

- Nominal gyro varyansı yaklaşık **0,0001 (rad/s)²**, ivme varyansı **0,0016 (m/s²)²**. Gazebo bu değerleri gürültü parametrelerinden türetir ve köprü korur. Sıfır IMU yön kovaryansı ROS sözleşmesinde bilinmeyen kovaryanstır. Yön durumu EKF maskesinde kapalıdır. [Gazebo IMU kaynağı](https://github.com/gazebosim/gz-sensors/blob/gz-sensors8/src/ImuSensor.cc) · [Jazzy IMU köprü dönüşümü](https://github.com/gazebosim/ros_gz/blob/jazzy/ros_gz_bridge/src/convert/sensor_msgs.cpp)
- Tekerlek twist diyagonali `[0.0025, 0.01, 1, 1, 1, 0.04]`. İlk iki seçili değer hız varyansları, son değer yaw hızı varyansıdır. Kalibrasyon ölçümü yerine model ağırlıklarıdır. Nominal gyro ve tekerlek `wz` varyans oranı 1:400'dür. Bu oran, dönüşte gyro’ya yüksek ağırlık verir. Kalıcı bias bu ağırlıklandırmayla entegre yaw hatasına dönüşebilir.
- EKF hedef frekansı **50 Hz** ve sensör bekleme eşiği **0,12 s**. Bir süre yeni ölçüm gelmediğinde tahmin sürer ve belirsizlik büyüyebilir. Bu çıktı hareket komutuna veya güvenlik zincirine hükmetmez.
- Sensör oturumunda `enable_odom_tf=false`, `publish_tf=true`. Tekerlek kontrolcüsü Jazzy sürümünde kapalı TF için dahi yayıncı uç noktası açar. Gerçek `odom → base_link` mesajı yayımlamaz. Otomasyon çalışma anı parametrelerini, TF damga/pozlarının EKF çıktısıyla eşleşmesini ve tekrar damga olup olmadığını ölçer. Diğer dinamik tekerlek TF’leri ve sabit bağlantılar RSP’den gelir. [DiffDriveController 4.43.1 kaynağı](https://github.com/ros-controls/ros2_controllers/blob/4.43.1/diff_drive_controller/src/diff_drive_controller.cpp)
- Gazebo referansı ayrı bir topic’tedir. EKF’nin maskelerinde ve aboneliklerinde bulunmaz. Doğrulayıcı gerçek referansı kayıt ve hata hesabında kullanır. Komut süreleri ve hızları önceden tanımlıdır.

Normal `simulation.launch.py` varsayılan olarak 3A davranışındaki `/odom` ve tekerlek TF’siyle açılır. Sensör oturumu açıkken RViz sabit frame’i `odom`, tarama kaynağı `/scan`, IMU ve odometri katmanları ayrı renklidir.

![Gerçek WSLg RViz2 oturumunda model, IMU, yeşil LiDAR ışınları, mavi tekerlek odometrisi ve turuncu EKF odometrisi](figures/sensor-fusion/rviz.png)

## Çalıştırma

```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src --symlink-install
source install/setup.bash
ros2 launch smartdrive_simulation sensor_fusion.launch.py headless:=true
```

`robot_localization` ve `rviz_imu_plugin` için Jazzy paketleri gerekir. Simülatörün başsız oturumunda GPU LiDAR Ogre2/EGL ile çizilir. Bu doğrulamada Mesa yazılım çizimi kullanıldı. Görüntü arka ucu destekliyorsa aynı launch’a `rviz:=true` eklenir. `headless` yalnız Gazebo istemcisini kapatır. `headless_rendering` varsayılan olarak sensör sunucusunda EGL kullanır. [Harmonic başsız çizim](https://gazebosim.org/api/sim/8/headless_rendering.html)

```bash
python3 -m unittest discover -s tests/sensor_fusion -v
for profile in nominal noise_bias faults slip; do
  bash tools/sensor_fusion/run_headless.sh "$profile" "build/sensor-fusion/$profile"
  python3 tools/sensor_fusion/plot_comparison.py "build/sensor-fusion/$profile"
done
```

Doğrulama betiği yerel DDS keşfi ve ayrı bir Gazebo partition kullanır. `SMARTDRIVE_TEST_DOMAIN` değişkeniyle doğrulama alanı seçilir. `noise_bias` profili Gazebo IMU’ya z ekseninde **+0,045 rad/s** ortalama ve gyro için **0,03 rad/s** standart sapma uygular. `slip` profili sol tekerleğin boylamsal temas uyumunu `WheelSlip` ile değiştirir ve gövdeye dünya X ekseninde ters kuvvet uygular. Tekerlek hızı ile gövde hareketinden türetilen temas hızı farkı kayma göstergesi olarak kullanılır. `faults` profilinde Gazebo ve ham tekerlek topic’leri yayınlanmaya devam eder. Test aktarıcısı sağ tekerlek geri beslemesini **1,18** ile çarpar veya EKF’nin iki girişini yaklaşık **1,1 s** keser. Aktarıcı yalnız EKF’ye giden ölçümleri değiştirir. [Harmonic WheelSlip](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1WheelSlip.html) · [Harmonic ApplyLinkWrench](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1ApplyLinkWrench.html)

## CSV ve hata hesabı

`wheel.csv`, `filtered.csv`, `truth.csv` ve varsa `validation_wheel.csv` zaman damgası, x, y, yaw ve twist değerlerini taşır. IMU ve seçilmiş LiDAR ışınları ayrı kaydedilir. Karşılaştırma yalnız üç akışın ortak zaman aralığında yapılır. Referans damgalarına enterpolasyon yapılır. Yaw enterpolasyonu ±π geçişini sarar ve büyük veri boşlukları üzerinden enterpolasyon yapılmaz. Her rota başlangıcı kendi yerel SE(2) çerçevesine hizalanır. Bu işlem ilk konum farkını kaldırır ve rota boyunca biriken farkı bırakır. Rota planının nominal kapanışı ile referansa göre kestirim hatası farklı ölçümlerdir.

| Metrik | Anlam |
| --- | --- |
| Konum RMSE (m) | Zamanla hizalanmış x/y Öklid farkının RMS değeri. |
| Yaw RMSE (rad) | Yön farkı −π…+π aralığına sarıldıktan sonra RMS. |
| Son konum ve yaw hataları | Ortak veri aralığındaki son örneğin farkı. |

CSV ve grafikler çalışma alanındaki `build/sensor-fusion/` dizininde üretilir. `results.json` ölçüm, kabul kriteri ve senaryo metriklerini içerir. `odometry-comparison.png` referans, ham ve EKF rotalarını konum/yaw zaman serileriyle birlikte gösterir.

## Gazebo’da ölçülen sonuçlar

| Profil | Kontrol | Ölçülen sonuç |
| --- | ---: | --- |
| Nominal | 15/15 PASS | İleri, geri, yerinde dönüş, kare ve daire rotaları geçti. Ön ve sol duvar medyanları **3,1256 ve 2,8997 m**. Hareketsiz IMU’da ortalama Z ivmesi **9,813 m/s²**, dönüşte gyro-z ortalama mutlak hatası **0,0079 rad/s**. |
| Gürültü ve bias | 10/10 PASS | Hareketsiz gyro-z ortalaması **+0,0486 rad/s**, standart sapması **0,0309 rad/s**. Düz rotanın sonunda EKF yaw hatası **0,287 rad**. |
| Encoder hatası ve kesinti | 12/12 PASS | Sağ tekerleğe uygulanan %18 ölçek hatası ortalama **0,114 rad/s** yaw-hızı farkı üretti. **1,101 s** kesintide iki girdiden de veri gelmezken merkez pencerede **49** filtre çıktısı üretildi ve x varyansı **0,653 m²** büyüdü. Girdiler dönünce filtre yaw hızı ortalama **−0,438 rad/s** oldu. |
| Yük altında tekerlek kayması | 10/10 PASS | Dünya X yönüne karşı **35 N** kuvvette beklenen ve ölçülen tekerlek çevre hızı arasındaki ortalama mutlak fark sol/sağ için **0,0848 / 0,0069 m/s**. |

Nominal koşuda `/scan` **10,00 Hz**, `/imu/data` **49,80 Hz**, ham tekerlek odometrisi **49,99 Hz**, EKF **49,93 Hz**, Gazebo referansı **50,00 Hz** ölçüldü. Alınan **2.803** `odom → base_link` dönüşümü EKF’nin aynı damgalı pozuyla eşleşti. Yinelenen damga, geriye giden saat ve geçersiz sayısal veri tespit edilmedi. Ölçümsüz LiDAR ışınlarının sonsuz değerleri geçerlidir.

Kare ve daire deneyleri zamanlanmış açık çevrim komutlardır. Gazebo gövdesinin başlangıca kalan uzaklığı karede **0,255 m**, dairede **0,165 m** ve toplam yaw değişimi sırasıyla **6,860** ve **6,845 rad** idi. Aşağıdaki son konum hataları, her kestirimin gerçek rota sonuna olan uzaklığını gösterir.

Tabloda sıralama **ham tekerlek / EKF**. Encoder ölçek deneyinde ham kıyaslama EKF’ye verilen **bozulmuş encoder** akışıdır.

| Senaryo | Konum RMSE (m) | Yaw RMSE (rad) | Son konum hatası (m) |
| --- | ---: | ---: | ---: |
| İleri | 0,00016 / 0,01171 | <0,00001 / 0,00158 | 0,00001 / 0,00209 |
| Geri | 0,00016 / 0,00952 | <0,00001 / 0,00055 | <0,00001 / 0,00358 |
| Yerinde dönüş | 0,01309 / 0,01333 | 0,33038 / 0,01219 | 0,00547 / 0,00583 |
| Kare | 0,14598 / 0,01013 | 0,30707 / 0,00742 | 0,25187 / 0,00864 |
| Daire | 0,10445 / 0,01634 | 0,32616 / 0,01069 | 0,16390 / 0,00938 |
| Bias, düz sürüş | 0,00013 / 0,09852 | <0,00001 / 0,16587 | 0,00003 / 0,19628 |
| Encoder ölçek hatası | 0,18547 / 0,10336 | 0,34027 / 0,00253 | 0,33893 / 0,12484 |
| Girdi kesintisi | 0,00572 / 0,03421 | 0,02568 / 0,17418 | 0,00703 / 0,05605 |
| Sol tekerlek kayması | 0,59710 / 0,17600 | 0,86865 / 0,00690 | 1,09040 / 0,23600 |

Kare ve dairede gyro yön sürüklenmesini azalttı ve konum hatası belirgin düştü. Düz ileri ve geri sürüşte tekerleğin konum tabanlı integrasyonu daha düşük hata verdi. İleri koşuda ham twist ile referans hızının RMSE’si **0,0115 m/s** idi. Twist örnekleri analizde yaklaşık 40 ms ileri zamandan eşlendiğinde fark **0,0023 m/s** oldu. Bu sonuç, hızın pencere içinde ortalanması ve filtre geçişleriyle uyumludur. Tabloya zaman kaydırma uygulanmadı.

Bias koşulunda yüksek ağırlıklı gyro ofseti yaklaşık 6,6 saniye boyunca birikti. Kayma ve encoder ölçek hatasında IMU açısal hareketi gözleyebildi. EKF’ye verilen akışlarda bağımsız doğrusal konum veya hız ölçümü bulunmadığından boylamsal hata kaldı. Kesintide son bilinen hareket modeli, test sırasında değişen gerçek dönüşü izleyemedi. Veri geri gelince açısal hız düzeldi ve kesintide biriken poz hatası kaldı. Bu deneyler, düz zemin kinematiği, covariance ve sensör kalibrasyonunun filtre çıktısını nasıl etkilediğini gösterir.

[Nominal rotalar](figures/sensor-fusion/nominal.png) · [Gürültü ve bias](figures/sensor-fusion/noise_bias.png) · [Encoder ve kesinti](figures/sensor-fusion/faults.png) · [Kayma](figures/sensor-fusion/slip.png) · [Dört profilin CSV ve JSON kayıtları](figures/sensor-fusion/measurements.zip)

## Donanım ve sonraki entegrasyonlar

Fiziksel LiDAR menzil/doğrusallık testi, IMU bias ve sıcaklık kalibrasyonu, sensörlerin gerçek montaj dönüşümleri ve saat/taşıma gecikmeleri açıktır. Encoder ile gerçek tekerlek kayması simülasyon sonuçlarından fiziksel kabul almaz. Sensör çıktısı ve sabit dönüşümler `LaserScan` tüketicilerinin kullanımına hazırdır. Bu aşamada küresel `map` dönüşümü, haritalama ve otonom navigasyon çalıştırılmadı.
