# Milestone 6 — SmartDrive Mission Control

Dal: `feature/mission-control`, taban `b66e5b7`. V1 yalnız SmartDrive RevF1'i yönetir. API, panel, gateway ve veritabanı kaynakları [`mission-control/`](../../mission-control/) altında tutulur. Önceki Gazebo, Isaac Sim, STM32 ve CAD kodları korunur.

## Mimari ve veri akışı

```mermaid
flowchart LR
  U[Operatör · React panel] -->|API key, görev/onay/iptal| A[ASP.NET Core API]
  A -->|EF Core migration + geçmiş| P[(PostgreSQL)]
  A -->|SignalR changed| U
  G[rclpy Mission Gateway] -->|heartbeat, pose, rota, diagnostik, Nav2 sonucu| A
  A -->|tek kullanımlık görev komutu| G
  G -->|NavigateToPose ActionClient / cancel| N[Nav2]
  N -->|EKF, AMCL, TF, costmap| R[RevF1 · Gazebo veya Isaac]
  R -->|/map /plan /diagnostics /odometry/filtered TF| G
```

Operatör paneli motor RPM veya `cmd_vel` yayımlamaz. API yalnız istasyon hedefi içeren `navigate` veya `cancel` komutu verir; gateway `NavigateToPose` ActionClient ile Nav2'yi kullanır. ROS 2 veri yönü [`mission_gateway.py`](../../mission-control/gateway/mission_gateway.py) içindedir. `/map` gerçek `OccupancyGrid` olarak gelir ve panel Canvas üzerinde çizer. Robot konumu `/amcl_pose` veya `map→base_link` TF2 dönüşümünden, hız `/odometry/filtered` konusundan, rota `/plan` konusundan, diagnostik `/diagnostics` konusundan gelir. Batarya/akım veya fiziksel kart ölçümü yoksa panel **Mevcut değil** yazar.

API bir süreçte çalışan modüler monolittir: [`Domain.cs`](../../mission-control/server/MissionControl.Api/Domain.cs) görev/robot varlıkları ve istek modelleri, [`MissionDb.cs`](../../mission-control/server/MissionControl.Api/MissionDb.cs) EF modeli, [`MissionCoordinator.cs`](../../mission-control/server/MissionControl.Api/MissionCoordinator.cs) geçişler/komut kuyruğu, [`Program.cs`](../../mission-control/server/MissionControl.Api/Program.cs) HTTP uçları ve başlatma korumaları. Ayrı bir mikroservis veya ROS içinde veritabanı erişimi yoktur.

## Durum makinesi

| Görev durumu | Tetikleyici | Sonraki durum |
|---|---|---|
| `QUEUED` | Operatör görev oluşturur | Robot etkin ve boşsa `ASSIGNED`, ardından `NAVIGATING_TO_PICKUP` |
| `NAVIGATING_TO_PICKUP` | Nav2 `SUCCEEDED` | `WAITING_FOR_LOAD` |
| `WAITING_FOR_LOAD` | Operatör yüklemeyi onaylar | `NAVIGATING_TO_DROPOFF` |
| `NAVIGATING_TO_DROPOFF` | Nav2 `SUCCEEDED` | `WAITING_FOR_UNLOAD` |
| `WAITING_FOR_UNLOAD` | Operatör boşaltmayı onaylar | `COMPLETED` |
| Her aktif durum | İptal, Nav2 hatası, bağlantı kaybı | `CANCELLED` veya `FAILED` |

Robot durumu ayrı kayıttır: `OFFLINE`, `IDLE`, `ASSIGNED`, `MOVING`, `WAITING_FOR_OPERATOR`, `FAULT`. Operatör etkinleştirme biti durumdan ayrıdır. Öncelik yüksekten düşüğe, eşitlikte oluşturma sırasına göre işlenir. PostgreSQL kısmi benzersiz indeks, tek RevF1'e aynı anda ikinci aktif görev atanmasını veritabanı düzeyinde engeller. Oluşturma `Idempotency-Key` ister; aynı anahtar/aynı içerik aynı görevi döndürür, farklı içerik 409 verir. Tek süreç koordinatör kilidi, geçişlerin ve komut tesliminin çakışmasını önler.

API başlatılırken aktif görevler `FAILED` yapılır, bekleyen komutlar atılır, robot `OFFLINE` ve etkinleştirme kapalı olur. Gateway açılırken özel simülasyon ROS domain'indeki Nav2 hedeflerini iptal eder; yeni oturum kaydı da robotu devre dışı bırakır. Kalp atışı altı saniye kaybolursa aktif görev başarısız olur ve otomatik hareket kapatılır. Yeniden bağlantıda operatörün yeniden etkinleştirmesi gerekir. Bu, yazılım düzeyinde duruş akışıdır; **sertifikalı acil durdurma değildir**.

