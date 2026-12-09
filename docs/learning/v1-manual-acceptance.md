# SmartDrive V1 manuel kabul rehberi

Bu rehber RevF1 simülasyon prototipini kullanıcıyla birlikte adım adım doğrulamak içindir. Aşağıdaki **14 manuel kabul adımı bekliyor**. Daha önceki otomatik veya operatör betiğiyle alınan sonuçlar ayrı rapordadır. Her adım için tarih, kullanılan backend, gözlem, ekran görüntüsü ve log yolunu kaydedin. Sonucu **Geçti**, **Başarısız** veya **Bloklu** olarak işaretleyin. Sorun çıktığında bir sonraki adıma geçmeden önce komut, hata ve ilgili log satırlarını ChatGPT ile paylaşın. Yerel API anahtarlarını ve `.env` içeriğini paylaşmayın.

## Terminal düzeni

Tüm Bash komutları depo kökünden, Ubuntu 24.04 veya WSL2’de çalıştırılır. Pencereleri **Simülasyon**, **Gateway**, **ROS gözlem** ve **Servisler** diye adlandırın. Gazebo profili domain **64**, API **8084**, web **3004** kullanır. Isaac profili domain **65**, API **8085**, web **3005** kullanır. Compose projeleri, PostgreSQL hacimleri ve operatör anahtarları ayrıdır. Önce [temiz kurulumu](v1-clean-install.md) tamamlayın.

Başlatıcı varsayılan olarak `build/clean/install` kullanır. Mevcut makinede yerel bağımlılık kurulumu henüz tamamlanmadıysa, eski ve çalıştığı doğrulanmış overlay’i kullanmak istediğiniz **her ROS terminalinde** `export SMARTDRIVE_ACCEPT_LEGACY=1` ayarlayın. Bu seçim temiz kurulum doğrulamasına dahil edilmez. WSLg veya masaüstü gösterimi yoksa `SMARTDRIVE_GUI=0` ile Gazebo’yu başsız çalıştırın ve ilgili görsel adımları bloklu işaretleyin.

## 1. CAD ve mekanik montaj

**Amaç.** RevF1 STEP ile simülasyon geometrisinin boyut ve bileşen tutarlılığını inceleyin.

**Uygulama ve işlem.** STEP destekleyen CAD görüntüleyicide montajı açın. Gövde zarfını, iki tahrik tekerini, iki destek tekerini ve sensör montajlarını karşılaştırın. Teker yarıçapı 80 mm, iz 520 mm, dış zarf yaklaşık 652 × 555 × 419 mm olmalı. ROS gözlem terminalinde CAD türevini doğrulayın.

```bash
python3 tools/revf1/prepare_dashboard.py --check
```

**Kabul.** STEP açılır, parçalar seçilebilir, ölçüler referansla tutarlıdır ve türetilmiş GLB/manifest kontrolü geçer. Eksik parça, açıklanamayan ölçü farkı veya varlık kontrol hatası başarısızlıktır. Ön desteğin yer temasını görüntüye bakarak onaylamayın. [STEP](../../engineering/revf1/source/SD-V1_RevF1_Integrated.step) · [Kütle varsayımları](../../engineering/revf1/measurements/mass_model.json) · [CAD ve simülasyon notları](milestone-04c-revf1.md)

## 2. Elektronik bileşenler ve şema

**Amaç.** Dokümandaki güç, sürücü, motor, STM32 ve enkoder bağlantılarını eşleyin.

**Uygulama ve işlem.** Tarayıcıda şemayı açın. BOM satırlarından elemanları ve besleme gruplarını bulun. Kablo uçlarını ve yönleri destekleyici CSV ile karşılaştırın. Fiziksel montaj ve enerji verme bu adımın kapsamı dışındadır.

```bash
head -n 8 engineering/mechatronics/design/bom.csv
head -n 8 engineering/mechatronics/design/wiring.csv
```

**Kabul.** Bileşen kimlikleri ve bağlantı uçları izlenebilir. BELİRSİZ veya aday parçaları not edin. Çelişkili uç adları ve eksik bağlantılar çözülmeden bu adımı geçmeyin. [Bağlantı şeması](figures/mechatronics/wiring.svg) · [BOM](../../engineering/mechatronics/design/bom.csv) · [Kablo listesi](../../engineering/mechatronics/design/wiring.csv) · [FMEA](../../engineering/mechatronics/design/fmea.csv)

