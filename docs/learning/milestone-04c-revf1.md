# Milestone 4C — RevF1 sayısal ikiz ve navigasyon

Bu belge, RevF1 CAD modelinin ROS 2 Jazzy / Gazebo Harmonic sayısal ikizine nasıl dönüştürüldüğünü açıklar. Milestone 4'ün önceki modeli `robot_variant:=legacy` ile çalışmaya devam eder. Buradaki fiziksel sayılar **simülasyon başlangıç tahminidir**; gerçek robot üzerinde ölçülmüş değerler değildir.

## 1. CAD'den ölçülen geometri

Kaynak: `engineering/revf1/source/SD-V1_RevF1_Integrated.step` (SHA-256: `4ffed230eebfb3f720618d61d762b8985522a39a27c20800bf4341c90ccd83f7`). Özgün dosya Windows'ta `C:\Users\salih\Desktop\SolidParça\SD-V1_RevF1_Integrated.step` konumunda bulundu. FreeCAD 1.1 STEP içe aktarımıyla 920 nesnenin sınırları `engineering/revf1/measurements/parts.json` dosyasına çıkarıldı. Tam montajın sınırları X `-326..326`, Y `-277,5..277,5`, Z `0..419` mm: **652 × 555 × 419 mm**.

Yerel `SolidParça` klasöründe RevF1 adına ait yerel CAD ana montajı (`.SLDASM`/`.FCStd`) bulunmadı; eldeki yeniden üretilebilir geometri kaynağı entegre STEP dosyasıdır. Önceki RevB/RevC/RevD/RevE STEP dosyaları ayrı tasarım revizyonlarıdır ve bu modele karıştırılmadı.

| Öğe | STEP ölçümü | URDF karşılığı |
|---|---:|---|
| Sol/sağ tahrik lastiği | X `-70..90`, Z `0..160`, kalınlık 35 mm; merkezler Y `±260` mm | `left/right_wheel_link`, Ø160 × 35 mm, iz 520 mm |
| Ön destek lastiği | X `208..258`, Z `0..50` mm | `front_support_wheel_link`, Ø50 mm |
| Arka destek lastiği | X `-282..-232`, Z `0..50` mm | `rear_support_wheel_link`, Ø50 mm |
| LiDAR gövdesi | X `186..236`, Y `-25..25`, Z `349..419` mm | `laser_link`: X 211, Z 385 mm |
| Kamera gövdesi | X `300..317,5`, Y `-45,5..45,5`, Z `260..288` mm | `camera_link`: X 309, Z 274 mm |
| IMU kartı | X `77..97,3`, Y `28..40,7`, Z `111..112,2` mm | `imu_link`: X 87, Y 34, Z 112 mm |

CAD koordinat sistemi REP 103 ile aynı yönde alındı: +X ileri, +Y sol, +Z yukarı. `base_link` zeminden 80 mm, tahrik aksı düzeyindedir. Yukarıdaki sensör yüksekliklerinden 80 mm çıkarılarak URDF ortak gövde çerçevesindeki koordinatlar elde edilir. STEP optik merkezleri veya LiDAR ışın düzlemini tanımlamıyor; bu merkezler gövde sınır kutusundan **varsayıldı**. Fiziksel montajda ölçülmelidir.

## 2. Görsel model ve çarpışma modeli

`engineering/revf1/export_meshes.py` FreeCAD üçgenlemesiyle metre birimli OBJ üretir: gövde, iki tahrik tekerleği ve iki destek tekerleği. Montajın 920 nesnesinden büyük dış parçalar seçildi; gövde ağı yaklaşık 209 bin üçgen, tekerlek ağları yaklaşık 11,8 bin ve 4,5 bin üçgendir. `split_materials.py` her bağlantının ağını malzemeye göre ayırır; Gazebo renkleri URDF malzeme etiketlerinden gösterir. Bu RViz kurulumunda OBJ ağları nötr gri görüntülendi. STEP renkleri her parçada güvenilir şekilde taşınmadığından koyu gövde, metal, kauçuk, sensör ve vurgu renkleri yaklaşık atandı. Küçük bağlantı elemanları ve iç kablolar görsel ağa alınmadı.

FreeCAD 1.1 kurulu aynı WSL/Windows ortamında STEP ölçümü, kütle hesabı ve görsel ağlar `bash engineering/revf1/regenerate.sh` ile yeniden üretilebilir.

Fizikte CAD üçgenleri kullanılmaz. Gövdeye sade kutu çarpışmaları; tahrik ve destek tekerleklerine silindir çarpışmaları verilir. Bu, çok küçük CAD yüzeylerinin Gazebo temas çözümünü bozmasını önler. Ön ve arka destek için ayrı dönme (`caster_swivel_joint`) ve yuvarlanma (`support_wheel_joint`) eklemleri vardır. Başlangıçtaki dört zemin teması iki tahrik ve iki destek lastiğidir. CAD yaylı desteklerin esnekliği modellenmedi; bu nedenle tekerlek yük paylaşımı gerçeği temsil etmeyebilir.