## Backend ve yetki sınırı

API operatör ve gateway için farklı en az 24 karakterlik anahtar ister. API `Mission__Backend` yalnız `gazebo` veya `isaac` kabul eder; `stm32` görev dağıtımı reddedilir. Gateway ayrıca [`backend_identity.py`](../../src/smartdrive_navigation/scripts/backend_identity.py) üzerinden launch seçimini `/smartdrive/backend` ile doğrular ve fiziksel STM32 kimliğini görürse komut almaz. Fiziksel robot ile simülasyonun farklı `ROS_DOMAIN_ID` kullanması da gerekir. Panel `/cmd_vel` ya da firmware komut uçlarına sahip değildir. PostgreSQL/API/panel portları Compose içinde yalnız `127.0.0.1` adresine açılır. Bu yerel V1 anahtar modeli internete açık üretim dağıtımı için yeterli değildir; sonraki sürümde TLS, kurumsal kimlik ve rol tabanlı yetki gerekir.

## API, veritabanı ve canlı panel

| Uç | İşlev |
|---|---|
| `GET /api/state`, `GET /api/map` | Gerçek robot/görev/istasyon/olay verisi ve ROS doluluk haritası |
| `POST /api/missions` | Yükleme, teslimat, öncelik ve idempotent görev oluşturma |
| `POST /api/missions/{id}/confirm-load`, `/confirm-unload` | Operatör tarafından yükleme/boşaltma simülasyonu |
| `POST /api/missions/{id}/cancel` | Görevi iptal et, aktif Nav2 hedefi için iptal komutu sırala |
| `POST /api/robot/arm`, `/disarm` | Açık operatör etkinleştirmesi; devre dışı bırakma aktif görevi durdurur |
| `POST /api/gateway/*` | Ayrı gateway anahtarıyla oturum, heartbeat, komut, feedback, sonuç ve telemetri |
| `/hubs/state` | SignalR değişiklik bildirimi; panel gerçek durumu API'den yeniden okur |

EF Core [ilk migration](../../mission-control/server/MissionControl.Api/Migrations/202612090001_InitialMissionControl.cs) `Stations`, `Robots`, `Missions`, `Commands`, `Events` tablolarını ve aktif görev/idempotency indekslerini kurar. Görev zamanları UTC olarak kalıcıdır; panel Türkiye yerel saatine çevirir. Diagnostik arızalar olay kaydına yazılır. Komut teslim alındıktan sonra gateway yeniden başlarsa tekrar otomatik gönderilmez; görev bağlantı kaybı veya API yeniden başlatma kuralıyla başarısız olur.

Panel; durum kartları, gerçek fabrika haritası, konum/yön, aktif rota, istasyonlar, öncelik kuyruğu, operatör onayları, hız, diagnostik, geçmiş ve süreleri gösterir. [Masaüstü](figures/mission-control/dashboard-desktop.png) ve [mobil](figures/mission-control/dashboard-mobile.png) görüntüler gerçek Gazebo ROS telemetrisiyle Edge üzerinde alınmıştır. Ekrandaki batarya/akım bilgisi ölçülmediğinden açıkça mevcut değil olarak gösterilir.

## Kurulum, çalıştırma ve test

Tekrarlanabilir Docker, Gazebo, gateway ve test komutları [`mission-control/README.md`](../../mission-control/README.md) içindedir. Bu makinede Windows Docker Desktop, WSL Jazzy ve çıkarılmış Nav2/ros2_control paketleri kullanıldı. `ros_env.sh` yerel bağımlılık yollarını ekler. `gz_ros2_control-system` ve `filelock` yolları ilk Gazebo başlatmalarında eksikti; başarısız denemeler test kaydında saklanır.

Test sınıfları ayrıdır: API/PostgreSQL testinde gateway emüle edilir; SignalR gerçek API ve tarayıcı üzerinden doğrulanır; Gazebo taşıma testi gerçek ROS 2/Nav2 ve Gazebo kullanır. Hiçbiri fiziksel STM32 kart testi değildir. [Milestone 6 sonuçları](results/mission-control/report.md) yalnız gerçekten çalıştırılan senaryolara PASS verir.

## Önceki açık konular

Milestone 5B'de Motion BVH hareketli engel fonksiyonel zinciri [5/5 geçti](results/isaac/5b/report.md). Ancak ilk onlu uzun görev serisi zaman aşımı nedeniyle `passed=false`; ön destek tekerinin PhysX teması sürekli değil; Gazebo'da aralıklı yeniden planlama hatası kesin çözülmedi. Fiziksel donanım doğrulaması yapılmadı. Mission Control bu sonuçları değiştirmez veya gizlemez.
