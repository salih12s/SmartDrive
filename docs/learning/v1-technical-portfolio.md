# SmartDrive V1 — teknik portföy ve mülakat rehberi

**Kısa İngilizce tanım:** SmartDrive V1 is a CAD derived, differential drive AMR simulation prototype built with ROS 2 Jazzy, Gazebo Harmonic, NVIDIA Isaac Sim and a single robot Mission Control platform. It demonstrates mapping, localization, autonomous transport jobs and fault aware control. Physical hardware and safety certification remain outside the validated scope.

## Uçtan uca mimari

```mermaid
flowchart LR
  UI[React operatör paneli] <-->|HTTP / SignalR| API[ASP.NET Core API]
  API <-->|EF Core| DB[(PostgreSQL)]
  API <-->|oturum, görev, telemetri, sonuç| GW[rclpy Mission Gateway]
  GW <-->|NavigateToPose ActionClient| NAV[Nav2 planner / controller / BT]
  MAP[SLAM haritası] --> AMCL[AMCL]
  SCAN[LiDAR /scan] --> AMCL
  SCAN --> NAV
  WHEEL[Tekerlek odometrisi] --> EKF[EKF]
  IMU[IMU] --> EKF
  AMCL -->|map → odom| TF[TF2]
  EKF -->|odom → base_link| TF
  TF --> NAV
  NAV -->|TwistStamped| BACK[Gazebo veya Isaac backend]
  BACK --> WHEEL
  BACK --> SCAN
  BACK --> IMU
  STM[STM32 UART SystemInterface] -. yalnız ayrı fiziksel launch .-> EKF
```

[`factory.launch.py`](../../src/smartdrive_navigation/launch/factory.launch.py) backend'i seçer. Gazebo ve Isaac gerçek simülasyonlardır; STM32 kartı bu projede fiziksel olarak çalıştırılıp doğrulanmadı. Web panelinin motor komut yayıncısı yoktur. Gateway yalnız Nav2 action hedefi gönderir. Isaac ile Gazebo'nun ROS domain ve görev veritabanları ayrılır.

## 3B Mission Control dijital ikizi

[Web varlığı üreticisi](../../tools/revf1/prepare_dashboard.py) RevF1 URDF’deki CAD mesh gruplarını ve teker ofsetlerini bir GLB içinde birleştirir. Konumlar metre cinsindedir. ROS `(x, y, z)` koordinatları Three.js’te `(x, z + 0.08, -y)` olur. `0.08 m` axle yüksekliğidir. CAD meshleri beş PBR malzeme grubunda indekslenir. Tarayıcı `GLTFLoader` ile modeli açar ve robotun `map` pozunu ve yaw değerini kök gruba uygular. Ekrandaki durum halkası bağlantı, etkinleştirme ve arıza verisine bağlıdır.

Gazebo SDF’deki statik kutular ve Isaac USDA içindeki statik fabrika küpleri ayrı manifestler olarak üretilir. Raf, palet ve koridor ayrıntıları sunum katmanındadır. USD’deki hareketli araba telemetrisi bulunmadığı için sahneye eklenmez. Panodaki `2B` sekmesi ROS `/map` doluluk verisini gösterir. Aynı doğrulanmış Nav2 nokta dizisi 2B ve 3B görünüme gider. Nav2 yeni hedefe uygun bir plan yayımlayana kadar önceki görev ayağının rotası gizlenir.

3B paket ihtiyaç halinde yüklenir, tekrar eden fabrika parçaları instancing kullanır ve R3F sahne değiştiğinde render eder. Düşük kalite piksel oranını 1’e indirir ve gölgeleri kapatır. WebGL2 yoksa 2B harita açılır. Gerçek tarayıcı ve Gazebo doğrulaması ayrı JSON çıktısıyla kaydedilmiştir. [Doğrulama raporu](results/v1-release/premium-dashboard/report.md)

## Mekanik ve elektronik bileşenler

| Bileşen | V1 modelindeki bilgi | Kanıt ve sınır |
|---|---|---|
| RevF1 gövde | 652 × 555 × 419 mm dış zarf | [STEP incelemesi](milestone-04c-revf1.md), özgün STEP depoda |
| Sol/sağ tahrik | Ø160 × 35 mm, 520 mm iz, 80 mm yarıçap | [RevF1 geometri](../../src/smartdrive_description/config/revf1_wheel_geometry.yaml), CAD ve simülasyon |
| Ön/arka destek | Ø50 mm, ayrı link/joint; dört temas noktası hedefi | [Isaac temas raporunda](results/isaac/5b/report.md) ön temas süreksiz; fiziksel yük dağılımı ölçülmedi |
| Kütle ve atalet | STEP bileşenlerine atanmış tahmini malzeme yoğunluklarından türetilir | [Kütle modeli](../../engineering/revf1/measurements/mass_model.json), tartı ile doğrulanmadı |
| STM32 hedefi | NUCLEO-C031C6, Cortex-M0+ firmware profili | [Firmware kaynakları](../../firmware/stm32/); gerçek kart testi yapılmadı |
| Tahrik motoru ve H-köprü | Frankhumotor 24 V redüktörlü motor ve Pololu G2 24v21 **aday** | [BOM ve seçim notları](milestone-03a-mechatronics.md); satın alma/montaj kabulü yok |
| Enkoder | AMT102-V 512 PPR **aday**, ölçek ve işaret ayarlanabilir | [Donanım rehberi](milestone-04d-hardware.md); fiziksel kablo/işaret doğrulaması açık |
| LiDAR, RGB kamera, IMU | CAD montaj noktaları URDF/Isaac sensörlerine aktarılır | [RevF1 raporu](results/revf1/report.md); fiziksel sensör kalibrasyonu açık |
| Batarya, güç ve güvenlik devresi | Tasarım/BOM/FMEA adayı | [Mechatronics rehberi](milestone-03a-mechatronics.md); fiziksel enerji ve stop testi yok |

