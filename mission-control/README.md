# SmartDrive Mission Control V1

Tek RevF1 robot için ASP.NET Core 10 API, EF Core/PostgreSQL görev kaydı, React/TypeScript paneli, SignalR canlı bildirimleri, Three.js/React Three Fiber 3B fabrika görünümü ve ROS 2 Jazzy `rclpy` gateway. Gazebo ana doğrulama ortamıdır. Isaac Sim aynı gateway ile ayrı backend/ROS domain ve ayrı veritabanı dağıtımı olarak kullanılabilir. STM32 görev dispatch'i kod düzeyinde kapalıdır.

Masaüstünde 3B fabrika sahnesi varsayılandır; mobilde 2B ROS haritası açılır. **3D sahne / 2D harita** sekmeleriyle geçiş yapılır. 3B sahnede orbit, izometrik/üstten/robot takip kamerası, yakınlaştırma, istasyon odağı ve düşük kalite modu vardır. WebGL2 kullanılamazsa 2B haritaya düşer. Geometri SDF'den alınmış **sunum katmanıdır**; robot pozu, yönü, rota, istasyonlar ve görev durumu canlı API/ROS verisidir. 3B çizimler Gazebo collision veya Nav2 costmap girdisi değildir.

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

`ros_env.sh` Jazzy'yi ve varsa çalışma alanı/yerel geliştirme overlay'lerini kaynaklar. Temiz kurulumda eşdeğer ROS paketleri sistemde kurulu olmalıdır; `ros-jazzy-pal-statistics-msgs` ile `ros-jazzy-pal-statistics` ikisi de gerekir. Bu makinede ilki yüklenmiş, ikincisi eksik olduğundan [son temiz derleme tekrarında](../docs/learning/results/v1-release/visual-polish/report.md) `smartdrive_control` CMake aşamasında durmuştur. Gateway ancak `/smartdrive/backend` kimliği, Nav2 iptal servisi ve yapılandırılmış simülasyon modu eşleşince API'ye kaydolur. Bağlandıktan sonra panelde **Robotu etkinleştir** eylemi gerekir. Yeniden başlatmada veya bağlantı kopunca görev gönderimi otomatik başlamaz.

Isaac Sim için ayrı `.env`/PostgreSQL veritabanı ile `MISSION_BACKEND=isaac`, ayrı `ROS_DOMAIN_ID`, `factory.launch.py backend:=isaac` ve mevcut `tools/isaac/run_ros_factory.ps1` çalıştırılır. Isaac Mission Control uçtan uca görevi henüz doğrulanmamıştır; [5B Isaac sonuçları](../docs/learning/results/isaac/5b/report.md) ayrı tutulur.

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