## 3. STM32 firmware ve motor kontrolü

**Amaç.** Temiz firmware CTest ve sanal seri hat üzerinden komut, geri bildirim ve yeniden etkinleştirme davranışını gözlemleyin.

**Uygulama ve işlem.** Firmware derlemesini yerel eğitim dosyasını içermeyen temiz izlenen kaynakla çalıştırın. Daha sonra ilk terminalde emülatörü açın. İkinci ve üçüncü terminallerde ROS ortamını kaynaklayıp yalnız emülatöre ayrılan domain 66’yı kullanın.

```bash
mkdir -p build/acceptance
firmware_work="$(mktemp -d "$PWD/build/acceptance/firmware-release.XXXXXX")"
git archive HEAD firmware | tar -x -C "$firmware_work"
cmake -S "$firmware_work/firmware" -B "$firmware_work/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$firmware_work/build" --parallel 2
ctest --test-dir "$firmware_work/build" --output-on-failure --no-tests=error
# Terminal 1
tools/run_acceptance.sh emulator
# Terminal 2, önce ayrı bir ROS kabuğu açın
tools/run_acceptance.sh gazebo shell
export ROS_DOMAIN_ID=66
ros2 launch smartdrive_control hardware.launch.py serial_port:="$PWD/build/acceptance/emulator/serial"
# Terminal 3, ayrı bir ROS kabuğunda domain 66'yı ayarlayın
tools/run_acceptance.sh gazebo shell
export ROS_DOMAIN_ID=66
python3 tools/hardware/integration_test.py --control-socket build/acceptance/emulator/control.sock \
  --report build/acceptance/manual-stm32.json
```

**Kabul.** CTest 17/17. Emülatör entegrasyon raporunda komut, diagnostik ve arıza sonrası yeniden etkinleştirme senaryoları beklenen sonucu verir. Sessiz seri port, beklenmedik otomatik hareket veya başarısız senaryo ret sebebidir. `build/acceptance/emulator/events.jsonl` ve sürücü terminalini inceleyin. [Firmware ve donanım arayüzü](milestone-04d-hardware.md)

## 4. ROS 2 node, topic ve TF

**Amaç.** Bir Gazebo haritalama oturumunda sensörlerden TF’ye kadar ROS grafiğini doğrulayın.

**Uygulama ve işlem.** Simülasyon terminalinde ilk oturumu, ROS gözlem terminalinde aynı domain’i açın.

```bash
# Simülasyon
tools/run_acceptance.sh gazebo mapping
# ROS gözlem
tools/run_acceptance.sh gazebo shell
ros2 node list
ros2 topic list
ros2 topic echo /smartdrive/backend --qos-durability transient_local --once
ros2 run tf2_ros tf2_echo odom base_link
```

**Kabul.** Gazebo kimliği, `robot_state_publisher`, `ekf_filter_node`, `slam_toolbox` ve köprü düğümleri görülür. TF sürekli ve sonlu değerlerle gelir. Domain uyumsuzluğu, çift TF yayıncısı ve kalıcı transform hatası varsa oturumu düzeltin. [Fabrika launch](../../src/smartdrive_navigation/launch/factory.launch.py) · [EKF](../../src/smartdrive_simulation/config/ekf.yaml)

## 5. Gazebo manuel sürüş

**Amaç.** RevF1’in düşük hızda ileri, geri, yerinde dönme ve durma davranışını görün.

**Uygulama ve işlem.** Gazebo ve RViz açıkken haritalama oturumunu sürdürün. Ayrı terminalde klavye sürüşü başlatın. Boş alanda önce kısa ileri ve geri hareket, sonra yerinde dönüş yapın. Teleop yardımında belirtilen dur tuşunu kullanın, hızın sıfıra yaklaştığını görün.

```bash
tools/run_acceptance.sh gazebo teleop
```

**Kabul.** Komut yönleri sahnede doğru, durduktan sonra robot ilerlemiyor. Navigasyon oturumu ile klavye sürüşü aynı anda açılmaz. Yanlış yön veya duramama halinde `/cmd_vel`, teker odometrisi ve Gazebo logunu inceleyin. [Sürüş sınırları](../../src/smartdrive_control/config/drive.yaml)

## 6. LiDAR, IMU, kamera ve EKF

**Amaç.** Sensör verisinin doğru frame’lerde geldiğini ve EKF çıktısının hareketi izlediğini kontrol edin.