## ROS 2 topic ve TF sözleşmesi

| Topic / arayüz | Sahip / tüketici | İşlev |
|---|---|---|
| `/clock` | Gazebo ya da Isaac → ROS | Simülasyon zamanı; Nav2/AMCL/EKF aynı saat alanını kullanır |
| `/scan` | LiDAR → SLAM, AMCL, costmap | 2B engel ve konum gözlemi; alçak ve arka kör alanlar ayrıca değerlendirilir |
| `/imu/data`, `/odometry/wheel` | Sim sensörü → EKF | Açısal hareket ve tekerlek geri beslemesi |
| `/odometry/filtered` | EKF → Nav2, panel gateway | Filtrelenmiş hız/odometri; gerçek sim hızıyla ayrı değerlendirilir |
| `/map`, `/amcl_pose`, `/plan` | map server/AMCL/Nav2 → gateway | Kaydedilmiş harita, harita koordinatında poz ve aktif rota |
| `/navigate_to_pose` | gateway ↔ Nav2 action | Hedef, feedback, sonuç ve iptal |
| `/diagnostics` | ROS düğümleri → gateway/API | Arıza kayıtları ve görevi durdurma tetikleyicileri |
| `/smartdrive/backend` | launch kimliği → gateway | Yanlış backend'e bağlanmayı reddeden kimlik kontrolü |
| `/isaac/cmd_vel` veya Gazebo sürüş topic'i | Nav2 → yalnız seçilen sim backend | `TwistStamped`; STM32 seri portuna yönlendirilmez |

`map → odom` dönüşümünü AMCL, `odom → base_link` dönüşümünü EKF yayımlar. `base_link → laser_link/imu_link/kamera/tekerlek` statik veya eklem dönüşümlerini robot state publisher sağlar. İki düğümün aynı TF kenarını yayımlaması bir hata belirtisidir. [EKF yapılandırması](../../src/smartdrive_simulation/config/ekf.yaml), [Nav2 yapılandırması](../../src/smartdrive_navigation/config/nav2.yaml) ve [footprint](../../src/smartdrive_navigation/config/revf1_footprint.yaml) birlikte incelenmelidir.

## STM32 firmware veri akışı

```mermaid
flowchart LR
  ROS[ros2_control SystemInterface] -->|sıra no, oturum, CRC'li RPM| UART[command_uart.c / protocol.c]
  UART --> FSM[robot_safety.c / fault_manager.c]
  FSM --> TIMER[control_timer.c]
  TIMER --> PID[core/pid.c / motor_control.c]
  PID --> HAL[motor_hal.c PWM / DIR / ENABLE]
  ENC[encoder_hal.c] --> FSM
  ENC --> TIMER
  FSM -->|durum, RPM, PWM, arıza| UART
  UART -->|seri feedback| ROS
```

[`command_uart.c`](../../firmware/stm32/command_uart.c) komutları çözer; [`protocol.c`](../../firmware/stm32/protocol.c) sürüm, sıra ve CRC bütünlüğünü işler. [`control_timer.c`](../../firmware/stm32/control_timer.c) sabit çevrim bütçesini denetler. [`robot_safety.c`](../../firmware/stm32/robot_safety.c) komut zaman aşımı ve motor/enkoder semptomlarını kilitler. Host [SystemInterface](../../src/smartdrive_control/) tekerlek eklem hızlarını RPM'e çevirir; diferansiyel kinematiği ikinci kez uygulamaz. Akım veya bağımsız hareket ölçümü olmadan motor sıkışması ile kopuk/sabit enkoder kesin ayrıştırılamaz. Yazılımsal durdurma sertifikalı acil durdurma değildir.

## Mission Control görev akışı

```mermaid
sequenceDiagram
  actor O as Operatör
  participant W as React panel
  participant A as API + PostgreSQL
  participant G as ROS gateway
  participant N as Nav2
  O->>W: Etkinleştir + taşıma görevi oluştur
  W->>A: POST /api/robot/arm, /api/missions
  A-->>G: Sıradaki pickup hedefi
  G->>N: NavigateToPose(pickup)
  N-->>G: feedback + SUCCEEDED
  G->>A: sonuç / telemetri
  A-->>W: SignalR değişiklik
  O->>W: Yüklemeyi onayla
  W->>A: confirm-load
  A-->>G: Dropoff hedefi
  G->>N: NavigateToPose(dropoff)
  N-->>G: SUCCEEDED
  O->>W: Boşaltmayı onayla
  W->>A: confirm-unload
  A->>A: COMPLETED + süreyi kaydet
```

