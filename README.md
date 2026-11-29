# SmartDrive

ROS 2 Jazzy ve Gazebo Harmonic üzerinde geliştirilen eğitim amaçlı diferansiyel tahrikli AMR projesi. Bu milestone fiziksel modelin Xacro ile kurulmasını, RViz'de gösterilmesini ve Gazebo Sim'e eklenmesini kapsar. Motor kontrolü, sensör sürücüleri, Nav2 ve SLAM bu aşamada yoktur.

## Gereksinimler

- ROS 2 Jazzy
- Gazebo Harmonic / Gazebo Sim 8
- `xacro`, `robot_state_publisher`, `joint_state_publisher_gui`, `rviz2`, `ros_gz_sim`, `ros_gz_bridge`

Bu workspace'te ROS 2 ve simülasyon araçları zaten bulunduğundan sistem paketlerine dokunulmadı.

## Derleme

```bash
cd ~/smartdrive_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## RViz'de görüntüleme

```bash
source /opt/ros/jazzy/setup.bash
cd ~/smartdrive_ws
source install/setup.bash
ros2 launch smartdrive_description display.launch.py
```

Bu launch dosyası Xacro'yu URDF'e çevirir, `robot_state_publisher`, mafsal değerlerini görselleştiren `joint_state_publisher_gui` ve projeye özel RViz görünümünü açar.

## Gazebo Sim'de çalıştırma

Bu launch kendi Gazebo Sim örneğini başlatır. Aynı `smartdrive_world` dünya adına sahip başka bir Gazebo örneği açıksa önce onu kapat; ROS-Gazebo create servisi hangi simülasyona ekleme yapacağını ayırt edemeyebilir.

```bash
source /opt/ros/jazzy/setup.bash
cd ~/smartdrive_ws
source install/setup.bash
ros2 launch smartdrive_simulation simulation.launch.py
```

Gazebo'daki modeli RViz'de de görmek için ikinci bir terminalde:

```bash
source /opt/ros/jazzy/setup.bash
cd ~/smartdrive_ws
source install/setup.bash
ros2 launch smartdrive_description display.launch.py use_sim_time:=true start_robot_state_publisher:=false
```

Bu kullanım, simülasyonla birlikte RViz açmak içindir; `robot_state_publisher` zaten simülasyon launch'ında başlatıldığından bu örnekte tekrar başlatılmaz.

Gazebo launch'ı yalnızca `/clock` konusunu ROS'a köprüler. RViz'deki mafsal GUI'si yalnızca RViz TF ağacındaki tekerlek konumlarını değiştirir; Gazebo'daki tekerlekleri sürmez. Gazebo modeli bu milestone'da tahrik komutu almadan, yerçekimi altında pasif kalır.

## Fiziksel model varsayımları

Koordinatlar REP 103 düzenindedir: `+X` robotun önü, `+Y` robotun solu, `+Z` yukarıdır. Ana gövde dış ölçüsü 0.60 × 0.40 × 0.16 m'dir. Tekerlekler gövdenin biraz dışına taşar; jantlar ve lastikler dahil toplam genişlik yaklaşık 0.46 m olur.

| Özellik | Başlangıç değeri |
| --- | ---: |
| Ana gövde kütlesi | 20.0 kg |
| Tahrik tekerleği kütlesi | 1.20 kg × 2 |
| Destek bilyesi kütlesi | 0.25 kg |
| Toplam modellenen kütle | yaklaşık 22.65 kg |
| Tekerlek yarıçapı / kalınlığı | 0.080 m / 0.035 m |
| Tahrik tekerlekleri arası mesafe | 0.420 m |
| Tekerlek aksı | `base_link`'e göre z = −0.095 m |
| Destek bilyesi temas noktası | x = −0.245 m, y = 0 m |
| Hedef temas düzlemi | `base_link`'e göre z = −0.175 m |
| Varsayılan `base_link` spawn yüksekliği | z = 0.178 m |

`base_link` kütle merkezi yaklaşık gövde ortasındadır. `base_footprint` zemine izdüşüm yapan sabit bir TF çerçevesidir ve `base_link`'in altındadır. Tabanın inertia değeri 0.56 × 0.36 × 0.14 m eşdeğer kutu için `I = m/12 × (karşılıklı iki kenarın kareleri toplamı)` ile; tekerlek değerleri silindir, destek bilyesi ise dolu küre yaklaşımıyla hesaplandı. Batarya, motorlar ve boş yük platformu 20 kg'lık ana kütleye dahil varsayıldı. Bu değerler üretici verisi değil, başlangıç simülasyon tahminleridir.

İki tahrik tekerleği x = 0.010 m'de, destek bilyesi x = −0.245 m'de yer alır. Bu üç temas, gövde ortasına yakın kütle merkezi için üçgen bir destek alanı oluşturur. Bilye yüksekliği ile `base_footprint` TF dönüşümü Xacro özelliklerinden türetilir. Launch dosyasındaki `base_link` spawn z değeri 0.178 m'dir; ilk temas yüksekliği 0.175 m'den 3 mm yukarıda başlar. Ana kabuğun görsel alt yüzeyi zeminden yaklaşık 95 mm yukarıdadır.

Tekerlekler için temas sürtünmesi 1.2, destek bilyesi için 0.05 olarak yaklaşık değerlerle başlatıldı. Bunlar kaplama malzemesi testiyle ölçülmüş değerler değildir. SDF dönüştürmesinde link başına sürtünme uzantısının collision geometrisine uygulanması için tekerlek ve bilye collision şekilleri isimlendirilmeden bırakıldı; dönüştürülmüş SDF'de değerlerin yer aldığını kontrol et. Görsel detaylar (jant cıvataları, ışık lensleri, sensör bağlantı plakaları) basit link görselleridir; lastik, gövde, platform, tampon ve destek bilyesinin ayrı sade collision geometrileri vardır. Işık lensleri yanmaz; LiDAR ve kamera montajı cihaz veya sensör eklentisi içermez.

## Paket yapısı

- `src/smartdrive_description`: tekrar kullanılabilir Xacro bileşenleri, RViz konfigürasyonu ve `display.launch.py`.
- `src/smartdrive_simulation`: hafif Gazebo dünyası ve `simulation.launch.py`.
- `backups/milestone1/smartdrive.urdf.xacro.pre_milestone1`: değiştirilmeden saklanan ilk model.
- `PROGRESS.md`: aşama durumu ve gerçek doğrulama sonuçları.

## Öğrenme egzersizi

`urdf/smartdrive.urdf.xacro` içindeki `wheel_radius` değerini 0.080 m'den 0.085 m'ye çıkar. Xacro'yu yeniden üretip `left_wheel_joint` ve `support_ball_joint` z konumlarını karşılaştır. Yeni `base_link` yüksekliğinin 0.180 m olduğunu hesapla ve `simulation.launch.py` içindeki `spawn_z` değerini 0.183 m yap. Bu değişiklik, tekerlek yarıçapı değiştiğinde üç temasın aynı düzlemde kalması ile fizik spawn yüksekliğinin ilişkisini görünür kılar. Fiziksel değişiklikleri yaptıktan sonra workspace'i tekrar derle.

## Bilinen kapsam sınırları

- Tekerlek mafsalları pasiftir; motor, `ros2_control` ve hareket komutu yoktur.
- Durum ışıkları yalnızca renklendirilmiş geometri olarak gösterilir.
- LiDAR ve kamera için yalnızca montaj yerleri bulunur; sensör veya veri köprüsü yoktur.
- Kütle, inertia ve sürtünme değerleri başlangıç tahminidir; gerçek donanım seçilince ölçülüp güncellenmelidir.

Sonraki uygun adım, motor ve sürücü varsayımları netleşince tekerlekleri `ros2_control` diferansiyel tahrik denetleyicisine bağlamaktır. Bu aşamada Nav2, SLAM, STM32, PID veya ABB entegrasyonu yapılmamıştır.
