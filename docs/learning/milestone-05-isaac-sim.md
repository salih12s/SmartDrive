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
