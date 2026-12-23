# SmartDrive — İlerleme

## 22 Aralık 2026 · RevF2 P01

- SLAM üst sınırı sanal LiDAR’a göre 10 m olarak güncellendi. RevF2 sürüş kontrolünde altı ölçüt geçti.
- [P01 sanal istasyon arayüzü](engineering/revf2/README.md) ve odometri, duruş, yük, model sürümü kontrolleri eklendi.
- 102 birim ve entegrasyon testi ile V2 kurulumu yeniden derlendikten sonra 31 mobil kol testi geçti. Mevcut firmware arayüzü korunuyor.

## Milestone 1 — Fiziksel model ve Gazebo temeli

### Tamamlanan kapsam

- [x] İlk Xacro modelini `backups/milestone1/` altında koru.
- [x] AMR gövdesi, detaylı tekerlek/jantlar, tamponlar ve yük platformu oluştur.
- [x] Ön/arka durum lensleri ile LiDAR/kamera için görsel montaj yerleri ekle; etkin sensör/ışık izlenimi verme.
- [x] Çarpışma geometrilerini görsel detaylardan ayır; kütle ve inertia tanımla.
- [x] İki tahrik tekerleği ve bir destek bilyesi ile üç temas geometrisi kur.
- [x] `smartdrive_description` görüntüleme launch dosyasını ve RViz konfigürasyonunu ekle.
- [x] `smartdrive_simulation` paketi, hafif dünya, robot spawn ve simülasyon saati köprüsünü ekle.
- [x] Türkçe öğrenme ve kullanım dokümantasyonu oluştur.

### Doğrulama kaydı

| Kontrol | Sonuç | Not |
| --- | --- | --- |
| `xacro` → URDF | Başarılı | `build/milestone1/smartdrive.urdf` üretildi. |
| `check_urdf` | Başarılı | `smartdrive` ağacı ve eklemleri parse edildi. |
| `gz sdf --check` | Başarılı | Dünya ve URDF'den çevrilmiş SDF geçerli. |
| SDF inertia/friction incelemesi | Başarılı | Kütle 22.65 kg; COM x = −1.6 mm, z = 1.6 mm. μ değerleri SDF'e aktarıldı. |
| `colcon build --symlink-install` | Başarılı | `smartdrive_description` ve `smartdrive_simulation` derlendi. |
| Gazebo'ya spawn | Başarılı | Gazebo Sim 8.15.0; `ros_gz_sim create` “Entity creation successful” verdi. Aynı isimli önceden açık Gazebo'larla çakışmaması için doğrulama ayrı `GZ_PARTITION` kullandı. |
| Fizik altında denge/temas | Başarılı | Dinamik poza göre gövde z = 0.174999 m; tekerlek ve destek temas altları z ≈ 0 m. |
| ROS `/clock` köprüsü | Başarılı | `ros2 topic echo /clock --once` simülasyon zamanı örneği aldı. |
| Simülasyon performansı | Ölçüldü | 5.944 s gerçek sürede 4.733 s sim süresi; ortalama RTF ≈ 0.80. Anlık RTF WSL2 yüküne göre değişti. |
| RViz launch | Başarılı | Simülasyonla birlikte, ikinci `robot_state_publisher` açmadan RViz ve joint GUI başlatıldı; GUI robot tanımını aldı. OpenGL 4.5 görüldü. |

### Gözlenen uyarılar

- `robot_state_publisher`, kök `base_link` inertia değerinin KDL ağacında desteklenmediğine dair bilgilendirme verdi. Düğüm başlatıldı ve TF yayımladı; Gazebo fizik modeli inertia değerlerini kullandı. `base_footprint` köküne geçiş denendi ancak Gazebo Harmonic'in URDF sabit-eklem birleştirmesi modeli bozduğu için geri alındı.
- RViz, WSL grafik sürücüsünde OpenGL 4.5 ile açıldı. Gerçek donanım üzerinde inertia ve sürtünme değerleri henüz ölçülmedi.

## Milestone 2 · Hareket, klavye ve odometri

Modelde 60 × 40 × 16 cm gövde, 22,65 kg toplam modellenen kütle ve arka destek bilyesi korundu. Xacro ve sürüş kontrolcüsü 0,080 m yarıçap ile 0,420 m iz genişliğini aynı YAML dosyasından okur. Fizik ve dünya ayarları Milestone 1 ile aynıdır. Her iki sürümde üretilen fizik ve görsel URDF ağaçları XML olarak birebir eşleşti.

### Test ortamı ve yapısal sonuçlar

Gazebo Sim 8.15.0 ve ROS 2 Jazzy üzerinde çalıştırıldı. `gz_ros2_control` 1.2.20, Controller Manager 4.50.0 ve Diff Drive Controller 4.43.1 ikilileri, Jazzy paket arşivlerinden workspace içindeki `build/m2` dizinine açıldı. Kurulu teleop sürümü 2.4.1. Sistem kurulumu yapılmadı. Bu workspace'te `source install/setup.bash` sonrasında workspace kökünden `source build/m2/env.bash` ile aynı ikililer kullanılabilir. Temiz kurulum için README'deki sistem paketleri gerekir.

