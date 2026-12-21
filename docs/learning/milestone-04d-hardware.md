# Milestone 4D: ROS 2–STM32 donanım bütünleşmesi

Bu belge `feature/hardware-integration` dalındaki **RevF1 fiziksel backend** kodunu açıklar. Yazılım, RevF1'in 80 mm tahrik yarıçapını ve 520 mm izini kullanır. Gazebo sayısal ikizi ayrı kalır. Buradaki seri port emülatörü ve Gazebo sonuçları fiziksel robot kabul testi değildir; yazılımsal `DISABLE`, watchdog ve arıza kilidi sertifikalı acil durdurma yerine geçmez.

## Mimari ve veri akışı

```mermaid
flowchart LR
  Nav2[Nav2 controller / behaviors] --> CM[collision_monitor]
  CM -- TwistStamped /cmd_vel --> Diff[diff_drive_controller]
  Diff -- sol/sağ rad/s --> HW[Stm32System SystemInterface]
  HW -- RPM×10, CRC, sıra, oturum --> UART[115200 baud UART]
  UART --> FW[STM32 100 Hz motor döngüsü]
  FW -- enkoder sayaçları, RPM×10, PWM, arıza --> HW
  HW -- eklem rad ve rad/s --> Diff
  Diff -- /odometry/wheel --> EKF[robot_localization EKF]
  IMU[gerçek IMU /imu/data] --> EKF
  EKF -- odom → base_link --> Nav2
  Scan[gerçek LiDAR /scan] --> AMCL[AMCL / SLAM Toolbox]
  AMCL -- map → odom --> Nav2
```

`src/smartdrive_control/src/stm32_system.cpp` içindeki `Stm32System`, Jazzy `hardware_interface::SystemInterface` eklentisidir. `on_init` altı RevF1 eklemini ve UART parametrelerini doğrular; `on_configure` diagnostik yayıncısı ve enable/disable/reset servislerini kurar; `on_activate` seri iş parçacığını başlatır; `on_deactivate` önce sıfır komut ve DISABLE gönderir, sonra iş parçacığını durdurur. `read()` yalnızca atomik geri beslemeyi ROS 2 eklemlerine aktarır; `write()` yalnızca hedefi atomik alana yazar. `open(O_NONBLOCK)`, `poll` ve kısmi yazma takibi seri I/O'yu kontrol döngüsünden uzak tutar. Bu mimari 100 Hz ros2_control çevriminin UART yanıtını beklememesini sağlar; işletim sistemi gerçek zamanlı zamanlama garantisi sağlamaz.

Gazebo backend'i mevcut `smartdrive_description` modelindeki simülasyon eklentisinde kalır. Fiziksel backend `smartdrive_control/urdf/smartdrive_revf1_hardware.urdf.xacro` içinde seçilir; iki tahrik eklemi komut ve durum, dört pasif destek eklemi yalnız durum arayüzü taşır. Destek tekerleğinde enkoder yoktur; yayınlanan sıfır pasif durumları **ölçüm değildir**. Durum, `/diagnostics` içindeki `passive_caster_feedback` alanında açıkça belirtilir.

## Kinematik ve birimler

`diff_drive_controller` gövde `TwistStamped` komutundan sol/sağ **eklem açısal hızını** hesaplar. `rpm_conversion.hpp` gövde kinematiğini ikinci kez hesaplamaz: `RPM = rad/s × 60/(2π)`. Her iki RPM'den büyük olanı 80'i geçerse **aynı ölçek** iki tarafa uygulanır; dönüş oranı korunur. Tel üzerindeki imzalı tamsayı `RPM×10` biçimindedir. Örneğin 0,25 m/s düz hız, 0,08 m yarıçapla yaklaşık 29,84 RPM üretir. `revf1_wheel_geometry.yaml` 0,08 m yarıçap ve 0,52 m iz değerlerini ROS kontrolcüsüne verir. `drive.yaml` 0,5 s komut zaman aşımını korur; fiziksel backend'de EKF TF sahibi olduğu için tekerlek odometrisi TF yayınlamaz.