**Uygulama ve işlem.** ROS gözlem terminalinde birer örnek alın. RViz’de LaserScan ve Image katmanlarını açın. `/scan` için LaserScan, `/camera/image_raw` için Image seçin. Robot durağanken ve kısa bir dönüşte karşılaştırın.

```bash
ros2 topic echo /scan --qos-reliability best_effort --once
ros2 topic echo /imu/data --qos-reliability best_effort --once
ros2 topic echo /camera/image_raw --field header --qos-reliability best_effort --once
ros2 topic echo /odometry/filtered --once
ros2 run tf2_ros tf2_echo base_link laser_link
```

**Kabul.** Duvarlar LiDAR’da görünür, kamera simülasyon sahnesini gösterir, dönüş IMU ve EKF’de izlenir. Düzenli veri kaybı, yanlış frame veya canlı hareketle uyuşmayan odometri başarısızlıktır. [Sensör köprüsü](../../src/smartdrive_simulation/config/revf1_sensor_bridge.yaml) · [Önceki RevF1 görüntüleri](results/revf1/report.md)

## 7. SLAM ve haritalama

**Amaç.** Yeni haritayı kaydetmek ve kayıtlı fabrika kanıtlarını korumak.

**Uygulama ve işlem.** Haritalama oturumunda ulaşılabilir koridorları düşük hızla dolaşın. Başlangıç bölgesine dönün ve robot sabitken haritayı ayrı dosyaya alın.

```bash
mkdir -p build/acceptance/maps
ros2 run nav2_map_server map_saver_cli -f "$PWD/build/acceptance/maps/manual-factory" \
  --ros-args -p use_sim_time:=true -p map_subscribe_transient_local:=true -p save_map_timeout:=20.0
```

**Kabul.** YAML ve görüntü dosyası oluşur. Duvarlar ve raflar okunabilir, rota üzerindeki gezilmiş koridor açıktır. Boş dosya, zaman aşımı, geniş görünmeyen alanlar ve tutarsız engeller blok veya ret olarak kaydedilir. Teleop’u, sonra haritalama terminalini Ctrl+C ile kapatın. [SLAM yapılandırması](../../src/smartdrive_navigation/config/slam.yaml)

## 8. AMCL ve Nav2 otonom navigasyon

**Amaç.** Kayıtlı harita, konum tahmini ve otonom hedef davranışını gözlemleyin.

**Uygulama ve işlem.** Simülasyon terminalinde ayrılmış navigasyon oturumuna geçin. Varsayılan test haritasıyla başlayın. Yeni haritayı test etmek için mutlak YAML yolunu `SMARTDRIVE_MAP` ile verin ve başlangıç koordinatlarını haritayla karşılaştırın.

```bash
tools/run_acceptance.sh gazebo nav
# Ayrı ROS gözlem kabuğu
ros2 lifecycle get /bt_navigator
ros2 run tf2_ros tf2_echo map base_link
ros2 action info /navigate_to_pose
```

RViz’de gerekirse **2D Pose Estimate** ile doğru doğuş pozu ve yönünü seçin. Boş koridorda **Nav2 Goal** ile hedef verin.

**Kabul.** AMCL robotu haritaya oturtur, aktif path görünür, Nav2 hedefte başarı bildirir ve robot durur. Yanlış başlangıç pozu, geçersiz path, ilerleme hatası veya çarpışmayı kaydedin. [Nav2 yapılandırması](../../src/smartdrive_navigation/config/nav2.yaml) · [Navigasyon rehberi](milestone-04-navigation.md)

## 9. Engel, yeniden planlama ve iptal

**Amaç.** Aktif rotada yeni engeli ve iptal sonrası gerçek simülasyon hızını gözlemleyin.

**Uygulama ve işlem.** Gazebo ve RViz’de robotu önce batı istasyonuna gönderin. Doğuya ilerlerken Gazebo GUI’de küçük kutuyu robotun güvenli biçimde önünde, koridor ortasında yerleştirin. Kutuyu robotun üstüne veya hedef hücresine koymayın. RViz’de LaserScan, global costmap ve planı birlikte izleyin. Ayrı kısa hedefte **Cancel** kullanın. ROS gözlem terminalinde hız ve action durumunu izleyin.

```bash
ros2 topic echo /odometry/filtered --field twist.twist
ros2 action info /navigate_to_pose
```