| Kontrol | Beklenen | Gözlenen |
| --- | --- | --- |
| Xacro / URDF / SDF | Tekerlek eklemleri ve geçerli dünya | `xacro`, `check_urdf`, robot ve dünya için `gz sdf -k` geçti |
| Derleme | 3 paket | `colcon build --symlink-install` geçti |
| Manager ve aktivasyon | Bir manager, iki aktif kontrolcü | `drive` ve `joint_state_broadcaster` active |
| Donanım | Her teker için velocity komutu, position ve velocity geri beslemesi | İki tekerin komut arayüzü claimed, dört durum arayüzü mevcut |
| ROS konuları | Stamped komut, tek odometri, tek eklem durumu ve tek saat kaynağı | `/cmd_vel` TwistStamped. `/odom` drive, `/joint_states` broadcaster, `/clock` köprü. Test yayıncısı kapanınca `/cmd_vel` yayıncısı kalmadı |
| TF | `odom → base_link` kontrolcüden, eklem ve sabit dönüşümler robot tanımından | `/tf` üzerinde drive ve robot_state_publisher, `/tf_static` üzerinde robot_state_publisher. `tf2_echo odom base_link` hareket sonrası dönüşümü okudu. Simülasyonda eklem GUI'si açılmadı |
| RViz | `odom` sabit çerçeveli görünüm açılır | OpenGL 4.5 ile hareket görünümü başlatıldı. Görsel inceleme kullanıcı egzersizinde tekrarlanabilir |
| Kapat / aç | Aynı ROS domain ve Gazebo partition ile temiz başlangıç | Gazebo sunucusu ve istemcisi ayrı süreçler olarak temiz kapandı. Sonraki başlangıçta iki kontrolcü yeniden etkinleşti |

### Hareket ve odometri

Her hareket 1,8 simülasyon saniyesi komutlandı. Ardından 1,4 saniye sıfır komut gönderildi. Her satırda hareket başlangıcını sıfırladım. İleri yer değiştirme, başlangıç yönündeki izdüşümdür. Düz sürüş odometri ve Gazebo konumu arasındaki fark 4 mm altında kaldı. Yerinde dönüşte Gazebo yaw değişimi odometriden yaklaşık 0,11–0,12 rad daha büyük çıktı. Odometri tekerleklerden ve ideal çap/iz varsayımından hesaplanır. Milestone 1'in temas geometrileri ve 10 mm aks ofseti korundu.

| Hareket | İdeal son sol / sağ (rad/s) | İdeal yer değiştirme (m) / yaw (rad) | Ölçülen sol / sağ (rad/s) | ROS odom (m / rad) | Gazebo (m / rad) |
| --- | ---: | ---: | ---: | ---: | ---: |
| İleri, 1 m/s istek | +6,250 / +6,250 | +0,650 / 0 | +6,250 / +6,250 | +0,648 / 0 | +0,649 / 0 |
| Geri, −1 m/s istek | −6,250 / −6,250 | −0,650 / 0 | −6,250 / −6,250 | −0,643 / 0 | −0,646 / 0 |
| Sol, +2 rad/s istek | −2,625 / +2,625 | 0 / +1,300 | −2,625 / +2,625 | 0 / +1,285 | +0,008 / +1,397 |
| Sağ, −2 rad/s istek | +2,625 / −2,625 | 0 / −1,300 | +2,625 / −2,625 | 0 / −1,285 | +0,008 / −1,409 |
| Kavis, 0,2 m/s ve 0,4 rad/s | +1,450 / +3,550 | +0,299 / +0,640 | +1,450 / +3,550 | +0,295 / +0,630 | +0,294 / +0,686 |

Gazebo gövde yüksekliği 0,174999–0,175002 m, en büyük eğim yaklaşık 0,011° idi. Model devrilmedi. Poz ve temas geometrisi üç desteğin düz zeminde kaldığıyla uyumluydu. Temas kuvveti sensörü bulunmadığından her desteğin taşıdığı yük ölçülmedi.

### Sınırlar, duruş ve zaman

| Deneme | Beklenen | Ölçüm ve sonuç |
| --- | --- | --- |
| Hız sınırı | ±0,5 m/s, ±1,0 rad/s | Sınırı aşan komutlar `/drive/cmd_vel_out` üzerinde her iki işarette hedef sınıra kırpıldı |
| Hızlanma ve yavaşlama | Doğrusal 0,5 m/s², açısal 1,0 rad/s² | İleri, geri ve dönüşte rampaların çoğu bu eğimde. Ardışık çıktı damgalarından hesaplanan tekil hızlanma ve frenleme örneklerinde mutlak eğim 0,56–0,57 m/s² ve 1,11–1,14 rad/s² değerlerine ulaştı. Her örnekte kesin sınır doğrulanmadı |
| Açık sıfır komutu | Her iki teker durur | İleri/geri ve iki dönüş yönünde sınırlandırılmış hız ve tekerlek geri beslemesi sıfıra indi |
| Yayıncı sıfır göndermeden kapandı | 0,5 s sonra fren başlar | 0,3 m/s'den fren başlangıcı 0,508 s. Sınırlandırılmış komut 1,098 s'de sıfıra indi. Gazebo poz farkında hız 1,108 s'de 5 mm/s altına düştü. Odometri hızı aynı eşiği 1,168 s'de geçti |
| Simülasyon pause / resume | `/clock` durur ve devam eder | 0,25 m/s komutu varken 1,50 s gerçek süre duraklatıldı. Simülasyon saati 0,000 s ilerledi ve son komut tutuldu. Devam edince fren başlangıcı son damgadan 0,505–0,511 sim s sonra gözlendi |
| Klavye tuşu bırakma | Yeni komut yok ve timeout duruşu | Sahte terminalde gerçek teleop düğümüne klavye olayları gönderildi. Son tuştan 0,999 sim s sonra sınırlı hız sıfırdı |
| Klavyede Ctrl+C | Sıfır komutu yayımlanır | `/cmd_vel` üzerinde son sıfır mesajı alındı |
| Terminal kapanması | Ani kapanışta timeout duruşu | Sahte terminal kapatıldığında teleop SIGHUP ile durdu. Son sıfır komutu gelmedi. Sınırlı hız son damgadan 0,995 sim s sonra sıfırdı |

