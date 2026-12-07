# SmartDrive Milestone 4D doğrulama raporu

**Dal:** `feature/hardware-integration` (`0b9fa76` tabanlı) · **Tarih:** 7 Aralık 2026. Bu raporda emülatör, Wokwi ve fiziksel kart ayrıdır. Fiziksel donanımda hiçbir sonuç PASS sayılmadı.

## Çalıştırılan kontroller

| Ortam | Kontrol | Sonuç | Kanıt / sınır |
|---|---|---|---|
| Yerel C/C++ | ROS 2 Jazzy `smartdrive_control` ve `smartdrive_navigation` derlemesi | PASS | `colcon` iki paketi bitirdi; SystemInterface plugin yüklendi, iki sürücü eklemi ve dört pasif eklem açıldı. |
| URDF/Xacro | Bağımsız komut/enkoder işaretleriyle fiziksel model | PASS | `xacro ... left_encoder_sign:=-1 right_command_sign:=-1` ve `check_urdf` başarılı; fiziksel işaret doğrulaması değildir. |
| Yerel C++ | RPM dönüşümü, işaret, 80 RPM orantılı sınır, geçersiz sayı | PASS | `tools/hardware/test_conversion.cpp`, `g++ -std=c++17 -Wall -Wextra -Werror`; çıkış kodu 0. |
| Firmware host | ASan/UBSan CTest regresyonu | **17/17 PASS** | `pid`, `encoder`, `robot_safety`, `protocol`, `control_timer` dahil; 0 başarısız. |
| STM32 ARM kart profili | `build.py --profile board` | PASS | 13.672 B flash / 32 KiB (%41,72); 796 B statik RAM / 12 KiB (%6,48). Önceden mevcut `pid.c` type-limits uyarısı sürüyor. Statik RAM yığın kullanımını kapsamaz. |
| STM32 ARM Wokwi profili | `build.py --profile wokwi` | PASS | 13.544 B flash (%41,33); 812 B statik RAM (%6,61). Sentetik enkoder ve IWDG kapalıdır. |
| Wokwi CLI | `lint .` | PASS | Diyagramda sorun bulunmadı. |
| Wokwi CLI | `wokwi-smoke.yaml` gerçek simülasyonu | **ÇALIŞTIRILMADI** | `WOKWI_CLI_TOKEN` bulunmadığı için CLI başlamadan hata verdi; ARM derlemesi ve lint bu koşunun yerine sayılmaz. |
| PTY firmware emülatörü + canlı ROS 2 | UART ve sürüş/arıza uçtan uca senaryoları | **14/14 PASS** | [Ham sonuç](emulator.json); `ros2_control_node`, `diff_drive_controller`, `joint_state_broadcaster`, diagnostikler ve odometri gerçek ROS düğümleridir. STM32 davranışı Python emülatörüdür. |
| Fiziksel backend launch + PTY | Gazebo olmadan hardware, EKF ve SLAM Toolbox açılışı | **AÇILIŞ PASS** | `factory.launch.py backend:=stm32 robot_variant:=revf1 mode:=mapping`; plugin/eklem kontrolcüleri aktif, EKF süreci ve SLAM lifecycle aktif. Gerçek `/scan` ve `/imu/data` olmadığı için haritalama sonucu üretilmedi. |
| Fiziksel backend Nav2 launch + PTY | AMCL, costmap, planner, controller ve BT yapılandırma açılışı | **KISMİ** | Düğümler ve eklentiler yüklendi; gerçek `/scan` olmayınca AMCL `map → odom` üretemedi, global costmap dönüşüm bekledi ve Nav2 lifecycle tamamlanmadı. Hedef görevi yapılmadı. |
| Gazebo Harmonic RevF1 | İleri, geri, yerinde dönüş, EKF, dört zemin teması | **5/5 PASS** | [Sürüş ölçümleri](drive.json); fiziksel robot değildir. |
| Gazebo Harmonic RevF1 | Fabrika SLAM, AMCL ve Nav2 regresyonu | **4/4 haritalama, 15/15 navigasyon PASS** | [Haritalama](mapping.json), [Nav2](navigation.json), [kaydedilen harita](factory.yaml); fiziksel sensör değildir. |
| Fiziksel STM32/robot | PWM, akım, enkoder işareti, LiDAR/IMU kalibrasyonu, durma mesafesi | **YAPILMADI** | Kart ve sensörler bağlanmadı. |

## Emülatör uçtan uca kanıtı

Canlı ROS 2 eklentisi UART PTY üzerinden emülatöre bağlandı. Normal 0,25 m/s komutta hedef ve ölçülen tekerlek hızı **29,8 RPM**, 2 s komut sonrası tekerlek odometrisinde x **0,4035 m** ölçüldü. İleri ve geri işaretleri, 80 RPM sınırı, sıfır PWM ile başlama, odometri ve eklem durumları doğrulandı. Bu konum değerinin mutlak doğruluğu emülatörün kendi hız modeline göredir.