**Kabul.** Engel costmap’te görünür, rota güvenli biçimde değişir veya erişim yoksa robot durarak hata bildirir. İptal ardından hareket durur. Robotun kutuyu geçmeden içinden hareket etmesi, çarpışma veya iptal sonrası hareket ret sebebidir. Aralıklı yeniden planlama hatasını tarih, kutu konumu ve Nav2 log satırlarıyla saklayın. Bu adımdan sonra temiz fabrika için Gazebo oturumunu yeniden açın. [Engel probu](../../tools/navigation/validate.py) · [Bilinen sonuçlar](results/v1-release/closure/report.md)

## 10. Isaac Sim ve RTX sunumu

**Amaç.** Isaac 6.2’nin ayrı ROS backend’ini ve görsel sunum sahnesini inceleyin.

**Uygulama ve işlem.** Windows’ta kurulu Isaac klasöründeki `isaac-sim.bat` dosyasını açın. **File → Open** ile `build/closure/showcase/scene/showcase.usda` dosyasını açın. Bu sahne yerelde yoksa Windows PowerShell’de depo kökünden `.\tools\isaac\showcase.ps1 -Width 1920 -Height 1080` ile üretin. Görsel uygulamayı kapatın ve gerçek navigasyon backend’i için WSL terminallerini kullanın.

```bash
tools/run_acceptance.sh isaac dds
# Yeni Simülasyon terminali, BACKEND_READY bekleyin
tools/run_acceptance.sh isaac sim
# Ayrı ROS/Nav2 terminali
tools/run_acceptance.sh isaac nav
# Ayrı ROS gözlem terminali
tools/run_acceptance.sh isaac shell
ros2 topic echo /clock --once
ros2 topic echo /scan --qos-reliability best_effort --once
ros2 lifecycle get /bt_navigator
```

**Kabul.** RTX viewport gerçek CAD modeli gösterir. Ayrı fizik sahnesinde saat, tarama ve Nav2 aktif durumu ulaşır. VRAM, DDS veya progress hatası varsa kaynak logu ve son pozu kaydedin. Bilinen alçak engel haritası Isaac varsayılanıdır. Düşük çözümlü başsız Isaac komutu RGB yayınını kapatır. [Isaac rehberi](milestone-05-isaac-sim.md) · [Gerçek RTX görünümü](figures/v1-release/closure/factory.png)

## 11. Mission Control uçtan uca taşıma

**Amaç.** Operatör kontrolüyle pickup, yükleme, dropoff ve boşaltma zincirini doğrulayın.

**Uygulama ve işlem.** Kullanacağınız backend’de Nav2 açıkken servisleri ve gateway’i farklı terminallerden başlatın. Önce Gazebo için yapın, sonra Isaac ile ayrı proje ve tarayıcı oturumunda tekrar edin.

```bash
tools/run_acceptance.sh gazebo services
tools/run_acceptance.sh gazebo gateway
# Isaac oturumunda bunun yerine
tools/run_acceptance.sh isaac services
tools/run_acceptance.sh isaac gateway
```

Gazebo paneli **127.0.0.1:3004**, Isaac paneli **127.0.0.1:3005**. Kullanılan profilin `build/acceptance/profiles/<backend>/.env` dosyasını yerelde açıp operatör anahtarıyla oturum açın. Bekleyen eski işleri inceleyin. Panelde robotu etkinleştirin. Batı yükleme ve doğu teslimat görevi girin. Varışlardan sonra **Yüklemeyi onayla** ve **Boşaltmayı onayla** düğmelerini kullanın.

**Kabul.** Görev bir kez atanır, onay beklerken araç ilerlemez, tamamlanma kaydı ve süre geçmişte görünür. Durum atlama, boşaltma öncesi tamamlanma veya yanlış backend ret sebebidir. [Gateway](../../mission-control/gateway/mission_gateway.py) · [İş akışı](../../mission-control/server/MissionControl.Api/MissionCoordinator.cs)

## 12. PostgreSQL, canlı telemetri ve diagnostik

**Amaç.** Kayıt kalıcılığını ve bağlantı kaybının hareketi yeniden başlatmadığını doğrulayın.

**Uygulama ve işlem.** Tamamlanan görev kimliğini ve zamanını kaydedin. Telemetri ve diagnostik sekmelerini açıp ROS verisiyle karşılaştırın. Boşta ve devre dışı iken gateway terminalini Ctrl+C ile kapatın. Panelde OFFLINE durumunu bekleyin. Servisleri profilde durdurup yeniden açın, geçmişe bakın. Gateway’i yeniden açıp düğmenin etkinleştirme istediğini doğrulayın. Aktif bağlantı kaybını deneyecekseniz bunu boş test sahnesi ve yeni görevle ayrı yapın.

