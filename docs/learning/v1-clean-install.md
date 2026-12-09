# SmartDrive V1 temiz kurulum ve çekim

## ROS 2 Jazzy

Ubuntu 24.04 veya WSL2 üzerinde resmi ROS 2 Jazzy paket kaynağı ve Gazebo Harmonic gerekir. `rosdep` ilk kez çalışacaksa bir defa `sudo rosdep init` ve ardından kullanıcı olarak `rosdep update` çalıştırın. Bağımlılıkları kurmak ve eski overlay’lerden bağımsız derlemek için:

```bash
sudo apt install build-essential cmake python3-colcon-common-extensions python3-rosdep \
  ros-jazzy-ros-base ros-jazzy-pal-statistics ros-jazzy-pal-statistics-msgs \
  ros-jazzy-hardware-interface ros-jazzy-nav2-smac-planner ros-jazzy-lifecycle-msgs
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
env -u AMENT_PREFIX_PATH -u COLCON_PREFIX_PATH -u CMAKE_PREFIX_PATH \
  -u PYTHONPATH -u LD_LIBRARY_PATH bash --noprofile --norc -c '
    source /opt/ros/jazzy/setup.bash
    colcon --log-base build/clean/log build --base-paths src \
      --build-base build/clean/build --install-base build/clean/install --symlink-install
  '
```

Çalışma alanı yerine izlenen revizyonun temiz Docker derlemesi için `bash tools/ros/clean_build.sh HEAD` çalıştırın. Bu tarif CMake derleme, paket kurulum çıktıları ve firmware CMake keşfini doğrular. Gazebo ve Nav2 çalışma zamanı testi ayrı yapılır. Yerel demo overlay’leri `mission-control/scripts/ros_env.sh` tarafından kullanılabilir. Temiz yerel kurulumda yalnız `/opt/ros/jazzy/setup.bash` ve yeni derlemenin `build/clean/install/setup.bash` dosyasını kaynaklayın.

## Gazebo ve Mission Control

Ana [çalıştırma rehberindeki](../../mission-control/README.md) Gazebo, Compose ve gateway adımlarını izleyin. Canlı panelden taşıma videosu çekmek için boş kuyruklu yerel test projesinde `mission-control/web` dizininden `node tests/premium_dashboard.mjs --record` çalıştırın. Kayıt giriş ekranından sonra başlar. Gerçek tarayıcı kareleri ve zaman damgaları `build/closure/gazebo-demo/frames` altına yazılır. OpenCV kurulu bir ortamda `python3 mission-control/scripts/encode_demo.py build/closure` mevcut Gazebo ve Isaac karelerinden birleşik MP4 üretir.

## Isaac Sim

Gerçek RTX sunum çekimi için Windows’ta:

```powershell
.\tools\isaac\showcase.ps1 -Width 1920 -Height 1080
```

İsteğe bağlı `-IsaacHome` ile 6.2 uygulama klasörü seçilir. Sahne, revize edilmiş materyaller ve görseller `build/closure/showcase` altındadır. Sunum kopyası kendi `scene` klasöründen açılır. Sensör ve navigasyon çalışmaları için `assets/isaac/factory.usda` ile [Isaac backend başlatma adımları](milestone-05-isaac-sim.md) kullanılır.

Ayrı, yerel Mission Control projesi oluşturun. Örnekte API 8082 ve panel 3002’yi kullanır.

```bash
python3 mission-control/scripts/init_env.py --backend isaac --output build/isaac/mission.env
printf 'MISSION_API_PORT=8082\nMISSION_WEB_PORT=3002\n' >> build/isaac/mission.env
docker compose -p smartdrive-isaac --env-file build/isaac/mission.env \
  -f mission-control/compose.yaml up -d --build
```

Isaac backend, ROS launch ve gateway aynı izole DDS alanını ve aynı Fast DDS eş profilini kullanır. Nav2 için `backend:=isaac robot_variant:=revf1 mode:=navigation` ve `map:="$PWD/src/smartdrive_navigation/maps/isaac_factory_low_obstacle.yaml"` verilebilir. Bu harita, 5B kaydına sabit alçak engelin USD ölçülerini ekler. Üretilen haritayı yeniden oluşturmak için:

```bash
python3 tools/isaac/prepare_closure_map.py --output src/smartdrive_navigation/maps/isaac_factory_low_obstacle.yaml
set -a
source build/isaac/mission.env
set +a
export MISSION_API_URL=http://127.0.0.1:8082 SMARTDRIVE_HARDWARE_DOMAIN_ID=0
python3 mission-control/gateway/mission_gateway.py
```

Pillow ve PyYAML harita üretim aracına, matplotlib sensör grafiklerine gerekir. Gateway, Nav2 aktif olduktan sonra kaydolur. Panelden etkinleştirme hâlâ gereklidir. `gazebo_transport.py --backend isaac --api http://127.0.0.1:8082 --env build/isaac/mission.env --missions 1 --report-dir build/isaac/mission` ile tek kontrollü görev çalıştırılabilir.

## Sürüm ve dağıtım hakları

ROS paketleri ve Mission Control web paketi `0.1.0` metadata’sı kullanıyor. API derlemesinin varsayılan .NET ürün sürümü ve firmware CMake proje sürümü henüz ortak sürüm kaynağından beslenmiyor. UART protokol sürümü ayrı bir uyumluluk sözleşmesidir. İlk resmi etiketten önce ürün sürümü ile paket metadata’sının uyumunu denetleyin.

Depo kökünde `LICENSE` yok. `smartdrive_navigation` manifesti Apache-2.0, üç diğer ROS manifesti UNLICENSED bildiriyor. Bu tutarsızlık proje sahibinin açık kararı beklenirken korundu. STEP, OBJ, GLB ve USD arasındaki dönüşüm zinciri depo içinde izlenebilir. Isaac Sim çalışma zamanı ve NVIDIA içerikleri kendi koşullarına, npm/NuGet bağımlılıkları kendi lisanslarına tabidir. Sunum sahnesi depo geometrisi, oluşturulan sözcük markası ve prosedürel endüstriyel dekor kullanır. Paket manifesti etiketleri ve erişilebilir bir GitHub dalı tek başına bütün depoya yeniden dağıtım izni vermez.
