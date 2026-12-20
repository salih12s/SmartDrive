# SmartDrive Mission Control

**V4 filo simülasyonu** üç robotu, istasyonları ve trafik rezervasyonlarını tek panelde gösterir. Depo kökünde `python3 mission-control/fleet/server.py` ile başlat ve [3009 numaralı portu](http://127.0.0.1:3009) aç. [Kurulum ve kabul testleri](../docs/learning/v4-fleet.md) NumPy, OpenCV ve ayrı SQLite kaydını açıklar.

**V3 fabrika vardiyası** için [kurulum ve kabul testlerini](../docs/learning/v3-factory.md) izle. Gazebo paneli 3007, Isaac Sim paneli 3008 numaralı portta çalışır. Her profil kendi veritabanını ve operatör anahtarını kullanır.

**V2 otonom taşıma** için [iki istasyonlu Gazebo profilini](../docs/learning/v2-manipulation.md#mission-control-ile-çalıştırma) kullan. Bu profil 3006 numaralı portta çalışır. Aşağıdaki kurulum, operatör onaylı V1 akışını anlatır.

## V1

Tek RevF1 robot için ASP.NET Core 10 API, EF Core/PostgreSQL görev kaydı, React/TypeScript paneli, SignalR canlı bildirimleri, Three.js/React Three Fiber 3B fabrika görünümü ve ROS 2 Jazzy `rclpy` gateway. Gazebo ana doğrulama ortamıdır. Isaac Sim aynı gateway ile ayrı backend/ROS domain ve ayrı veritabanı dağıtımı olarak kullanılabilir. STM32 görev dispatch'i kod düzeyinde kapalıdır.

Masaüstü yerleşiminde tam ekran açılabilen fabrika sahasının yanında görev, telemetri ve diagnostik sekmeleri bulunur. Kuyruk, geçmiş ve olaylar alt panelde açılır. **3B / 2B** seçimi ile sahne veya ROS doluluk haritası açılır. Mobil 2B başlar. RevF1 GLB, CAD OBJ parçalarından üretilir. Her backend kendi statik fabrika manifestini seçer. İstasyona tıklamak kamerayı o istasyona götürür, robotu seçmek telemetriyi açar.

Varlıkları depo kökünden `python3 tools/revf1/prepare_dashboard.py` ile üretin. `--check` seçeneği derlenen GLB ve manifestin kaynaklarla eşleştiğini doğrular. Edge ile gerçek görev testi için servisleri ve gateway’i başlattıktan sonra `mission-control/web` dizininden `node tests/premium_dashboard.mjs` çalıştırın. Test gerçek bir taşıma görevi açar, dolayısıyla boş görev kuyruğu olan bir test veritabanı kullanın.

## Kurulum

Depo kökünden:

```bash
python3 mission-control/scripts/init_env.py --backend gazebo
```

Yerel `.env` bağımsız rastgele sırlar içerir ve Git'e alınmaz. Docker WSL entegrasyonu açıksa:

```bash
docker compose --env-file mission-control/.env -f mission-control/compose.yaml up -d --build
```

Bu makinede Docker Desktop Windows tarafında olduğundan Windows PowerShell'de `mission-control` klasörüne geçip `docker compose up -d --build` çalıştırılır. Panel `http://127.0.0.1:3000`, API `http://127.0.0.1:8080` adresindedir. Panel girişinde `.env` içindeki `MISSION_OPERATOR_KEY` kullanılır. Portlar yalnız localhost'a bağlanır.

Gazebo için iki ayrı WSL terminali açın. İlk terminal:

```bash
source mission-control/scripts/ros_env.sh
colcon build --packages-select smartdrive_navigation --symlink-install
source install/setup.bash
ros2 launch smartdrive_navigation factory.launch.py \
  backend:=gazebo robot_variant:=revf1 mode:=navigation \
  map:="$PWD/src/smartdrive_navigation/maps/factory.yaml" rviz:=false headless:=true
```

İkinci terminal:

```bash
source mission-control/scripts/ros_env.sh
source install/setup.bash
set -a; source mission-control/.env; set +a
export MISSION_API_URL=http://127.0.0.1:8080
export SMARTDRIVE_HARDWARE_DOMAIN_ID=0
python3 mission-control/gateway/mission_gateway.py
```

`ros_env.sh` Jazzy'yi ve varsa çalışma alanı/yerel geliştirme overlay'lerini kaynaklar. Temiz kurulumda eşdeğer ROS paketleri sistemde kurulu olmalıdır; `ros-jazzy-pal-statistics-msgs` ile `ros-jazzy-pal-statistics` ikisi de gerekir. İki PAL paketi kuruludur. Son yerel derlemede ayrıca `hardware_interface` eksikti. İzole Jazzy konteynerinde temiz derleme tamamlandı. Gateway ancak `/smartdrive/backend` kimliği, Nav2 aktif durumu, iptal servisi ve yapılandırılmış simülasyon modu doğrulanınca API'ye kaydolur. Bağlandıktan sonra panelde **Robotu etkinleştir** eylemi gerekir. Yeniden başlatmada veya bağlantı kopunca görev gönderimi otomatik başlamaz.

Isaac Sim için ayrı `.env`/PostgreSQL veritabanı ile `MISSION_BACKEND=isaac`, ayrı `ROS_DOMAIN_ID`, `factory.launch.py backend:=isaac` ve mevcut `tools/isaac/run_ros_factory.ps1` çalıştırılır. Alçak engel haritasıyla yapılan tek kontrollü Isaac taşıma görevi tamamlandı. Önceki başarısız koşular ve tekrar güvenilirliği ayrı kaydedilir. [Temiz kurulum ve Isaac çalıştırma](../docs/learning/v1-clean-install.md) · [Son doğrulama](../docs/learning/results/v1-release/closure/report.md)

## Testler

```bash
python3 mission-control/tests/api_flow.py --report build/mission-control/api-flow.json
python3 mission-control/tests/gazebo_transport.py \
  --report-dir build/mission-control/gazebo-transport-verified
python3 mission-control/tests/gazebo_transport.py --missions 1 \
  --report-dir build/v1-release/gazebo-final-demo
```

`api_flow.py`, gateway'i **emüle eder**; gerçek Gazebo kanıtı değildir. `gazebo_transport.py` gerçek ROS/Nav2/Gazebo ve API üzerinden üç taşıma görevi hedefler, görev başı JSON yazar ve eksik/başarısız denemeleri PASS yapmaz. Eski görevlerin otomatik atanmasını önlemek için test öncesi temiz kuyruk ister. SignalR ve tarayıcı doğrulaması `mission-control/web/tests/` altındadır.

3B panel için `mission-control/web/tests/visual_polish_test.mjs` masaüstü/mobil, 2B/3B geçişi, düşük kalite ve WebGL fallback'i Edge üzerinde denetler. `visual_live_capture.mjs` gerçek Gazebo görevi sırasında API konum/yönü ile 3B sahneyi karşılaştırır ve ekran görüntülerini `docs/learning/figures/v1-release/` altına kaydeder. İkincisi çalışırken gerçek Gazebo, gateway ve API ayakta olmalıdır. [Sonuçlar](../docs/learning/results/v1-release/visual-polish/report.md) arasında üç gerçek görev ve yakalanmış ara başarısız tarayıcı denemesi ayrı gösterilir.

Mimari, veri akışı, durum makinesi, güvenlik sınırı ve ölçülen sonuçlar [Türkçe teknik rehberde](../docs/learning/milestone-06-mission-control.md) açıklanır. Yazılımsal durdurma sertifikalı acil durdurma değildir; fiziksel kart doğrulaması yapılmadı.