```bash
tools/run_acceptance.sh gazebo status
tools/run_acceptance.sh gazebo logs
tools/run_acceptance.sh gazebo stop
tools/run_acceptance.sh gazebo services
tools/run_acceptance.sh gazebo gateway
```

Isaac profili için aynı komutlarda `gazebo` yerine `isaac` kullanın.

**Kabul.** Görev ve olay zamanları PostgreSQL’de kalır. Pose/yön, route ve gerçek ölçülen hız güncellenir. Batarya ve akım alanı mevcut değil görünür. Bağlantı kaybı ardından yeniden etkinleştirme olmadan hareket olmamalı. Görev kaybı, farklı backend kimliği veya kendiliğinden hareket ret sebebidir. [Ölçümlü duruş ve bağlantı kaybı kayıtları](results/mission-control/report.md)

## 13. Profesyonel 3B arayüz

**Amaç.** Operasyon iş akışını ve erişilebilir veriyi masaüstü ve mobil görünümde denetleyin.

**Uygulama ve işlem.** Canlı tarayıcıda 1440×900 ve 1920×1080 boyutları açın. Mobil için geliştirici araçlarında dar ekran seçin. Robotu, istasyonları, sağ sekmeleri, sol menüyü ve alt kayıtları tek tek seçin. 2B/3B, tam ekran, üstten, izometrik, takip, serbest görünüm ve kalite değişimini deneyin. Canlı görev varsa poz, yön ve rota görünümünü karşılaştırın.

**Kabul.** Sahne gerçek RevF1 CAD’i yükler. Kamera ve sekmeler çalışır, rota aktif istasyonla eşleşir, mobil yatay taşmaz, WebGL yoksa 2B açılır. Sahte hız, okunamayan kontroller veya yüklenmeyen GLB’yi kaydedin. Tarayıcı Console ve Network sekmelerini inceleyin. [Canlı Gazebo paneli](figures/v1-release/closure/gazebo-mission.png) · [Sahne kodu](../../mission-control/web/src/Factory3D.tsx)

## 14. Kapatma ve yeniden başlatma

**Amaç.** Uygulamaları süreç bırakmadan kapatmak ve geçmişi korumak.

**Uygulama ve işlem.** Teleop varsa durdurun. Panelde varsa aktif görevi iptal edip robotu devre dışı bırakın. Simülasyonda hızın sıfıra indiğini görün. **Gateway** terminalini, sonra **Nav2/Gazebo** terminalini Ctrl+C ile kapatın. Isaac kullanıldıysa **Isaac backend** penceresini veya terminalini kapatın ve `/clock` akışının sona erdiğini kontrol edin. GUI Isaac sunum oturumunu da kapatın. Emülatör kontrolcüsünü emülatörden önce kapatın. Servisler terminalinde sadece ilgili profilleri durdurun.

```bash
tools/run_acceptance.sh gazebo stop
tools/run_acceptance.sh isaac stop
tools/run_acceptance.sh gazebo status
tools/run_acceptance.sh isaac status
```

**Kabul.** İlgili süreçler sonlanır ve Compose servisleri durmuş görünür. PostgreSQL hacmi tutulur. Yeniden başlatmada geçmiş görülebilir ve gateway bağlıyken dahi operatör robotu yeniden etkinleştirene kadar hareket başlamaz. Başlatıcı ikinci gateway’i ya da açık iş bulunan profilde otomatik kaydı reddeder. Engellenen durumda başka süreci topluca sonlandırmadan önce hangi terminale ve profile ait olduğunu belirleyin. [Başlatıcı](../../tools/run_acceptance.sh)

## Yayın kapısı

Her adım için kullanıcı kararı ve varsa kanıt yolu kaydedildikten sonra V1 yayımlama kararı verilir. Fiziksel kabul ve bilinen açık mühendislik konuları ayrı takip edilir. Proje sahibi lisans ile sürüm numarası kapsamını belirler. Daha sonra resmi release ve etiket ayrı onaylanır. [Yayın notu taslağı](v1-release-notes-draft.md) · [Otomatik doğrulama ve açık sonuçlar](results/v1-release/manual-preparation/report.md)
