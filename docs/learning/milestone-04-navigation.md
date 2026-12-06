# Milestone 4 · Fabrikada haritalama ve otonom navigasyon

SmartDrive, Gazebo Harmonic’teki fabrika dünyasını 2B LiDAR ile haritalar. İkinci oturumda AMCL kaydedilen haritayı kullanır. Nav2, RViz’de seçilen hedefe bir rota hesaplar, izler ve yeni bir engel görülünce rotayı günceller. Fabrikada dört çevre duvarı, iki raf sırası, koridorlar, kasa ve palet bulunur. SDF, görsel geometriyle aynı boyutta sabit çarpışma kutuları kullanır.

## Derleme ve haritalama

Ubuntu 24.04 veya WSL2 üzerinde ROS 2 Jazzy ve Gazebo Harmonic kullan. Workspace’in [sürüş ve sensör bağımlılıklarını](../../README.md) kurduktan sonra aşağıdaki paketleri ekle.

```bash
sudo apt install ros-jazzy-slam-toolbox ros-jazzy-navigation2 ros-jazzy-nav2-bringup
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --base-paths src
source install/setup.bash
ros2 launch smartdrive_navigation factory.launch.py mode:=mapping rviz:=true
```

Launch varsayılan olarak Gazebo sunucusunu arka planda çalıştırır. Gazebo penceresini de açmak için `headless:=false` ekle. Ayrı bir terminalde aynı ROS ortamını kaynakla ve robotu klavyeyle koridorlardan geçir. Rafların çevresinde dolaş ve başladığın bölgeye dön. RViz’de **Fabrika haritası** katmanından gezilen alanı kontrol et.

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
  -p stamped:=true -p use_sim_time:=true -p frame_id:=base_link \
  -p speed:=0.25 -p turn:=0.75 -r cmd_vel:=/cmd_vel
```

Robot durduktan sonra önündeki harita güncellemesini bekle. Harita servisi için YAML dosyası, görüntü için PGM dosyası üret. Dosyaları aynı dizinde sakla.

```bash
mkdir -p build/navigation/maps
ros2 run nav2_map_server map_saver_cli -f "$PWD/build/navigation/maps/factory" \
  --ros-args -p use_sim_time:=true -p map_subscribe_transient_local:=true
```

## Kaydedilen haritada hedefe gitme

Haritalama oturumunu kapat ve navigasyon oturumunu aç. Varsayılan başlangıç kestirimi fabrika simülasyonunun doğuş noktası olan `(0, 0, 0)`. Başka bir başlangıç kestirimi için `initial_x`, `initial_y` ve `initial_yaw` parametrelerini ver. Elle başlatmak için `auto_initial_pose:=false` kullan ve RViz’de **2D Pose Estimate** ile robotun gerçek başlangıç konumunu ve yönünü işaretle. Harita koordinatları, haritanın oluşturulduğu oturumun başlangıcına bağlıdır. Paket, testte üretilen fabrika haritasını içerir. `map:=...` verilmediğinde bu harita açılır.

```bash
ros2 launch smartdrive_navigation factory.launch.py mode:=navigation \
  map:="$PWD/build/navigation/maps/factory.yaml" rviz:=true