Gazebo'nun 1 ms fizik adımına karşılık kontrolcü 100 Hz çalışır ve eklenti bu farkı bildirir. KDL'nin kök inertia uyarısı sürer. Gazebo donanımı başarıyla etkinleşti. Eklenti donanım başlatılırken ayrı executor düğümü ve donanım okuma/yazma istatistikleri için uyarı verdi. Bu iki uyarı kontrolcü aktivasyonunu veya tekerlek durum yayınını engellemedi.

### Performans

Grafik arayüzsüz hareket ölçümünde simülasyon/gerçek süre oranı yaklaşık 0,85 oldu. Milestone 1'de arayüz açıkken ölçülen yaklaşık 0,80 değerini aynı modda değerlendirmek için Gazebo GUI ile 5,962 s gerçek sürede 4,463 s simülasyon zamanı ölçüldü. RTF yaklaşık 0,75 oldu. Ölçüm pencereleri ve WSL2'deki diğer süreç yükleri değiştiği için sonuçlar kontrollü performans karşılaştırması değildir.

## Milestone 2B · Embedded C motor kontrol laboratuvarı

Başlangıç `0d8607b322b0a8fec7207ddab59f860560c46024`. `src/` altındaki ROS 2 ve Gazebo kodu bu aşamada değişmedi. C11 çekirdeği `firmware/core` altında, sanal motor ve deneyler `firmware/host_lab` altında derleniyor.

### Derleme ve test

| Kontrol | Gerçek sonuç |
| --- | --- |
| GCC 13.3.0, C11, Release | Derleme `-Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror` ile geçti. |
| Yalnız kontrol çekirdeği | `SMARTDRIVE_HOST_LAB=OFF` ile statik kütüphane derlendi. Çekirdek derlemesine motor modeli dahil edilmedi. |
| CTest | 10/10 geçti. P/PI/PID, anti-windup, iki yönde encoder sarma, geçersiz hedef ve zaman adımı, bağımsız motorlar, yön değişimi, timeout ve reset kapsandı. |
| ASan ve UBSan | Debug GCC derlemesinde aynı 10/10 test geçti. Sanitizer hatası raporlanmadı. |
| Determinizm | Aynı ikiliyle yapılan iki çalıştırmada altı deneyin CSV dosyaları bayt düzeyinde eşleşti. |
| STM32 | NUCLEO-C031C6 ve CubeIDE için adaptör planı belgelendi. ARM derlemesi, kart ve fiziksel motor testi yapılmadı. |

### Deney sonuçları

Artış süreleri model hızının 5 RPM'den 45 RPM'ye ulaşması üzerinden ölçüldü. Kalıcı hata, 50 RPM hedefi eksi pencere sonundaki ortalama model hızıdır.

| 50 RPM adımı | Yükselme | Aşım | Geç dönem hatası |
| --- | ---: | ---: | ---: |
| Açık çevrim, yük öncesi | 0,55 s | 0,00 RPM | +0,01 RPM |
| P | 45 RPM'ye ulaşmadı | 0,00 RPM | +11,11 RPM |
| PI | 0,17 s | 0,31 RPM | −0,01 RPM |
| PID | 0,20 s | 2,04 RPM | ≈0,00 RPM |

- **Yük adımı.** 3,00 s'deki yükten sonra açık çevrim 30,00 RPM, PI 49,99 RPM ortalama model hızına geldi.
- **Yön değişimi.** Sol motor 2,50 s'de ters hedefe geçti. Encoder hızı eşik altına inene kadar PWM sıfır kaldı. Negatif PWM 3,09 s'de başladı. Sağ motor yaklaşık −40 RPM'de kaldı.
- **Doyum.** Yüklü 80 RPM isteğinde tam PWM toplam 1,55 s uygulandı. Yük kaldırılıp hedef 30 RPM yapılınca model hızı hedefe yaklaştı.
- **Güvenli çıkış.** Encoder arızasında 2,00 s'de PWM sıfırlandı. Timeout testinde 1,90 s'deki son komuttan tam 0,50 s sonra sıfırlandı. Her iki deneyde model hızının 1 RPM altına düşmesi 0,98 s daha sürdü. Reset ve enable tek başına hareket üretmedi. İlk yeni komut 3,70 s'de tekrar PWM üretti.

CSV'ler ile CTest ham kayıtları README komutlarıyla `build/embedded-lab` altında üretilir. Grafikleri ve model varsayımlarını eğitim belgesinde bulabilirsin. [Milestone 2B eğitim ve deneyler](docs/learning/milestone-02b-embedded-control.md)