[`MissionCoordinator.cs`](../../mission-control/server/MissionControl.Api/MissionCoordinator.cs) görev ve robot durumlarını ayrı saklar, öncelik kuyruğunu sıralar, idempotency anahtarını denetler ve tek robota eşzamanlı iki aktif görev atamayı veritabanı indeksiyle de engeller. [`mission_gateway.py`](../../mission-control/gateway/mission_gateway.py) action feedback/sonuçlarını taşır. Bağlantı kaybı ve yeniden başlatma aktif görevi başarısız yapar; operatör yeniden etkinleştirmeden hareket başlamaz. Tam Türkçe [Milestone 6 rehberi](milestone-06-mission-control.md) ve [V1 test raporu](results/v1-release/report.md) ayrıntıları içerir.

## Mülakatta sorulabilecek sorular

**Neden EKF, AMCL ve SLAM ayrı?** EKF kısa vadeli sürekli `odom → base_link` tahminini tekerlek ve IMU'dan üretir. SLAM harita oluşturur; kayıtlı haritada AMCL `map → odom` düzeltmesini verir. Nav2 bu iki TF'yi birleştirerek hedef ve robotu aynı koordinat sisteminde görür.

**Neden iki costmap?** Global costmap bütün fabrika rotasını, local costmap robot yakınındaki güncel engelleri işler. Planner global yol üretir; controller yerel hız komutunu seçer. Ani engel gözlenirse yeni yol üretimi gerekir; Gazebo'da aralıklı yeniden planlama hatası açık olduğu için tek başarılı koşu güvenilirlik iddiası değildir.

**Neden gateway doğrudan motor komutu vermez?** Görev semantiği ile gerçek zamanlı sürüş ayrı kalır. Gateway yalnız `NavigateToPose` hedefi/iptali gönderir; Nav2 controller ve backend hız/arıza sınırlarını uygular. Web panelinde `cmd_vel` veya UART erişimi yoktur.

**3B rota haritanın yerini alır mı?** Hayır. `/plan` noktaları 3B zeminde görselleştirilir; harita sunucusu, costmap ve Nav2 yine ROS içindeki kayıtlı harita ve sensörleri kullanır. 3B sahne görünür rota veya poza bakarak yeni sürüş komutu üretmez.

**Görev tekrarı ve bağlantı kopması nasıl yönetilir?** Oluşturma için `Idempotency-Key`, robot için tek aktif görev indeksi ve tek kullanımlık komut kaydı vardır. Gateway session ID ve heartbeat ile doğrulanır. Kopma veya süreç yeniden başlatma aktif görevi bitirir, robotu devre dışı bırakır; yeni oturum otomatik hareket başlatmaz.

**Simülasyon ve fiziksel kanıtı nasıl ayırırsın?** Gazebo ve Isaac sonuçları gerçek simülasyon koşularıdır. Firmware host/PTY testleri donanım yerine geçmez. Fiziksel STM32, motor, enkoder, sensör, duruş mesafesi ve güvenlik devresi hiç doğrulanmadı. Kütle/atalet ve elektrik seçimi tasarım varsayımıdır.

**Bugün açık kalan mühendislik riskleri neler?** Isaac ön destek teması süreksiz; uzun Isaac görev serisi 10/11 ve `passed=false`; Gazebo yeniden planlama aralıklı hata verebiliyor. V1 final raporu tek Isaac Mission Control denemesinin sonucunu ayrıca saklar.

## Son Isaac entegrasyon incelemesi

Lifecycle düğümü keşfedildiğinde action servisi henüz aktif olmayabilir. Gateway, `bt_navigator/get_state` ACTIVE olana kadar API kaydını bekletir. Nav2’nin bir plan ve hız göndermesi gövdenin ilerlediğini kanıtlamaz. Orijinal harita koşusunda filtre çıkışı değişirken Isaac ground truth pozu sabit kaldı. Sahnedeki 90 mm sabit engel LiDAR düzleminin altında ve kayıtlı haritada boştu. Ayrı haritaya USD ayak izi işlendiğinde tek görev tamamlandı. Bu sırada ilk yaklaşımda Nav2 recovery yine devreye girdi. Dinamik ve alçak engellerin kapsanması ve tekrar güvenilirliği açık çalışma olarak kalır. [Kanıt ve test raporu](results/v1-release/closure/report.md)

Dört temas noktası aynı nominal düzlemde ve düşey uyumluluk eklemi modellenmemiş durumda. CAD kütle hesabı yaklaşık olduğundan birleşik ağırlık merkezi ve pitch ataleti fiziksel ölçüm yerine geçmez. Ön destek kuvvetindeki süreksizliğin değerlendirilmesi için tolerans, ön yük ve temas kuvveti birlikte ölçülmelidir.
