# SmartDrive Milestone 5 — Isaac Sim sayısal ikizi

Bu çalışma `feature/hardware-integration` dalındaki `589f3ed` üzerine kurulu `feature/isaac-sim` dalındadır. RevF1'in Gazebo ve STM32 kaynakları korunur. Isaac Sim süreci fiziksel donanım eklentisini yüklemez ve yalnızca `/isaac/cmd_vel` üzerindeki `TwistStamped` komutlarını kabul eder. Windows ve WSL için ayrı bir `ROS_DOMAIN_ID` kullanılması da önerilir; burada **47** kullanıldı.

## Kurulu ortam ve kapasite

Windows'ta kurulu sürüm `6.2.0-rc.14+release.52805.02189a84.gl` kimlikli Isaac Sim **6.2.0**'dır. NVIDIA GeForce RTX 5060 Laptop GPU'nun `nvidia-smi` tarafından bildirilen belleği **8151 MiB**, sürücü **617.42**'dir. Isaac Sim uyumluluk denetimi GPU ve sürücüyü destekli buldu, fakat VRAM denetimi **FAILED** döndü: 8,55 GB ondalık bellek, denetimin 10 GB eşiğinin altındadır. [Isaac Sim 6.2 resmi gereksinimleri](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html) asgari 16 GB VRAM'li RTX 4080 sınıfı GPU belirtir. Bu nedenle aşağıdaki hafif sahne koşuları ölçülmüş sonuçlardır; bu bilgisayar desteklenen donanım sınıfında değildir.

## CAD'den USD'ye veri akışı

`engineering/revf1/source/SD-V1_RevF1_Integrated.step` ve [RevF1 kütle modeli](../../engineering/revf1/measurements/mass_model.json), [Xacro robot tanımının](../../src/smartdrive_description/urdf/smartdrive_revf1.urdf.xacro) kaynağıdır. `tools/revf1/prepare_isaac.py` URDF ve OBJ'leri aynı paketteki göreli `meshes/` referanslarıyla üretir. Böylece WSL `/home/...` URI'leri Windows Isaac Sim'e taşınmaz. `tools/isaac/import_revf1.ps1`, Isaac Sim 6.2'nin resmi URDF aktarıcısını Windows'un yerel geçici dizininde çalıştırır ve yalnızca **“1 succeeded, 0 failed”** sonucunda USD dosyalarını çalışma alanına kopyalar. UNC dizininde doğrudan aktarma, geometrileri düzenleme aşamasında izin hatası vermişti. [NVIDIA URDF aktarma kılavuzu](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/importer_exporter/import_urdf.html) bu 6.2 aktarıcısının ayarlarını açıklar.

Üretilen `assets/isaac/robot/smartdrive_revf1.usda` ve `payloads/` dizini görsel USD mesh'lerini, ayrık collision kutu/silindirlerini, kütle ve ataletleri taşır. `assets/isaac/factory.usda` robotun **PhysX** varyantını seçer. Articulation kökü `base_link` üzerindedir; iki tahrik eklemi, iki destek tekerleği dönme eklemi ve iki caster swivel eklemi bağımsızdır. Sahne Z-yukarı ve metre birimindedir. Tahrik yarıçapı **0,080 m**, iz genişliği **0,520 m**, destek tekerleği yarıçapı **0,025 m**'dir. USD'deki sabit gövde kütlesi **25,72 kg**; iki tahrik tekerleği 1,20'şer kg; ön ve arka caster bağlantısı 0,22'şer kg; destek tekerleği 0,18'er kg'dır. Bu değerler önceki RevF1 malzeme/bileşen modelinin **tahminleri** olup fiziksel tartım veya CAD malzeme atamasıyla doğrulanmış ölçüm değildir.

`tools/isaac/build_factory.py` 10 × 8 m taban, dört duvar, iki raf, bir kasa, iki yükleme noktası, alçak engel ve hareketli bir araba kurar. Articulation öz çarpışması kapalıdır; çarpışma primleri ve altı eklem sahne oluşturulurken sayılır. Tahrik drive sönümü 12, en yüksek tork 2 Nm'dir. Zemin statik/dinamik sürtünmesi 1,2/1,0, tahrik tekerleği 1,15/1,0, pasif destek tekerleği 0,02/0,01 olarak **simülasyon kararlılığı için ayarlanmış varsayımlardır**. Özellikle pasif tekerlek katsayıları gerçek malzemenin ölçülmüş katsayıları değildir. İlk yüksek sürtünme koşularında model duruşta sıçradı; bu başarısız koşular raporda saklandı. Dört ayrı temas geometrisi bulunur; dört tekerleğin sürekli temas ettiği henüz bağımsız contact sensörüyle kanıtlanmadı.