```

RViz üst çubuğunda **Nav2 Goal** aracını seç. Haritada boş bir hücreye tıkla, yönü belirlemek için oku sürükle ve bırak. **Navigation 2** paneli görevin durumunu gösterir. İptal için panelde **Cancel** düğmesini kullan. Navigasyon oturumu robotun `/cmd_vel` girişini kullanır. Klavye sürüş terminalini haritalama oturumunu bitirirken kapat.

```bash
ros2 run tf2_ros tf2_echo map base_link
ros2 topic info /cmd_vel --verbose
ros2 action info /navigate_to_pose
```

## SmartDrive’da veri akışı

| Kavram | SmartDrive’daki karşılığı |
| --- | --- |
| SLAM | SLAM Toolbox, `/scan` ile `odom → base_link` dönüşümünü kullanır. Tarama eşleştirme robotun rota kestirimini düzeltir. Döngü kapanışı, daha önce görülen bir bölgenin yeniden tanınmasıyla birikmiş sapmayı sınırlar. `/map` ve `map → odom` burada üretilir. [SLAM yapılandırması](../../src/smartdrive_navigation/config/slam.yaml) |
| AMCL | Parçacıklar, robotun kayıtlı haritadaki olası pozlarını temsil eder. Odometrinin hareketiyle ilerler ve LiDAR taramasının haritaya uyumuna göre ağırlıkları değişir. AMCL sonucu `/amcl_pose` ve `map → odom` olarak yayınlar. [AMCL yapılandırması](../../src/smartdrive_navigation/config/nav2.yaml) |
| EKF | 3B’nin filtresi, tekerlek odometrisinin doğrusal ve açısal hızıyla IMU’nun z ekseni dönüş hızını birleştirir. Yerel hareket `/odometry/filtered` ve `odom → base_link` olarak yayınlanır. Nav2 controller ve BT navigator bu odometriyi okur. [EKF yapılandırması](../../src/smartdrive_simulation/config/ekf.yaml) |
| TF2 | `map` haritaya bağlı konumu, `odom` sürekli yerel hareketi, `base_link` robot gövdesini temsil eder. Haritalamada SLAM Toolbox, navigasyonda AMCL `map → odom` sahibidir. EKF her iki kipte `odom → base_link`, robot state publisher ise `base_link → laser_link` zincirini yayınlar. |
| Global costmap | `map` çerçevesinde kayıtlı harita, canlı LiDAR engelleri ve engeller çevresindeki maliyet katmanı birleşir. NavFn, A* ile bu ızgarada rota arar. [Planner ve global costmap](../../src/smartdrive_navigation/config/nav2.yaml) |
| Local costmap | `odom` çerçevesinde robotla ilerleyen 4 × 4 m pencere, güncel LiDAR engellerini ve robot çevresindeki çarpışma maliyetini taşır. Regulated Pure Pursuit rotadaki ileri bir noktayı izler ve yakın engel veya keskin dönüşte hızı düşürür. [Controller ve local costmap](../../src/smartdrive_navigation/config/nav2.yaml) |
| Behavior tree | `ComputePathToPose` yaklaşık 1 Hz’de yeniden çalışır, `FollowPath` en güncel rotayı izler. Hata durumunda ağaç kısa bir bekleme ve en fazla iki yeniden deneme uygular. İptal, yürütülen eylemlere iletilir. [Davranış ağacı](../../src/smartdrive_navigation/behavior_trees/navigate.xml) |
| Hız ve tarama gözetimi | Nav2 `/navigation/cmd_vel` üzerinde `TwistStamped` üretir. Collision Monitor, yerel footprint ve taze LiDAR’a göre komutu geçirir veya durdurur. `/cmd_vel` sürüş girişidir. LiDAR kaynak zaman aşımı 0,45 s. Sürüş kontrolcüsündeki ±0,5 m/s, ±1,0 rad/s ve 0,5 s komut zaman aşımı geçerlidir. [Sürüş sınırları](../../src/smartdrive_control/config/drive.yaml) |

## RevF1 footprint

Varsayılan 0,64 × 0,48 m dikdörtgen, simülasyondaki tekerlek ve tampon zarfını kapsar. Her iki costmap’e 0,02 m ek pay uygulanır. RevF1 için ölçülen dış hat köşelerini `base_link` eksenlerinde metre cinsinden, dışbükey çokgen sırasıyla yaz. Dosyayı `footprint_file:=/mutlak/yol/revf1.yaml` ile geçir. Aynı şekil, local costmap’in footprint yayını üzerinden Collision Monitor’a ulaşır. [Footprint örneği](../../src/smartdrive_navigation/config/footprint.yaml)

## Testleri çalıştırma

```bash
python3 -m unittest discover -s tests/navigation -v
bash tools/navigation/run_headless.sh build/navigation/validation
```

Koşucu haritalama ve navigasyon için iki ayrı Gazebo oturumu açar. İlk oturumda odometriyle sürülen bir eğitim rotası haritayı üretir. İkinci oturumda harita baştan yüklenir. Doğrulayıcı normal hedef, rota üzerine palet ekleme, raf içinde ulaşılamayan hedef, iptal ve iki simülasyon saniyelik LiDAR kesintisini uygular. Kesinti sadece navigasyonun ölçüm girişine uygulanır. Gazebo LiDAR’ı ölçüm üretmeye devam eder.

JSON raporları başlangıç, eylem sonucu, simülasyon süresi, hedefe göre Gazebo konum ve yön hatası, AMCL/TF konum farkı, sınır kontrolleri ve temas çiftlerini taşır. Hareket CSV’leri Gazebo referansını örnekler. Temas testinin sonunda ayrı bir pozitif kontrol, temas verisinin Gazebo’dan ROS’a ulaştığını sınar. Gazebo referansı ve testteki temas akışı, `evaluation:=true` ile değerlendirme oturumunda açılır.

Başsız test yerel ROS 2/DDS ve Gazebo Transport soketlerine ihtiyaç duyar. Soket erişimi engellenirse koşu hata ile çıkar. Sonuç kaydı üretilmeden kapanan veya zaman aşımına uğrayan bir test başarısızdır.

[SLAM Toolbox belgeleri](https://github.com/SteveMacenski/slam_toolbox) · [Nav2 Jazzy yapılandırma rehberi](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/) · [Collision Monitor](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/configuring_collision_monitor_node/)

## Yerel Gazebo sonuçları

6 Aralık 2026’daki gerçek Gazebo Harmonic koşularında haritalama **4/4**, Nav2 senaryoları **15/15** kontrolü geçti. Gazebo referansı ile harita aynı simülasyon başlangıcını kullandı. Süreler simülasyon saatinden ölçüldü.

| Senaryo | Ölçülen sonuç |
| --- | --- |
| Haritalama ve kayıt | İlk harita ve TF zinciri simülasyon saatinde 0,403 s’de görüldü. 5 cm çözünürlüklü haritada 1.194 dolu ve 22.461 boş hücre vardı. YAML ve PGM kaydedildi. |
| AMCL ve TF | İlk zincir 0,604 s’de görüldü. AMCL fabrika başlangıç pozundan başlatıldı. Nominal, paletli ve kesinti sonrası görevlerin sonunda Gazebo referansına göre konum kestirimi farkı sırasıyla 0,0083 m, 0,0190 m ve 0,0298 m. |
| Nominal hedef | 31,767 s’de başarılı. Gazebo hedef hatası 0,1854 m ve 0,2038 rad. |
| Palet ve yeniden planlama | Paletin yakınında global costmap değeri 100’e ulaştı. İlk rota palet merkezinden geçiyordu. Yeni rotada merkeze en yakın nokta 0,639 m oldu. Görev 22,783 s’de başarılı, son hata 0,1694 m. |
| Ulaşılamayan hedef | Raf içindeki hedef için Nav2 `NO_VALID_PATH` döndürdü. Görev 2,144 s’de sonlandı. |
| İptal | Nav2, hareket sırasında iptal isteğini kabul etti. Robot 0,759 s sonra doğrulayıcının duruş eşiğinin altına indi. |
| LiDAR kesintisi | 2,001 s’lik kesintide robot 1,076 s içinde durdu. Tarama geri geldiğinde görev tamamlandı. Toplam 13,908 s, son hedef hatası 0,2012 m. |
| Hız ve temas | Sürüşün sınırlanmış komutunda 0,40 m/s ve 1,00 rad/s tepe değerleri görüldü. Görevlerde fabrika teması kaydedilmedi. Ayrı pozitif kontrolde üç robot–test bloğu temas çifti alındı. |

Karşılaştırmalarda haritalama oturumunda 5.486/5.486, navigasyon oturumunda 3.657/3.674 `odom → base_link` örneğinin damgası ve pozu EKF yayınıyla eşleşti. İki oturumda da tekrar eden odom TF damgası görülmedi. Duruş eşiği Gazebo referansında 0,025 m/s doğrusal ve 0,07 rad/s açısal hızdır.

Ayrı RViz koşusunda paketle gelen harita açıldı. **2D Pose Estimate** ile AMCL’ye `(0,007, -0,007, 0)` başlangıç pozu verildi. 0,66 × 0,49 m deneme footprint’i her iki costmap’in canlı parametresinde doğrulandı. **Nav2 Goal** aracından seçilen `(-1,59, -0,79)` m hedefi başarılı tamamlandı.

[Haritalama raporu](results/navigation/mapping.json) · [Navigasyon raporu](results/navigation/navigation.json) · [RViz’de ulaşılan hedef](results/navigation/rviz-goal.png)
