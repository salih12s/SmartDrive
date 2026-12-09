# SmartDrive Mission Control V1

Tek RevF1 robot için ASP.NET Core 10 API, EF Core/PostgreSQL görev kaydı, React/TypeScript paneli, SignalR canlı bildirimleri ve ROS 2 Jazzy `rclpy` gateway. Gazebo ana doğrulama ortamıdır. Isaac Sim aynı gateway ile ayrı backend/ROS domain ve ayrı veritabanı dağıtımı olarak kullanılabilir. STM32 görev dispatch'i kod düzeyinde kapalıdır.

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

`ros_env.sh` Jazzy'yi ve varsa çalışma alanı/yerel geliştirme overlay'lerini kaynaklar. Temiz kurulumda eşdeğer ROS paketleri sistemde kurulu olmalıdır; özellikle `ros-jazzy-pal-statistics-msgs` eksikse `smartdrive_control` temiz derlemesi başarısız olur. Gateway ancak `/smartdrive/backend` kimliği, Nav2 iptal servisi ve yapılandırılmış simülasyon modu eşleşince API'ye kaydolur. Bağlandıktan sonra panelde **Robotu etkinleştir** eylemi gerekir. Yeniden başlatmada veya bağlantı kopunca görev gönderimi otomatik başlamaz.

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

Mimari, veri akışı, durum makinesi, güvenlik sınırı ve ölçülen sonuçlar [Türkçe teknik rehberde](../docs/learning/milestone-06-mission-control.md) açıklanır. Yazılımsal durdurma sertifikalı acil durdurma değildir; fiziksel kart doğrulaması yapılmadı.