Bozuk CRC reddi, kayıp yanıt, yanlış sıra, imkânsız 200 RPM geri besleme, sabit sol enkoder, mekanik sıkışma emülasyonu, ters sol yön, UART kesintisi, bağlantı yeniden kurulduğunda arıza kilidi ve reset sonrasında kendiliğinden hareket olmaması [JSON raporundaki](emulator.json) ayrı kontrollerdir. Sabit enkoder ve sıkışma senaryolarının ikisinde de motor arıza bit 64, ters yön senaryosunda bit 128, bağlantı gözetimi olayında firmware arıza bit 32 görüldü; tüm arıza durumlarında hedef ve PWM sıfırlandı. CRC bozma sonrasında 300 ms firmware bağlantı gözetimi arızayı kilitledi; bu beklenen güvenli davranıştır.

Motor sıkışması ile sabit/kopmuş enkoder **aynı geri besleme semptomunu** üretir. Bu test algılama ve durdurmayı kanıtlar, sıkışmanın fiziksel sebebini kanıtlamaz. Düşük hızda veya başlangıçta yanlış arıza tetiklenmemesi firmware host `robot_safety` testinde kontrol edildi; uzun süreli sahada yanlış pozitif oranı ölçülmedi.

## Gazebo ve önceki 4C ile ilişki

Gazebo regresyonu mevcut RevF1 sayısal ikizinin korunmasını sınar. STM32 fiziksel backend'i Gazebo robot tanımının yerine geçmez. Güncel koşuda SLAM haritası 0,05 m çözünürlükle kaydedildi; olağan hedefe **0,2076 m** hata ve **15,991 s** simülasyon süresiyle, engel sonrası hedefe **0,2129 m** hata ve **45,219 s** ile ulaşıldı. Engel costmap üzerinde 100 maliyet olarak görüldü ve yeni yol açıklığı **0,672 m** oldu. Ulaşılamayan hedef ABORTED, görev iptali CANCELED döndü; iptalde durma **0,86 s**, LiDAR kesintisinde durma **1,00 s** simülasyon zamanıydı. Fabrika görevlerinde çarpışma mesajı çıkmadı, çarpışma probu ölçüm hattını doğruladı. `map → odom → base_link` TF sahipliği, EKF ve `TwistStamped` doğrulandı.

Ayrı RevF1 sürüş koşusunda 0,25 m/s ileri hareket **0,414 m**, geri dönüş sonunda ilk noktaya uzaklık **0,103 m**, yerinde dönüş **1,156 rad** ve dönüş sırasında yer değiştirme **0,076 m** idi. Son EKF konum hatası **0,094 m**, yön hatası **0,0023 rad** olarak ölçüldü. Sol/sağ tahrik ve ön/arka destek tekerleklerinin dördü de `ground_plane` ile temas etti.

Önceki Milestone 4C [RevF1 raporunda](../revf1/report.md) olağan hedef hatası **0,1763 m**, engel sonrası hedef süresi **20,319 s** idi. Güncel tek koşuda olağan hata **0,0313 m** daha yüksek ve engel sonrası süre **24,900 s** daha uzun çıktı. Makine yükü ve simülasyon koşulları sabitlenmedi; bu fark performans eğilimi olarak yorumlanmaz. Tek koşudan güvenilirlik veya donanım performansı çıkarılmaz.

## Tekrarlama komutları

```bash
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --base-paths src --packages-select smartdrive_description smartdrive_control smartdrive_simulation smartdrive_navigation
source install/local_setup.bash

cmake -S firmware -B build/hardware/firmware-host -DSMARTDRIVE_SANITIZERS=ON
cmake --build build/hardware/firmware-host
ctest --test-dir build/hardware/firmware-host --output-on-failure

g++ -std=c++17 -Wall -Wextra -Werror -I src/smartdrive_control/include tools/hardware/test_conversion.cpp -o build/hardware/test_conversion
build/hardware/test_conversion

# Üç terminal: emülatör, ROS, test.
python3 tools/hardware/stm32_emulator.py --link build/hardware/test-pty --control-socket build/hardware/test-control.sock --events build/hardware/emulator-events.jsonl
ros2 launch smartdrive_control hardware.launch.py serial_port:=$PWD/build/hardware/test-pty
python3 tools/hardware/integration_test.py --control-socket build/hardware/test-control.sock --report build/hardware/integration-report.json

SMARTDRIVE_ROBOT_VARIANT=revf1 bash tools/navigation/run_headless.sh build/hardware/gazebo-regression all
```

Bu uygulamadaki yazılımsal stop, hata kilidi ve watchdog **sertifikalı acil durdurma** değildir. Fiziksel kuruluma geçmeden güç kesme, mekanik durma, kablo kopması, gerçek enkoder yönü/ölçeği ve operatör güvenliği ayrıca doğrulanmalıdır.