### Milestone 2 ivme ölçümünün incelenmesi

İlk rapordaki 0,57 m/s² ve 1,14 rad/s², komut çıkışının ardışık `TwistStamped.header.stamp` değerleri ile hesaplanan `|Δv|/Δt` ve `|Δω|/Δt` değerleriydi. Gövde ivmesi ya da kontrolcünün kullandığı iç periyot doğrudan ölçülmemişti.

Aynı Gazebo ve Jazzy sürümleriyle ayrı oturumda ileri, geri ve iki dönüş rampasını yeniden örnekledim. En büyük ölçülen eğimler **0,556 m/s²** ve **1,111 rad/s²** oldu. İkisi de damga farkı **9 ms** iken görüldü. Hız farkları 0,005 m/s ve 0,010 rad/s idi. Bu farkları 10 ms'ye böldüğümüzde sırasıyla 0,5 m/s² ve 1,0 rad/s² elde edilir. Yeniden ölçümde 801 doğrusal hız değişiminin 1'i ve 800 açısal hız değişiminin 4'ü sınırı 0,005 birimden fazla geçti. Bağlam için kullanılan yerel örnekler `build/m2/m2b-timing.csv` altında.

Controller Manager 4.50.0, kontrolcünün güncelleme periyodunu hesaplarken tetik saatini okur. Güncellemeye iletilen zaman damgası ayrı bir saat okumasından gelir. Diff Drive 4.43.1, hız limitine güncelleme periyodunu verir ve mesajın başlığına iletilen zaman damgasını yazar. Bu iki sürenin farklı ölçülmesi, 9 ms üzerinden görülen tepeyi açıklayabilecek bir mekanizmadır. İç periyot örnekleri kaydedilmedi. İlk rapordaki 0,57 ve 1,14 değerlerinin kesin nedeni doğrulanamadı. [Controller Manager 4.50.0](https://github.com/ros-controls/ros2_control/blob/4.50.0/controller_manager/src/controller_manager.cpp#L3457-L3489) · [Diff Drive 4.43.1](https://github.com/ros-controls/ros2_controllers/blob/4.43.1/diff_drive_controller/src/diff_drive_controller.cpp#L156-L180)

KDL, inertia taşıyan kök `base_link` için uyarı veriyor. Robot State Publisher ve Gazebo test oturumunda çalıştı. Gazebo'nun 1 ms fizik adımı ile kontrolcünün nominal 10 ms güncelleme aralığı farklıdır. Eklentinin periyot uyarısı bu farkı bildirir. Fark tek başına ivme tepesinin nedeni olarak doğrulanmadı.

Temiz klonda `build/m2` ikilileri bulunmaz. Gazebo hareket denemeleri için Jazzy bağımlılıklarının kullanıcı tarafından kurulması gerekir. Yerel Embedded C derlemesi bu paketlere ihtiyaç duymaz.

## Milestone 2C · STM32 embedded firmware

Doğrulama 1 Aralık 2026’da `feature/stm32-firmware` dalında, STM32 uygulamasının `31e0982` sürümü üzerinden yürütüldü. ROS 2/Gazebo paketleri ve Milestone 2B C11 çekirdeği kaynak karşılaştırmasında aynı kaldı. [Pin tablosu ve eğitim](docs/learning/milestone-02c-stm32.md)

### Arıza incelemesi

- Paylaşılan manuel oturumda `SMARTDRIVE synthetic-encoder iwdg-off` ve sağlıklı `STATUS` görüldü. `ENABLE` sonrasında hedef gecikince `fault=3 lf=16 rf=16` oluştu. Bu, 50 kontrol adımı tamamlandıktan sonraki kontrol tick’inde çalışan komut timeout’udur.
- Eski ELF, RFC2217 ile yaklaşık 100 ms aralıklı RPM yenilemesinde `fault=4 timeFault=1` hatasını yeniden üretti. Tanılama sayaçları eklenmiş eski gözetim yolu iki tekrarda yalnızca `missing` sayacını artırdı. `period`, `budget` ve `pending` sayaçları sıfır kaldı.
- İkinci tanılama kaydında `lastTick=219 lastCycles=578328 lastFlags=8` ölçüldü. 48 MHz’de bu 12.048,5 µs demektir. VCD’de iki EN, 219. PA5 kenarından 2.048,5 µs sonra kapandı. Bir sonraki PA5 kenarı tam 10.000 µs sonra geldi. Bu gözlem, Wokwi’de eski foreground yolunun okuduğu SysTick ile logic analyzer zamanı arasında bir periyotluk fark olduğunu gösterir. Fiziksel kartta aynı test yapılmadı. Wokwi’nin iç zamanlama davranışının mekanizması ölçümden belirlenemiyor.
- Eski ISR, 8 ms iş bütçesini PWM/DIR/EN uygulamasından önce ölçüp bitiriyordu. Host regresyonu eski ISR’de PWM uygulaması sırasında oluşan bütçe aşımını yeniden üretti. Güncel ISR uygulama öncesi denetimi korur, motor çıkışları güncellendiğinde ikinci kez ölçer ve aşımda iki EN’yi kapatır.
- Ön plan her turda PRIMASK ile kesme kapatmak yerine normal durumda kilitsiz ölçer. 12 ms sınırı geçilirse, son ISR başlangıcı ve SysTick kısa bir kritik bölgede yeniden okunur. 9,5–10,5 ms ISR aralığı, 8 ms iş bütçesi, 12 ms kesme gözetimi ve motor timeout’u korunur.

### Doğrulanan ortam

| Kontrol | Sonuç |
| --- | --- |
| GCC 13.3.0 ve CTest | **PASS 16/16**. Mevcut 11 test ve beş TIM14 regresyonu geçti. |
| ASan, UBSan ve LeakSanitizer | **PASS 16/16**. Sandbox içindeki ptrace kısıtı LeakSanitizer’ı engelledi. Aynı testler WSL’de sandbox dışında leak kontrolü açıkken geçti. |
| Windows → WSL ve RFC2217 | **PASS**. Windows TCP istemcisi WSL IP’sindeki port 4000’e ulaştı. Windows loopback denemesi başarısız oldu. WSL PySerial, WSL loopback portunda Wokwi UART cevaplarını aldı. |
| Wokwi CLI 0.29.1 | **PASS** devre lint. **BLOKE** smoke senaryosu, `WOKWI_CLI_TOKEN` bulunmadığı için başlamadı. |
| STM32 derlemeleri | **PASS**. Windows CubeIDE ARM GCC 14.3.1 ve STM32CubeC0 1.4.1 ile iki ELF derlendi. Mevcut çekirdeğin `pid.c` enum alt sınırı için `-Wtype-limits` uyarısı sürüyor. |
| Fiziksel NUCLEO-C031C6 | **YAPILMADI**. ST-LINK ile yükleme, quadrature encoder, IWDG reseti, elektriksel PWM/DIR/EN ve fiziksel motor tepkisi açık. |

### Bellek

| Profil | Flash / 32 KiB | Statik RAM / 12 KiB | Stack rezervi | Statik RAM + stack |
| --- | ---: | ---: | ---: | ---: |
| `board` · timer encoder ve IWDG | 12.084 B (%36,88) | 728 B (%5,92) | 2.048 B | 2.776 B |
| `wokwi` · sentetik encoder | 11.956 B (%36,49) | 744 B (%6,05) | 2.048 B | 2.792 B |

Flash toplamı RAM’e yüklenecek 4 bayt başlangıç verisini de içerir. Linker en az 2 KiB stack alanı bırakır. Çalışma zamanı stack tepesi ölçülmedi. ELF giriş noktası ve TIM14, USART2 ve HardFault sembolleri incelendi. İlk stack adresi `0x20003000`.

### Wokwi simülasyon sonuçları

| Senaryo | Sonuç | Ölçüm |
| --- | --- | --- |
| Başlangıç, UART komut ve cevap | **PASS** | Açılış başlığı UART TX VCD’sinde görüldü. İki EN düşük başladı. 99/99 `STATUS` satırı RFC2217 kaydıyla eşleşti. |
| ENABLE ve DISABLE | **PASS** | ENABLE sonrası yeni hedefe kadar PWM sıfır. DISABLE sonrası iki EN ve iki PWM pini düşük. |
| İleri, geri ve zıt yönler | **PASS** | Her fazın son üç örneği hedef başına ±4 RPM bandında. VCD DIR çiftleri sırasıyla 1/1, 0/0 ve 1/0. |
| 20 kHz PWM ve görev oranı | **PASS** | 822 ölçümde iki kanalda 50 µs periyot. Kararlı örnek pencerelerinde %19,80–30,75 görev oranı ve UART ile en fazla 0,05 yüzde puanı fark. |
| Sentetik encoder ve PI | **PASS** | ±25 RPM hedeflerinde son kararlı örnekler mutlak 23,4 veya 26,3 RPM. 2048 sayım/tur ve 10 ms örnekleme ile tek sayım yaklaşık 2,93 RPM. |
| Geçersiz komutlar ve ±80 RPM | **PASS** | Sekiz bozuk/sınır dışı satır `ERR command` döndürdü. Her iki kanal için +80 ve −80 kabul edildi. |
| Komut timeout’u ve çıkışların kapanması | **PASS** | `fault=3 lf=16 rf=16`. Son RPM yanıtının ilk bitinden iki EN’nin ortak düşüşüne **508,344 ms**. EN’ler aynı VCD zaman damgasında düştü. PWM’ler takip eden 50 µs içinde sıfırlandı. |
| Fault kilidi, RESET ve yeniden etkinleştirme | **PASS** | Fault sırasında RPM ve ENABLE reddedildi. RESET hedefi geri yüklemedi. ENABLE ve yeni RPM ile sürüş tekrar doğrulandı. |
| 100 Hz döngü ve zamanlama | **PASS** | 2.885 PA5 aralığında 9.992,975–10.007,300 µs, medyan 10.000,000 µs. En yüksek `work_us` 2.200. Dört zamanlama sayacı sıfır. |
| Uzun UART yükü | **PASS** | 808 tick boyunca 82 partide 656 RPM onayı. Host gönderim aralığı medyan 100,755 ms. `timeFault=0`, en yüksek `work_us=2197`. |

İlk uzun VCD yakalamaları VS Code’un bir milyon geçiş sınırında kesildi. Aynı senaryolar `--short-capture` ile eksiksiz kaydedildi. Sekiz saniyelik yük fazı UART kaydında ayrıca doğrulandı.

### Kanıt dosyaları

- `build/stm32/validation/final/` tam kısa koşunun `smartdrive.vcd`, `uart.jsonl`, `status.csv`, `uart-results.json`, `vcd-results.json` ve dört mühendislik grafiğini içerir. VCD ölçümleri `control-period.csv`, `pwm-period.csv`, `motor-gpio.csv` ve `vcd-uart.csv` içindedir.
- `build/stm32/validation/run-2/` sekiz saniyelik UART yükü dahil uzun koşunun transcript, telemetri, sonuç ve `rpm-pwm-timing.png` grafiğini içerir.
- `build/stm32/validation/baseline/` eski ELF’in UART hata kaydını, tanılama VCD’sini ve arıza anının `timing-fault-vcd.png` grafiğini içerir.
- `build/stm32/validation/` içindeki `ctest.log`, `ctest-sanitizers.log`, `board-build.log`, `wokwi-build.log`, `wokwi-lint.log` ve `wokwi-cli.log` araç çıktılarıdır. `build/` yerel üretilen dosyaları tutar.

**Milestone 2C durumu.** Firmware doğrulaması Wokwi ve host kapsamında tamamlandı. Fiziksel NUCLEO-C031C6 doğrulaması açık.

Kapanışta CTest 16/16 ve ASan/UBSan/LeakSanitizer 16/16 tekrar geçti. İki ARM profili yeniden derlendi ve bellek değerleri aynı çıktı. Kaydedilmiş iki UART koşusunun 12’şer kontrolü ve yeniden çalıştırılan VCD analizinin 15 kontrolü geçti. 2C, `1b5cb4d` commit’iyle GitHub’daki `feature/stm32-firmware` dalına gönderildi. [2C kapanış commit’i](https://github.com/salih12s/SmartDrive/commit/1b5cb4dbb035518689465b8fc376b0aac65d4e31)

## Milestone 3A · Mechanical & electronic system design

Başlangıç `feature/mechatronics-design` dalında `1b5cb4d`. Mekanik tasarım 600 × 400 × 160 mm gövde, Ø160 × 35 mm tahrik tekerleri, 420 mm iz ve üç temas noktası kullanıyor. 10 kg yük, 0,50 m/s ve 22,65 kg boş kütle üzerinden model hedefi. URDF, ROS 2/Gazebo yapılandırması ve firmware parametreleri kaynak karşılaştırmasında aynı kaldı. [Eğitim ve tasarım kılavuzu](docs/learning/milestone-03a-mechatronics.md)

| Tasarım kararı | Sonuç |
| --- | --- |
| İki bağımsız tahrik mili ve 1:1 aktarım | Tekerlek cebi ve yataklar mekanik zarfın parçası. Tasarım CoM’u yer ölçümüyle doğrulanacak. Öne/yana kaymış yükte model arka temas kaybı gösterdi. |
| Kuvvet, tork ve hız | 10 kg, 5° ve 0,35 m/s² için 47,31 N ve 1,50 payla tekerlek başına 2,84 N·m. Düz 0,50 m/s, 59,68 RPM gerektiriyor. Birleşik 0,50 m/s + 1 rad/s isteğinin dış tekeri 84,75 RPM istedi. 80 RPM’ye orantılı sınırlama araca eklendi ve 75 RPM varsayılan yüklü zarf ayrıca denetlendi. |
| Batarya ve dağıtım | 25,6 V/10 Ah LiFePO₄ adayında 184,32 Wh kullanılabilir enerji varsayımıyla düz seyir 5,04 saat, 5° rampa seyri 2,86 saat. Üç saatlik rampa için 10,50 Ah model gereksinimi. İki motor anma noktasındaki 10,10 A paket hesabı standart 10 A değerini aşıyor. 24 V regüle tahrik rayı ve ayrı 5 V/24 V yardımcı raylar tasarlandı. |
| Emniyet yolu | Çift NC acil durdurma, izlenen manuel reset, seri DC kontaktörler, bağımsız sürücü inhibit’i, yeniden hareket kilidi ve rejeneratif enerji emişi için arayüzler tanımlandı. 15 FMEA maddesinin fiziksel kapanışı açık. |

| Doğrulama | Sonuç |
| --- | --- |
| Bağımsız Python aracı | **PASS 15/15**. Yedi hesap senaryosu, beklendiği gibi sınırı aşan örnekler dahil, JSON ve CSV olarak üretildi. Repo geometrisi ve firmware sabitleri karşılaştırıldı. |
| ROS 2 / URDF | **PASS**. Üç paket derlendi, dört benzersiz lint testi ve `check_urdf` geçti. Doğrudan HTTP şema erişimi başarısız oldu. Lint, resmî REP-149 şemasını yerel XML kataloğundan kullanarak tekrar geçti. |
| Gazebo başsız hareket | **PASS**. Mevcut yerel Jazzy bağımlılık katmanıyla iki kontrolcü `active`. 0,20 m/s komutla 1,500 simülasyon saniyesinde `/odom` boyunca +0,2570 m ilerleme gözlendi. |
| CAD ve diyagramlar | **PASS**. OpenSCAD 2021.01, düzenlenebilir paketleme modelini CSG’ye aktardı. Dört SVG, XML olarak doğrulandı. |
| Fiziksel donanım | **AÇIK**. Parça seçimi, tork-devir eğrisi, gövde/CoM, encoder, IWDG, akım/ısı, fren, duruş mesafesi ve güvenlik doğrulaması bekliyor. Adaylar satın alınmadı ve sertifikasyon yapılmadı. |

Hesap raporları ve doğrulama kayıtları `build/mechatronics/` ve `build/stm32/validation/closure/` altında. Kaynaklar `engineering/mechatronics/` içinde, şekiller eğitim belgesinde. [BOM](engineering/mechatronics/design/bom.csv) · [FMEA](engineering/mechatronics/design/fmea.csv) · [Kablo bağlantıları](engineering/mechatronics/design/wiring.csv)

**Milestone 3A durumu.** Sistem tasarımı, hesaplama aracı, yerleşim ve doğrulama dosyaları hazır. Fiziksel kabul ve detaylı üretim tasarımı açık.

### 3A kapanışı ve açık mühendislik görevleri

Kapanış tekrarında Python 15/15, CTest 16/16, ASan/UBSan/LeakSanitizer 16/16, ROS 2 lint ve URDF kontrolleri geçti. OpenSCAD modelinin CSG dışa aktarımı ve dört SVG yeniden doğrulandı.

Gazebo tekrarında `/odom` **0,25701 m**, `/clock` penceresi **1,500 s** ve odometri damgaları arasındaki pencere **1,490 s** idi. Başlangıç bildirimi yaklaşık sıfır hızdaydı. Sabit 0,20 m/s varsayımı 0,300 m verir. Mevcut 0,50 m/s² ivme sınırı 0,40 s hızlanma ve aynı 1,500 s içinde **0,260 m** verir. 1,490 s örnek penceresine aynı ideal rampa uygulanınca **0,258 m** çıkar. Geriye yaklaşık **1 mm** fark kalır. Komut alma ve kontrol adımı fazları bu mertebeyi açıklayabilir. İlk komutun kontrolcüye ulaştığı an ayrı ölçülmedi. Odom başlangıcı ve sonu son alınan mesajlardan seçildi. [Sürüş limitleri](src/smartdrive_control/config/drive.yaml)

| Açık görev | Çıkış ölçütü |
| --- | --- |
| 3A-01 · Batarya sürekli akımı | 22,4 V’ta iki anma noktası hesabı **10,10 A**, adayın standart sürekli çalışma değeri 10 A. Motor eğrilerini ve iki motor eşzamanlı akımını sıcak/soğuk koşullarda ölç. BMS ve konvertörün akım payını, kalkışı ve kablo/sigorta koordinasyonunu doğrula. |
| 3A-02 · Üç saatlik rampa görevi | 5° seyirde model **2,86 saat** ve üç saat için **10,50 Ah** veriyor. Gerçek görev çevrimi ve kapasiteyi ölç. Paket değişirse kütle, CoM ve tüketim hesabını tekrar yap. |
| 3A-03 · CoM ve yük yerleşimi | Öne/yana kaymış 10 kg yükte model arka temas kaybı veriyor. Üç temas noktasını tart, CoM zarfı ve yük ankrajını ölç, eğim ve frenleme için kabulü göster. |
| 3A-04 · 24 V rejeneratif enerji | Doğrulanmadı. Konvertörün ters enerji davranışı, yerel dump/clamp boyutlandırması ve BMS açıkken 24 V ray gerilimi tekrarlı frenlemede ölçülecek. |

Fiziksel üretim, NUCLEO elektriksel doğrulaması, acil duruş ölçümü ve güvenlik kabulü açıktır. Odometri tekrarının CSV ve log dosyaları `build/mechatronics/closure/` altında.

## Milestone 3B · LiDAR, IMU ve sensör füzyonu

Başlangıç, GitHub’daki `feature/mechatronics-design` dalının `f5ed5af` commit’i. Çalışma dalı `feature/sensor-fusion`. Ortam ROS 2 Jazzy, Gazebo Harmonic 8.15.0, `ros_gz_bridge` 1.0.25 ve `robot_localization` 3.8.4. Başsız Gazebo sensör sunucusu Ogre2/EGL ve Mesa yazılım çizimiyle çalıştı. RViz2 görüntüsü WSLg üzerinden kaydedildi.

Sensör launch’ı `/scan`, `/imu/data`, `/odometry/wheel` ve `/odometry/filtered` yayınlarını açar. `odom → base_link` dönüşümünü EKF yayınlar. `laser_link` ve `imu_link` RSP’nin sabit dönüşümleridir. `/ground_truth/odometry` yalnız açıkça etkinleştirilen değerlendirme oturumunda köprülenir. EKF bu topic’e abone olmaz. Varsayılan hareket launch’ı `/odom` arayüzünü kullanır. Sensörler kapalı Xacro çıktısı 3A URDF ile kanonik XML düzeyinde eşleşti. STM32 ve C11 kaynakları korundu.

| Doğrulama | Gerçek sonuç |
| --- | --- |
| Başsız nominal rota ve topic kontrolleri | **15/15 PASS**. İleri, geri, yerinde dönüş, kare ve daire. LiDAR ön/sol **3,1256 / 2,8997 m**, referans yüzeyler **3,125 / 2,900 m**. |
| Gürültü ve gyro bias | **10/10 PASS**. Enjekte edilen +0,045 rad/s ortalama için ölçülen gyro-z ortalaması **+0,0486 rad/s**, σ **0,0309 rad/s**. EKF son yaw hatası **0,287 rad**. |
| Encoder ölçek hatası, kesinti ve toparlanma | **12/12 PASS**. İki EKF girdisi **1,101 s** kesildi. Kesintinin merkez penceresinde **49** filtre çıktısı alındı. Son açısal hız geri kazanıldı ve poz hatası kaldı. |
| Yük altında sol tekerlek kayması | **10/10 PASS**. 35 N ters yükle sol ve sağ tekerlek çevre hızı farkları **0,0848 / 0,0069 m/s**. Ön denemelerde yük olmadan sol tekerlek **0,025 m/s** kabul eşiğini aşmadı. |
| Zaman, TF, QoS, covariance | Nominal `/scan` **10,00 Hz**, IMU **49,80 Hz**, tekerlek **49,99 Hz**, EKF **49,93 Hz**, referans **50,00 Hz**. **2.803** odom TF damga ve pozu EKF ile eşleşti. Damgalar monoton ilerledi. LiDAR ve IMU best effort / volatile. Ham odometri reliable / transient local. EKF ve saat reliable / volatile. |
| Python ve C11 regresyonları | Sensör füzyonu **9/9**, 3A hesaplama **15/15**, host CTest **16/16** ve ASan/UBSan/LeakSanitizer **16/16**. |
| ROS ve eski sürüş regresyonu | Üç paket derlendi, dört ayrı ROS lint kontrolü ve iki Xacro/URDF kontrolü geçti. Varsayılan oturumda `/odom` üzerinden 1,500 s komut penceresinde **0,2570 m** ilerleme doğrulandı. |
| Varsayılan sensör oturumu | Beş beklenen akıştan gerçek mesaj alındı. Değerlendirme seçeneği kapalıyken ROS grafiğinde `/ground_truth/odometry` bulunmadı. |

Konum RMSE’si karede ham/EKF **0,1460 / 0,0101 m**, dairede **0,1044 / 0,0163 m**. Düz ileri sürüşte EKF **0,0117 m**, ham tekerlek **0,00016 m**. Bias koşulunda EKF konum RMSE’si **0,0985 m** oldu. Kaymada güçlü gyro ölçümü yaw hatasını azalttı ve **0,2360 m** son konum hatası kaldı. Ölçek hatası ve giriş kesintisi deneyleri, yalnız tekerlek hızı ve gyro ile mutlak konum hatasının giderilemediğini gösterdi.

Simülasyon uygulaması ve ölçümleri tamamlandı. Fiziksel LiDAR montaj ve menzili, IMU sıcaklık/bias kalibrasyonu, cihaz damgaları, gerçek encoder ve temas davranışı açık. 3A’nın fiziksel güvenlik ve kabul görevleri açık kalır.

[Eğitim, mimari, TF ve metrik tablosu](docs/learning/milestone-03b-sensor-fusion.md) · [RViz2 kaydı](docs/learning/figures/sensor-fusion/rviz.png) · [Karşılaştırma grafikleri ve CSV arşivi](docs/learning/milestone-03b-sensor-fusion.md#gazeboda-ölçülen-sonuçlar)

## Milestone 4 · SLAM, AMCL ve otonom navigasyon

3B, `29ce92b` commit’inde korundu. Milestone 4, `feature/autonomous-navigation` dalında geliştirildi. `smartdrive_navigation` paketi fabrika dünyasını, SLAM Toolbox, AMCL, Nav2 ve RViz yapılandırmalarını ve simülasyondan kaydedilen 5 cm çözünürlüklü fabrika haritasını içerir. Sürüş denetleyicisinin hız sınırları ile mekanik ve firmware kaynakları korunur.

Yerel Gazebo haritalama koşusunda 1.194 dolu ve 22.461 boş hücre gözlendi. SLAM Toolbox `map → odom` yayınladı. EKF odometrisiyle 5.486/5.486 `odom → base_link` damga ve pozu eşleşti. RViz **Nav2 Goal** ile `(-1,59, -0,79)` m hedefi verildi ve Nav2 görevi başarılı bitirdi. [Haritalama JSON raporu](docs/learning/results/navigation/mapping.json) · [RViz hedef sonucu](docs/learning/results/navigation/rviz-goal.png)

Dört ROS paketi derlendi. ROS lint kontrolleri, 6 navigasyon yapılandırma testi, 9 sensör füzyonu ve 15 mekatronik Python testi ile 16 firmware host testi geçti. Fiziksel sistem ve RevF1 ölçülmüş footprint kabulü açıktır. [Kurulum, çalıştırma ve eğitim](docs/learning/milestone-04-navigation.md)

Kaydedilmiş haritayla gerçek Gazebo navigasyonunda **15/15** kontrol geçti. Palet eklenince rota merkezi 0,639 m açıklıkla dolaştı ve hedefe ulaştı. Hareket sırasında iptal sonrası duruş 0,759 s, LiDAR kaybı sonrası duruş 1,076 s sürdü. LiDAR geri döndüğünde görev tamamlandı. Ulaşılamayan raf hedefi `NO_VALID_PATH` ile sonlandı. Görevlerde temas görülmedi, ayrı pozitif kontrolde temaslar kaydedildi. [Navigasyon JSON raporu](docs/learning/results/navigation/navigation.json)