STM32 `ENCODER_COUNTS_PER_REV=2048` değerini **tekerlek çıkışındaki** A/B dörtlü sayım olarak derler. Bu sayı motora bağlı enkoderin elektriksel PPR değeri değildir. Redüksiyon ve quadrature çarpanı, mevcut kart bağlantısı ve mekanik transmisyon üzerinden doğrulanmadan fiziksel kalibrasyon kabul edilmez. `left_encoder_sign` / `right_encoder_sign` geri besleme yönünü, `left_command_sign` / `right_command_sign` motor komut yönünü ayrı ayrı ayarlar; hepsi ±1 olabilir. İşaretler sahada EN low iken elle döndürme ve kısa, emniyetli boşta sürüşle doğrulanmalıdır. Host, 16 bit sayaç taşmasını imzalı farkla açar ve `2π/2048` ile radyana dönüştürür. Sayımda 1000'den büyük bir durum farkı veya ölçülen hızda 150 RPM üzeri değer host arızasıdır; firmware 10 ms örnekte ±50 sayımı aşan veriyi zaten reddeder (yaklaşık 146,5 RPM fiziksel örnek üst sınırı).

## UART v1, CRC ve geçiş

`firmware/stm32/protocol.h` ve `.c` hem host eklentisine hem STM32 firmware'ine derlenir. 36 baytlık sabit çerçevede `A5 5A`, sürüm `1`, tür, `uint16` sıra, `uint32` rastgele oturum, 24 bayt veri ve CRC16/CCITT-FALSE bulunur. Çok baytlı alanlar little endian'dır. 115200 baud 8N1'de tek çerçeve yaklaşık 3,13 ms sürer. HELLO yeni oturumu **daima hareket kapalı** başlatır. Tek bekleyen isteğe yalnız aynı oturum/sıra taşıyan STATUS kabul edilir. CRC bozuk veya eksik çerçeve uygulanmaz; 50 ms'de eksik alım temizlenir, host 200 ms cevap zaman aşımında bağlantıyı düşürüp yeni HELLO açar. Sıra hataları tekrar/eskimiş yanıtları reddeder; sıra sayacı 16 bit modunda döner. `SD_HEARTBEAT` durumu izler; firmware 300 ms geçerli paket görmezse motoru durdurup `ROBOT_FAULT_LINK` kilitler. Host bağlantı yeniden kurulunca hedefi sıfırlar; ayrı `reset` ve `enable` gerekir.

`firmware/stm32/command_uart.c` ile mevcut ASCII `STATUS`, `TIMING`, `ENABLE`, `DISABLE`, `RESET`, `RPM` yolu korunur. Açılıştan sonra ilk geçerli ikili HELLO protokol v1 oturumuna geçer; bu oturumda ASCII hareket komutları `ERR protocol` alır, bakım için `STATUS` ve `TIMING` kalır. V1 istemcisinin eski firmware ile sessiz uyumluluğu yoktur: **host ve firmware birlikte güncellenmelidir**. Wokwi ASCII smoke senaryosu geçiş kontrolü olarak korunmuştur.

## Arıza ve durum yönetimi

Host durumları `INITIALIZING → STANDBY → ENABLED → MOVING`, komutla `STOPPED`, bağlantı kaybıyla `DISCONNECTED`, güvenlik olayı ile `FAULT` şeklindedir. `FAULT` kilidi koşullar düzelmeden `reset` kabul etmez; reset tek başına motoru yeniden etkinleştirmez. Enable de sıfır komut görüldükten sonra **yeni** hareket komutu gerektirir. Host üç ardışık 50 ms üzeri kontrol çevrimi, geçersiz eklem komutu, imkânsız enkoder farkı veya geçersiz RPM'de hedefi sıfırlayıp disable ister. Seri haberleşme iş parçacığı, son `write()` üzerinden 150 ms geçince ilk gönderim fırsatında eski hızı yenilemeyi keser, arızayı kilitler ve `DISABLE` ister. Bekleyen etkinleştirme isteğini durdurma komutu iptal eder. Firmware'de eski 500 ms hedef zaman aşımı ve 200 ms nominal IWDG ayrıca bulunur.

`motor_control.c` içinde komuta rağmen hareket yokluğu şu koşulla kilitlenir: hedef ≥12 RPM, ölçüm <2 RPM, önceki PWM ≥0,5 ve bunun 70 adet 10 ms örnek sürmesi. Sıfırdan farklı ve mutlak değeri 12 RPM altında olan hedeflerde, en az %50 PWM ile 150 örnek (1,5 s) boyunca enkoder sayımı değişmezse aynı hata kilitlenir. Bu eşikler yalnızca yazılım testlerinde denendi. Ters yön için ≥12 RPM hedef, 0,8 s kalkış süresi ardından ters yönde >6 RPM ölçümün 30 örnek (0,3 s) sürmesi gerekir. Sıfır hedef veya yön değişiminde sayaçlar temizlenir. Hareket yokluğu **sıkışma ile kopmuş/donmuş enkoderi ayıramaz**; akım ölçeri veya bağımsız hareket sensörü yoktur. Yanlış yöndeki ölçüm de enkoder işareti hatası ile gerçek ters tahriki tek başına ayıramaz. Kesin teşhis için fiziksel ölçüm gerekir.

