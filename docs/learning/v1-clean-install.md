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

## Kabul profilleri

`tools/run_acceptance.sh` Gazebo ve Isaac için birbirinden bağımsız port, ROS domain ve PostgreSQL hacmi kullanır. Temiz overlay varsayılan olarak `build/clean/install` altındadır. Kurulum farklı bir konumdaysa `SMARTDRIVE_ROS_INSTALL` ile belirtin. Zorunlu durumlarda mevcut demo overlay'ini `SMARTDRIVE_ACCEPT_LEGACY=1` ile açıkça seçebilirsiniz.

| Profil | Docker servisleri | Simülasyon ve navigasyon | Panel |
|---|---|---|---|
| Gazebo, ROS domain 64 | `gazebo services` | RViz ve Nav2 için `gazebo nav`, SLAM için `gazebo mapping`, klavye için ayrı terminalde `gazebo teleop` | `http://127.0.0.1:3004` |
| Isaac, ROS domain 65 | `isaac services` | Sırayla `isaac dds`, `isaac sim` ve ayrı terminalde `isaac nav` | `http://127.0.0.1:3005` |

Tablodaki her komutun başına `tools/run_acceptance.sh` ekleyin. Nav2 aktif olduktan sonra ayrı terminalde `gazebo gateway` veya `isaac gateway` başlatın. Başlatıcı anahtar dosyasının konumunu yazar. Boşta durdurun, önce gateway ve simülasyon terminallerini kapatın, ardından ilgili profilde `stop` komutunu verin. PostgreSQL hacmi korunur. [Terminal düzeni ve manuel adımlar](v1-manual-acceptance.md)

Temiz Docker tarifinde colcon dört ROS paketini ve `smartdrive_embedded_lab` CMake projesini keşfeder. Lab projesi `smartdrive_lab` çalıştırılabilir dosyasını derleme dizininde üretir. ROS paket kaydı ve çalıştırılabilir dosya kurulum kuralı tanımlamaz. Yerel `--base-paths src` derlemesi dört ROS paketine odaklanır. [Derleme kayıtları](results/v1-release/manual-preparation/report.md)

## Isaac Sim

Gerçek RTX sunum çekimi için Windows PowerShell’de depo kökünden çalıştırın:

```powershell
.\tools\isaac\showcase.ps1 -Width 1920 -Height 1080
```

İsteğe bağlı `-IsaacHome` ile 6.2 uygulama klasörü seçilir. Sahne ve görseller `build/closure/showcase` altındadır. Isaac Sim GUI’de `build/closure/showcase/scene/showcase.usda` dosyasını açın. Doğrulamada ayrı fizik sahnesi `assets/isaac/factory.usda` ve `isaac_factory_low_obstacle.yaml` haritası kullanılır. WSL NAT dışındaki ağlarda `isaac dds` komutundan önce `SMARTDRIVE_WINDOWS_IP` ve `SMARTDRIVE_WSL_IP` belirleyin. [Isaac backend rehberi](milestone-05-isaac-sim.md)

## Demo kaydı

Boş kuyruklu Gazebo kabul profilinde `mission-control/web` dizininden `node tests/premium_dashboard.mjs --acceptance` ile tarayıcı regresyonu ve ekran görüntüsü alınabilir. Birleşik videoyu üretmek için tarihsel demo iş akışındaki `--record` seçeneğiyle hazırlanan gerçek Gazebo/Isaac karelerini OpenCV kurulu bir ortamda `python3 mission-control/scripts/encode_demo.py build/closure` komutuna verin. [Video kayıtları ve bütünlük kontrolü](results/v1-release/manual-preparation/video-check.json)

## Sürüm ve dağıtım hakları

ROS paketleri ve Mission Control web paketi `0.1.0` metadata’sı kullanıyor. API derlemesinin varsayılan .NET ürün sürümü ve firmware CMake proje sürümü henüz ortak sürüm kaynağından beslenmiyor. UART protokol sürümü ayrı bir uyumluluk sözleşmesidir. İlk resmi etiketten önce ürün sürümü ile paket metadata’sının uyumunu denetleyin.

Depo kökünde `LICENSE` yok. `smartdrive_navigation` manifesti Apache-2.0, üç diğer ROS manifesti UNLICENSED bildiriyor. Bu tutarsızlık proje sahibinin açık kararı beklenirken korundu. STEP, OBJ, GLB ve USD arasındaki dönüşüm zinciri depo içinde izlenebilir. Isaac Sim çalışma zamanı ve NVIDIA içerikleri kendi koşullarına, npm/NuGet bağımlılıkları kendi lisanslarına tabidir. Sunum sahnesi depo geometrisi, oluşturulan sözcük markası ve prosedürel endüstriyel dekor kullanır. Paket manifesti etiketleri ve erişilebilir bir GitHub dalı tek başına bütün depoya yeniden dağıtım izni vermez.