## 3. Kütle, ağırlık merkezi ve atalet

`engineering/revf1/calculate_mass.py`, STEP montaj gruplarının hacim ve sınır kutularını kullanır. Alüminyum 2700, ABS 1050, kauçuk 1100 kg/m³ varsayıldı; batarya 5,5 kg, tahrik grubu başına 3 kg, güç modülleri 3 kg ve sensörler 0,4 kg **tahmin edildi**. Malzeme, üretici BOM'u ve gerçek parça tartıları STEP'te yoktur. Ayrıntılı girdiler `engineering/revf1/measurements/mass_model.json` içindedir.

Toplam yaklaşık kütle **28,92 kg**, CAD sisteminde tahmini ağırlık merkezi `(-25,1, -1,1, 141,6) mm` ve atalet diyagonali `(0,751, 0,881, 1,193) kg·m²` hesaplandı. Hareketli bağlantılara 2,4 kg tahrik lastiği ve 0,8 kg destek düzeni ayrıldı; `base_link` sabit kütlesi 25,72 kg, ağırlık merkezi `base_link` için `(-29, -1, 70) mm` ve yaklaşık diyagonal atalet `(0,572, 0,812, 0,980) kg·m²` olarak girildi. Sınır kutusundan atalet hesabı boşlukları hesaba katmaz; bunlar kalibrasyon hedefidir.

## 4. Yazılım zinciri

Gazebo `gz_ros2_control` tahrik eklemlerini hızla sürer. `diff_drive_controller` yarıçapı 0,080 m ve merkezler arası uzaklığı 0,520 m alır. Kinematikte tekerlek açısal hızları `ω_sol=(v−Ω·0,260)/0,080`, `ω_sağ=(v+Ω·0,260)/0,080` rad/s'dir. RevF1 profilinde |v| ≤ 0,40 m/s, |Ω| ≤ 0,90 rad/s; en kötü birleşik komutta hızlı tekerlek 7,925 rad/s ≈ 75,7 rpm olur. Önceki 0,5 m/s ve 1,0 rad/s sınırları birlikte 80 rpm sınıfı sürücüyü aşabilir. Gerçek firmware sınırı motor mili, redüksiyon ve enkoder doğrulamasıyla teyit edilmelidir.

`/cmd_vel` ve Nav2 giriş/çıkışı `geometry_msgs/msg/TwistStamped` türündedir. `drive` tekerlek odometrisini `/odometry/wheel` üstünden verir. EKF bu odometri ile `/imu/data` verisini birleştirir ve `odom → base_link` dönüşümünü üretir. Haritalamada SLAM Toolbox, kayıtlı haritada AMCL `map → odom` dönüşümünün tek sahibidir. `base_link → laser_link`, `camera_link`, `camera_optical_frame`, `imu_link` sabit dönüşümleri `robot_state_publisher` tarafından yayımlanır. Nav2 global costmap `map`, local costmap `odom` çerçevesindedir. Planner global yol, controller yerel hareket komutu üretir; collision monitor komutu engel yakınlığında durdurabilir. Bu zincirin mantığı Milestone 4 eğitim belgesinde ayrıntılandırılmıştır.

### Kod üzerinden kavramlar