## Sensörler, görüş alanı ve kör nokta

| Kaynak | RevF1 `base_link` konumu | Isaac uygulaması | ROS 2 çıktısı |
|---|---:|---|---|
| LiDAR | (0,211; 0; 0,305) m | RTX `Example_Rotary_2D`, 10 Hz | Ham `/isaac/scan_raw`; uyarlanmış `/scan` |
| IMU | (0,087; 0,034; 0,032) m | PhysX IMU | `/imu/data` |
| RGB | (0,309; 0; 0,194) m | USD kamera, optik çerçeve | `/camera/image_raw`, `/camera/camera_info` |

`run_ros_factory.py` LiDAR'ın 360° ham taramasını mevcut SmartDrive arayüzü olan **270° / 1081 örnek / 0,06–10 m** `LaserScan` biçimine uyarlayıp aynı ölçüm zaman damgasını korur. Sürücüden ROS'a yayın WSL Jazzy üzerinde gerçekten alındı. Ancak örnek RTX sensörünün değiştirilen yakın/uzak menzil ayarlarının **0,06 m'ye kadar fiziksel ışın dönüşü sağladığı ayrıca kanıtlanmadı**; yayınlanan metadata tek başına bunu kanıtlamaz. LiDAR düzlemi zemin üzerinde yaklaşık **0,385 m**'dedir. Sahnedeki 0,09 m yüksekliğindeki engel bu düzlemin altında kaldığından 2B LiDAR için kör noktadır. RGB kamera görüntüsü ayrı bir algılama kaynağıdır; mevcut Nav2 costmap'e derinlik verisi olarak bağlanmamıştır. RTX günlükleri hareketli nesneler için Motion BVH kapalıyken nokta bulutunun hareket etkilerini doğru modellemeyeceğini bildirir. Hareketli engel güvenliği bu yüzden ayrıca doğrulanmalıdır. [RTX LiDAR ROS 2 örneği](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/ros2_tutorials/tutorial_series/tutorial_ros2_rtx_lidar.html) ve [6.2 fizik IMU API'si](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/sensors/isaacsim_sensors_physics_imu.html) uygulamadaki API seçimlerine temel oldu.

## ROS 2, EKF, SLAM, AMCL ve Nav2

Windows Isaac Sim, `isaacsim.ros2.bridge` eklentisiyle `/clock`, LiDAR ve kamerayı yayımlar. Isaac içindeki Jazzy `rclpy` düğümü IMU, `joint_states`, tekerlek odometrisi ve ayrı test için `/isaac/ground_truth` yayımlar. Tekerlek odometrisi eklem açı değişiminden hesaplanır; **ground truth EKF'ye verilmez**. `src/smartdrive_navigation/launch/factory.launch.py backend:=isaac`, Gazebo ve STM32 süreçlerini açmadan mevcut `robot_state_publisher`, [EKF yapılandırması](../../src/smartdrive_simulation/config/ekf.yaml), SLAM Toolbox ya da AMCL/Nav2 düğümlerini başlatır. Nav2 controller ve behavior çıkışı `/isaac/navigation/cmd_vel`'e, collision monitor çıkışı `/isaac/cmd_vel`'e gider. Backend 0,4 m/s ve 0,9 rad/s sınırlarını, 80 RPM tekerlek sınırını ve **0,30 s komut zaman aşımını** uygular. Bu yazılım durdurması sertifikalı acil durdurma değildir.

TF sahipliği: `robot_state_publisher` eklem ve sensör linklerini, EKF `odom → base_link` dönüşümünü, SLAM Toolbox veya AMCL `map → odom` dönüşümünü yayımlar. `map → odom → base_link` zinciri canlı haritalama koşusunda görüldü. SLAM, LiDAR ölçümlerini bu zincir üzerinden 0,05 m hücreli haritaya işler. AMCL kayıtlı harita ve LiDAR ile olasılıksal konum kestirir. Global costmap kayıtlı işgal hücreleri ve LiDAR engellerini, local costmap yakın çevreyi tutar. Navfn planner hedefe yol üretir; Regulated Pure Pursuit controller yolu TwistStamped komutlarına dönüştürür; BT navigator hedef, yeniden deneme ve görev durumunu yönetir. [Nav2 ve ROS 2 Bridge öğreticileri](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/ros2_tutorials/index.html) ile karşılaştırılarak 6.2 düğüm adları seçildi.