`/diagnostics` altında bağlantı, hedef/ölçülen sol-sağ RPM, PWM×1000, firmware ve motor arıza bitleri, son ACK, TX/RX/CRC/sıra/bağlantı/zamanlama sayaçları yayınlanır. Bu durumlar operatör karar desteğidir; bağımsız güvenlik rölesi veya sertifikalı acil durdurma değildir.

## Başlatma ve tekrar üretme

```bash
# Standart ROS 2 Jazzy kurulumu ve colcon workspace kurulumu önceden tamamlanır.
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --base-paths src --packages-select smartdrive_description smartdrive_control smartdrive_simulation smartdrive_navigation
source install/local_setup.bash

# Gerçek STM32 kartı, fiziksel sensörler ve kalibre işaretler ile:
ros2 launch smartdrive_navigation factory.launch.py backend:=stm32 robot_variant:=revf1 mode:=navigation serial_port:=/dev/ttyACM0 map:=/absolute/path/factory.yaml scan_topic:=/scan imu_topic:=/imu/data rviz:=true
# Haritalama için mode:=mapping kullanılır; kaydetme komutu Milestone 4 belgesindedir.
ros2 service call /smartdrive/hardware/enable std_srvs/srv/Trigger '{}'
ros2 topic echo /diagnostics
ros2 service call /smartdrive/hardware/disable std_srvs/srv/Trigger '{}'
```

Gerçek LiDAR ve IMU sürücüleri bu depoda yoktur. `backend:=stm32` bu konuları dışarıdan bekler; fiziksel Nav2/SLAM işlevi yalnız başlatma tanımı olarak hazırlanmıştır, saha doğrulaması yapılmamıştır. AMCL `map → odom`, EKF `odom → base_link` yayınlar. Motor durumuyla üretilen `/odometry/wheel` EKF'ye girer. Gerçek ilk poz ve sensör dönüşümleri ölçülmelidir.

Emülatörle gerçek `ros2_control_node` testini yeniden çalıştırmak için ayrı terminallerde:

```bash
python3 tools/hardware/stm32_emulator.py --link build/hardware/test-pty --control-socket build/hardware/test-control.sock --events build/hardware/emulator-events.jsonl
ros2 launch smartdrive_control hardware.launch.py serial_port:=$PWD/build/hardware/test-pty
python3 tools/hardware/integration_test.py --control-socket build/hardware/test-control.sock --report build/hardware/integration-report.json
```

Firmware host/sanitizer: `cmake -S firmware -B build/hardware/firmware-host -DSMARTDRIVE_SANITIZERS=ON && cmake --build build/hardware/firmware-host && ctest --test-dir build/hardware/firmware-host --output-on-failure`. Kart ve Wokwi ARM profilleri `python3 firmware/stm32/build.py --sdk <STM32CubeC0 yolu> --gcc <arm-none-eabi-gcc> --profile board|wokwi` ile derlenir. Wokwi senaryosu `wokwi-cli . --scenario firmware/stm32/wokwi-smoke.yaml` komutuyla, geçerli `WOKWI_CLI_TOKEN` varsa çalıştırılır.

## Mülakatta anlatım ve kanıt sınırı

1. Nav2'nin `TwistStamped` çıktısını collision monitor üzerinden `diff_drive_controller` alır; hız geometrisi kontrolcüde tek kez hesaplanır.
2. `SystemInterface` tekerlek rad/s değerini orantılı sınırlanmış RPM×10'a çevirir; iş parçacığı CRC/sıra/oturum doğrular. `read/write` UART'ı beklemez.
3. Firmware 100 Hz örnekle PID, enkoder ve motor korumasını yürütür. Host tekerlek geri beslemesini EKF'ye verir; LiDAR ile AMCL/SLAM ayrı `map → odom` tahmini sağlar.
4. Arıza kilidi yeniden bağlanmada otomatik hareketi önler. Bu bir yazılım korumasıdır; fiziksel e-stop, güç kesme ve güvenli durma mesafesi ayrı doğrulanmalıdır.

[Ölçümlü test raporu](results/hardware/report.md) ve [emülatör JSON kanıtı](results/hardware/emulator.json) sonuçların kapsamını verir.