- **EKF ve odometri:** [`fusion_drive.yaml`](../../src/smartdrive_simulation/config/fusion_drive.yaml) tahrik tekerleği odometrisini `/odometry/wheel` konusuna yönlendirir. [`ekf.yaml`](../../src/smartdrive_simulation/config/ekf.yaml) bu hız/poz kestirimini IMU açısal hızıyla birleştirir. Tekerlek kayarsa odometri sürüklenebilir; IMU dönüş kestirimini destekler, ancak tek başına mutlak dünya konumu vermez. `drive` içindeki tekerlek TF yayını kapalıdır; `odom → base_link` için tek kaynak EKF'dir.
- **TF2 ve sensörler:** `map → odom`, harita düzeltmesinin yavaş değişen bileşenidir; `odom → base_link`, yerel ve sürekli hareket kestirimidir. İkisini tek düğümün aynı anda yayımlaması çatışma oluşturur. [`smartdrive_revf1.urdf.xacro`](../../src/smartdrive_description/urdf/smartdrive_revf1.urdf.xacro) içindeki sabit sensör eklemleri `base_link` üzerinden yayınlanır. LiDAR verisi `laser_link` çerçevesinde geldiği için costmap, TF2 ile ışınları `map` veya `odom` çerçevesine taşır. Pasif destek eklemlerinin durumları da `joint_state_broadcaster` tarafından yayınlanır; böylece RViz robot ağını doğru konuma yerleştirir.
- **SLAM ve AMCL:** `mode:=mapping` seçilince [`factory.launch.py`](../../src/smartdrive_navigation/launch/factory.launch.py) SLAM Toolbox'ı başlatır. LiDAR ışınları ile EKF'nin yerel hareketi eşleştirilip dolu/boş hücre haritası ve `map → odom` üretilir. Harita `map_saver_cli` ile PGM+YAML olarak saklanır. `mode:=navigation` seçilince harita sunucusu bu dosyayı okur; AMCL lazer gözlemleriyle robotun haritadaki olasılıksal pozunu bulup `map → odom` üretir. SLAM ile AMCL aynı dönüşümün eşzamanlı sahibi yapılmaz.
- **Global ve local costmap:** [`nav2.yaml`](../../src/smartdrive_navigation/config/nav2.yaml) global costmap'i `map` çerçevesinde statik harita, canlı LiDAR engeli ve şişirme katmanıyla kurar. Local costmap `odom` çerçevesinde robot çevresinde kayan 4 × 4 m penceredir. [`revf1_footprint.yaml`](../../src/smartdrive_navigation/config/revf1_footprint.yaml) dış sınır + güvenlik payını çarpışma hesabına verir; dar koridorda yolun geçerli olup olmadığı bu geometriye bağlıdır.
- **Planner, controller ve davranış ağacı:** `NavfnPlanner` global costmap üstünde hedefe rota çıkarır. `RegulatedPurePursuitController` bu rotayı takip etmek için damgalı doğrusal/açısal komut üretir; lokal costmap ve çarpışma tahminini dikkate alır. [`navigate.xml`](../../src/smartdrive_navigation/behavior_trees/navigate.xml) hedef takibi, yeniden planlama ve hata durumlarının yürütülme sırasını tanımlar. `collision_monitor` LiDAR akışı kesildiğinde komutu durdurur. Son komut `ros2_control` diferansiyel sürücüsüne gider.