Kodda kinematik dönüşüm [Isaac backend'inde](../../tools/isaac/run_ros_factory.py) `DifferentialController.forward([linear, angular])` çağrısı ile yapılır; böylece Nav2'nin gönderdiği gövde hızı 0,080 m yarıçap ve 0,520 m iz genişliğiyle iki eklem hızına çevrilir. Ardından `80 × 2π / 60` rad/s üstündeki eklem komutları iki tekerleğin oranı korunarak sınırlandırılır. Aynı döngüde 0,30 s içinde yeni komut gelmezse hedef hız sıfırlanır. [Factory launch dosyasındaki](../../src/smartdrive_navigation/launch/factory.launch.py) `backend:=isaac` kolu bu döngüye yalnızca `/isaac/cmd_vel` üzerinden ulaşır; STM32 `SystemInterface` yüklenmez. Bu ayrım simülasyon komutunun seri hatta iletilmemesi için süreç sınırıdır.

Haritalama için launch dosyası SLAM Toolbox'u `scan_topic:=/scan` ve `use_sim_time:=true` ile başlatır. Kayıtlı haritada aynı dosya map server ve AMCL'yi açar; AMCL `map → odom` dönüşümünü üstlenirken EKF yalnızca tekerlek odometrisi ve IMU'dan `odom → base_link` üretir. Bu yüzden Isaac'in `/isaac/ground_truth` pozu yalnızca test raporunda kullanılır. [Navigasyon testinde](../../tools/isaac/nav_test.py) `NavigateToPose` action durumu, TF zinciri ve sensör kesintisi sonrası komut birlikte gözlenir. Hedef toleransının içinde başlayan bir action `SUCCEEDED` olsa bile uzun rota performansı kanıtlanmış sayılmaz.

Windows–WSL bağlantısı, NVIDIA'nın [Fast DDS UDP eşleri tarifine](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/install_ros.html) göre çalışma klasöründeki geçici XML profiliyle kuruldu. `/clock` WSL Jazzy abonesine ulaştı. Windows güvenlik duvarı ve Hyper-V güvenlik duvarında **hiçbir kural değiştirilmedi**. WSL IP adresleri yeniden başlatmada değişebilir; profil her çalıştırmadan önce yeniden üretilmelidir. `ROS_DOMAIN_ID=47`, `/isaac/` komut ad alanı ve ayrı backend birlikte fiziksel UART'a simülasyon komutu gönderilmesini engeller.

## Tekrar çalıştırma

WSL, ROS 2 Jazzy kaynaklanmış bir terminal:

```bash
cd /home/salih/smartdrive_ws
source build/navigation/env.bash
source build/hardware/ros-install/local_setup.bash
bash tools/isaac/prepare_assets.sh
python3 tools/isaac/fastdds_profile.py \
  --windows-host-ip "$(ip -4 route show default | awk '{print $3; exit}')" \
  --wsl-ip "$(ip -4 -brief address show eth0 | awk '{split($3,a,"/"); print a[1]}')" \
  --output build/isaac/fastdds.xml
export ROS_DOMAIN_ID=47 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTRTPS_DEFAULT_PROFILES_FILE="$PWD/build/isaac/fastdds.xml"
```

Windows Isaac Sim backend'i WSL'den ayrı terminalde başlatılabilir:

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File \
  "$(wslpath -w tools/isaac/run_ros_factory.ps1)" -Seconds 3600
```

Haritalama ve kayıt için başka WSL terminalinde aynı ROS/Fast DDS değişkenleriyle:

```bash
ros2 launch smartdrive_navigation factory.launch.py \
  backend:=isaac robot_variant:=revf1 mode:=mapping rviz:=true
python3 tools/isaac/map_and_save.py \
  --map-base docs/learning/results/isaac/factory \
  --report build/isaac/map-save-report.json
```

Kayıtlı haritada AMCL ve Nav2 için:

```bash
ros2 launch smartdrive_navigation factory.launch.py \
  backend:=isaac robot_variant:=revf1 mode:=navigation \
  map:="$PWD/docs/learning/results/isaac/factory.yaml" rviz:=true
python3 tools/isaac/nav_test.py --report build/isaac/navigation-report.json
```

RViz'de `2D Goal Pose` ile hedef seçimi bu Nav2 action yolunu kullanır. Ekran görüntüleri [Isaac fabrika görünümü](results/isaac/overview.png) ve [kaydedilen harita](results/isaac/factory-map.png) dosyalarındadır. Güncel test durumu ve fiziksel testlerin ayrımı [raporda](results/isaac/report.md) tutulur.

## Milestone 5B: güvenilirlik ve kabul ölçümleri

RTX 5060'ın 8 GB sınırında navigasyon için kamera grafiği `-NoCamera` ile kapatılır. [Isaac backend'i](../../tools/isaac/run_ros_factory.py), işlenen kare sayısı, duvar süresi, simülasyon süresi, FPS, gerçek zaman oranı ve `nvidia-smi` GPU/VRAM örneklerini JSON'a yazar. Gerçek zaman oranı `sim_s / wall_s` olarak hesaplanır; navigasyon görevlerinin zaman aşımında bu iki süre [tekrarlı görev koşucusunda](../../tools/isaac/repeat_navigation.py) ayrı sınırlandırılır. Komut kaybında Isaac backend'inin 0,30 s duvar saati koruması aynen sürer. Fiziksel STM32 firmware watchdog'u değiştirilmedi.

[Haritalama sürücüsü](../../tools/isaac/map_and_save.py) hedefe yönelmeyi `/isaac/ground_truth` ile yalnızca *test sürücüsünde* yapar. Bu gerçek poz SLAM Toolbox, AMCL, EKF veya Nav2'ye verilmez. Her ara nokta simülasyon saatinde sınırlandırılır; ayrıca toplam duvar süresi ve `/clock` duraklama sınırı vardır. Böylece ağır GPU yükünde yavaş akan simülasyon yanlış süre aşımına, tamamen durmuş simülasyon da sonsuz beklemeye neden olmaz. PGM/YAML kaydı için Jazzy `map_saver_cli` `save_map_timeout:=20.0` kullanılır; [Nav2 Jazzy varsayılanı 2 s'dir](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/core_servers/map_server/configuring_map_saver/). Kaydedilen harita [buradadır](results/isaac/5b/factory.png).

RTX LiDAR'ın hareketli nesnelerde ışın zamanlamasını doğru işleyebilmesi için `-MotionBVH` seçeneği eklendi. [Isaac Sim 6.2 RTX sensör dokümanı](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/sensors/isaacsim_sensors_rtx.html) Motion BVH'nin varsayılan olarak kapalı olduğunu ve bellek/işleme maliyeti getirdiğini belirtir. Bu yüzden 8 GB kartta açık ve kapalı koşuların ayrı VRAM/FPS ölçümü gerekir. [Hareketli engel probu](../../tools/isaac/moving_obstacle_test.py), cart'ın USD pozu ile LiDAR dönüşünü, global costmap hücresini, yeni planı ve görevin gerçek pozunu birlikte arar. Yalnızca nesnenin hareket etmesi yeniden planlama başarısı sayılmaz.

Canlı Motion BVH tekrarında bu zincirin 5/5 kontrolü geçti: cart 2,8 m hareket etti, LiDAR ve costmap tarafından algılandı, yol engel çevresinde yeniden planlandı ve Nav2 hedefe 0,232 m gerçek hata ile ulaştı. Süre 32,85 s simülasyon ve 63,98 s duvardı. [Ham başarı raporu](results/isaac/5b/moving-loop-retest.json) ile [önceki başarısız deneme](results/isaac/5b/moving-loop-first-threshold-failed.json) ayrı saklanır. Tek başarılı koşu, farklı cart fazlarındaki güvenilirlik için yeterli istatistik değildir.

İlk uzun Isaac Nav2 serisinde Navfn planner, serbest alt koridor çizgisinde bile `NO_VALID_PATH (208)` verdi; günlüğünde “legal potential bulunduğu halde plan oluşturulamadı” hatası vardı. [Factory launch](../../src/smartdrive_navigation/launch/factory.launch.py) bu nedenle **yalnız Isaac** için [Jazzy Smac Planner 2D](https://docs.nav2.org/jazzy/configuration_and_development/configuration_guide/planners_plugins/smac/smac_2d/configuring_smac_2d/) seçer. Gazebo ve STM32 hâlâ mevcut Navfn yapılandırmasını kullanır. Yerel bağımlılık çıkarımında `libompl.so.18` `$PWD/build/navigation/deps/root/opt/ros/jazzy/lib/x86_64-linux-gnu` dizinindedir; Smac kullanılan terminalde bu dizin `LD_LIBRARY_PATH` başına eklenir. Normal sistem kurulumu kütüphane yolunu zaten sağlamalıdır. Planner değişikliği geçişi kanıtlamak için gerçek uzun hedef koşusuna tabidir.

[PhysX temas probu](../../tools/isaac/contact_probe.py), her tahrik ve destek tekeri ile gövdeye ayrı sensör koyar; durağan ve hareketli örneklerde temas oranını, temas sayısını ve tepe kuvveti ölçer. [Isaac Sim 6.2 Contact Sensor API](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/sensors/isaacsim_sensors_physics_contact.html) bu alanları sağlar. Dört nokta için durağan örneklerin en az %90'ında ve hareketli örneklerin en az %70'inde temas aranır. Tek bir anda görülen kuvvet sürekli denge kanıtı değildir.

RevF1'in 2B LiDAR'ı öne bakar ve 270° tarama yayı arka 90° bölgeyi bırakır. 90 mm yüksekliğindeki test bloğu LiDAR düzleminin altındadır. İsteğe bağlı `-ProximityGuard`, gövdenin önünde ve arkasında üçer yatay [PhysX Raycast](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/sensors/isaacsim_sensors_physics_raycast.html) ışını kullanır. Geçersiz sensör okumasında veya hareket yönünde 0,45 m'den yakın engelde Isaac komutunu sıfırlar. `-TestLowBlocks` yalnız geçici test sahnesine iki alçak blok ekler; teslim edilen fabrika USD'si değişmez. [Alçak engel probu](../../tools/isaac/low_obstacle_test.py) hem komutu hem `/isaac/ground_truth_twist` üzerinden gerçek simülasyon hızını değerlendirir. Bu sanal koruma fiziksel yakınlık sensörünün seçildiği veya gerçek donanımda doğrulandığı anlamına gelmez; yazılımsal duruş sertifikalı acil durdurma değildir.

WSL'de ROS 2 Jazzy ve çalışma alanı kaynaklandıktan, `ROS_DOMAIN_ID=47`, `RMW_IMPLEMENTATION=rmw_fastrtps_cpp` ve `FASTRTPS_DEFAULT_PROFILES_FILE=$PWD/build/isaac/fastdds.xml` ayarlandıktan sonra örnek komutlar:

```bash
source /opt/ros/jazzy/setup.bash
source build/hardware/ros-install/setup.bash
export ROS_DOMAIN_ID=47 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export FASTRTPS_DEFAULT_PROFILES_FILE="$PWD/build/isaac/fastdds.xml"
# Bu çalışma alanında Nav2, sistem kurulumundan ayrı çıkarılmıştır.
deps="$PWD/build/navigation/deps/root"
if [ -d "$deps/opt/ros/jazzy" ]; then
  export AMENT_PREFIX_PATH="$deps/opt/ros/jazzy:$AMENT_PREFIX_PATH"
  export PYTHONPATH="$deps/opt/ros/jazzy/lib/python3.12/site-packages:$PYTHONPATH"
  export LD_LIBRARY_PATH="$deps/usr/lib:$deps/usr/lib/x86_64-linux-gnu:$deps/opt/ros/jazzy/lib:$deps/opt/ros/jazzy/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
  export PATH="$deps/opt/ros/jazzy/bin:$PATH"
fi
```

```bash
powershell.exe -NoProfile -ExecutionPolicy Bypass -File \
  "$(wslpath -w tools/isaac/run_ros_factory.ps1)" \
  -Seconds 900 -NoCamera -MotionBVH \
  -ReportPath "$(wslpath -w "$PWD/build/isaac/performance.json")"
ros2 launch smartdrive_navigation factory.launch.py \
  backend:=isaac robot_variant:=revf1 mode:=navigation \
  map:="$PWD/docs/learning/results/isaac/5b/factory.yaml" rviz:=false
python3 tools/isaac/repeat_navigation.py \
  --report-dir build/isaac/repeat --missions 10 --lane-y -2.2 --extent 1.5
python3 tools/isaac/nav_test.py --report build/isaac/navigation.json
python3 tools/isaac/moving_obstacle_test.py --report build/isaac/moving.json
```

Tekrarlı statik koridor testi için ayrı backend oturumunda `-NoCamera -NoMovingCart` kullanılır; hareketli engel testi ise `-MotionBVH` ile cart mevcutken yürütülür. `-NoMovingCart` yalnız geçici Isaac sahne kopyasını etkiler. Bu ayrım, engel altında kaydedilen başarısız görevleri saklayıp temel Nav2 uzun rota davranışını ayrıca ölçmeyi sağlar.

Bu komutlar ayrı terminallerde, önce backend hazır olunca ROS launch, sonra test koşucusu sırasıyla çalıştırılır. `repeat_navigation.py` her görevin başarısını veya hatasını ayrı JSON'a yazar; özet, on girişin tamamı ve tüm kontroller geçmeden PASS olmaz. [5B raporu](results/isaac/5b/report.md) gerçek koşu sonuçlarını ve açık kabul maddelerini ayırır.