RevF1 Nav2 footprint'i CAD yarı boyları 326 × 277,5 mm üstüne 20 mm güvenlik payı ekler; ek `footprint_padding` 20 mm'dir. Bu ayarlar dar geçitlerde uygunluğu belirler. Ön LiDAR, üretici [UST-10LX özelliklerine](https://www.hokuyo-usa.com/products/lidar-sensors/ust-10lx) göre 270° ve 10 m olarak ayarlandı; simülasyon 10 Hz ve 1081 örnek kullanır. Kamera RGB yatay görüşü [OAK-D Lite ürün bilgisindeki](https://checkout.luxonis.com/products/oak-d-lite-1) 69° değere göre ayarlandı. Kamera simülasyonu tek RGB görüntüsüdür; stereo derinlik ve cihaz üzerindeki algılama çalışmaları yapılmadı. LiDAR yüksekliği 385 mm olduğundan daha alçak bir engel ışın düzleminin altında kalabilir; collision monitor bu engeli göremez. Fiziksel robot için alçak engel sensörü ayrıca gerekir.

## 5. Çalıştırma

Aşağıdaki komutlarda proje kökü çalışma dizinidir. Bu makinedeki yerel Jazzy kurulumunu ve workspace'i açın:

```bash
source build/navigation/env.bash
source build/navigation/ros-install/local_setup.bash
```

Gazebo ile SLAM ve RViz:

```bash
ros2 launch smartdrive_navigation factory.launch.py mode:=mapping robot_variant:=revf1 headless:=false rviz:=true
```

Yalnızca RevF1 CAD/URDF modelini RViz'de incelemek için:

```bash
ros2 launch smartdrive_description display.launch.py robot_variant:=revf1
```

Haritayı kaydetme:

```bash
ros2 run nav2_map_server map_saver_cli -f /tmp/revf1_factory --ros-args -p use_sim_time:=true -p map_subscribe_transient_local:=true
```

Kaydedilmiş harita, AMCL ve Nav2:

```bash
ros2 launch smartdrive_navigation factory.launch.py mode:=navigation robot_variant:=revf1 map:=/tmp/revf1_factory.yaml headless:=false rviz:=true
```

RViz'de **2D Goal Pose** ile bir hedef seçin. `map → odom → base_link` ve `/scan`, `/odometry/filtered`, `/navigation/cmd_vel` konularını izleyin. Otomatik gerçek Gazebo doğrulama komutları:

```bash
SMARTDRIVE_ROBOT_VARIANT=revf1 bash tools/navigation/run_headless.sh build/navigation/validation-revf1 all
bash tools/revf1/run_drive_check.sh build/navigation/validation-revf1-drive
```

### WSLg üzerinde düşük Gazebo FPS'i

Bu makinede varsayılan OpenGL çizicisi `llvmpipe` (CPU) olarak ölçüldü. RevF1 sahnesinde fizik gerçek zaman oranı çoğunlukla 1,0 civarında kaldı, fakat GUI çizimi CPU'yu yoğun kullandı. `GALLIUM_DRIVER=d3d12` ile NVIDIA GPU seçildi; varsayılan OGRE2 GUI bu sürücü yolunda çöktü. Aşağıdaki **OGRE1 GUI** seçeneği gerçek Gazebo koşusunda açıldı ve 30 saniyeden uzun süre çalıştı. GPU kullanımı görüldü; GUI FPS artışı sayısal olarak ölçülmedi.

```bash
source build/navigation/env.bash
source build/navigation/ros-install/local_setup.bash
GALLIUM_DRIVER=d3d12 MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA \
  ros2 launch smartdrive_navigation factory.launch.py \
  mode:=mapping robot_variant:=revf1 headless:=false rviz:=false gui_render_engine:=ogre
```

Önce Gazebo penceresini tek başına açın; RViz gerekirse sonradan ekleyin. OGRE1 yalnızca GUI çizicisini değiştirir; Gazebo sunucusu LiDAR ve kamera için OGRE2 kullanır. WSLg/GPU sürücüsü değişirse bu yolu yeniden doğrulayın. [WSLg'nin D3D12 hızlandırma açıklaması](https://github.com/microsoft/wslg#opengl-accelerated-rendering-in-wslg).

## 6. Isaac Sim aktarımı

Kaynak STEP milimetredir; ROS URDF ve OBJ ağları **metredir**. Eksenler +X ileri, +Y sol, +Z yukarıdır. `base_link` orijini tahrik aksı yüksekliğindedir. OBJ yerel link koordinatları `src/smartdrive_description/meshes/revf1/` içindedir; renkler URDF malzeme etiketlerindedir. Çarpışmalar URDF ilkel geometrilerindedir; OBJ'yi otomatik collision kaynağı yapmayın. İki tahrik eklemi hız kontrollüdür; destek tekerleklerinin dönüş ve yuvarlanma eklemleri pasif bırakılır. Kütle/ataletler URDF'dedir; kamera, IMU ve LiDAR çerçeveleri de URDF'de tanımlıdır. Gazebo `<sensor>` etiketleri Isaac içinde kendiliğinden gerçek RTX LiDAR veya RGB sensör işlevi sağlamaz; bu sensörleri Isaac tarafında aynı çerçevelere ayrıca bağlayın.

Tekrarlanabilir aktarım:

1. Jazzy ve workspace'i kaynaklayın; `python3 tools/revf1/prepare_isaac.py build/revf1/isaac` çalıştırın. Bu komut Gazebo ve ros2_control eklentilerini çıkarır, URDF'yi ve tüm renkli OBJ görsellerini tek dizine kopyalar, mesh URI'lerini bu dizinin mutlak yoluna çevirir ve `manifest.json` üretir. Başka bir makinede taşındıktan sonra komutu o makinede yeniden çalıştırın.
2. `check_urdf build/revf1/isaac/smartdrive_revf1.urdf` ile bağlantıları doğrulayın.
3. Isaac Sim'de **File > Import** ile URDF'yi açın; mobil robot seçeneğini, URDF collision geometrilerini, metre birimini ve Z yukarı eksenini kullanın. Üretilen USD'yi kaydedin. [NVIDIA URDF Importer belgeleri](https://docs.isaacsim.omniverse.nvidia.com/latest/importer_exporter/import_urdf.html).
4. Tahrik eklemlerine velocity drive verin, iki destek eklemini pasif serbest bırakın; çarpışma şekillerinin zemine temasını ve kütle/ataletlerini sahnede inceleyin. `laser_link` üzerinde 270° / 10 m LiDAR, `camera_optical_frame` üzerinde 69° RGB kamera ve `imu_link` üzerinde IMU ekleyin.
5. USD'de ilk simülasyonda dört temas, ileri/geri/dönüş, odometri ve TF'yi yeniden test edin. **Isaac Sim kurulumu veya USD doğrulaması bu teslimatta yapılmadı.**

## 7. Simülasyon ile fiziksel doğrulamanın sınırı

Gazebo koşuları CAD'den türetilmiş geometri, tahmini kütle ve sentetik sensörlerle yapılır. Bunlar gerçek tekerlek yükü, destek yayı, sürtünme katsayısı, motor torku, kamera kalibrasyonu, LiDAR ışın yüksekliği veya firmware zamanlaması ölçümü değildir. Fiziksel robottan ölçülen kütle, ağırlık merkezi, motor mili hızı, desteklerin temas yükü, sensör dış parametreleri ve güvenli durma mesafesi girilmeden bu sonuçlar saha kabulü sayılmamalıdır.
