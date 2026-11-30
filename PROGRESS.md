# SmartDrive — İlerleme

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

Başlangıç `a61fba6549d837e57fe0cbe8da9a9ab9a50f013b`. ROS 2/Gazebo paketleri ve C11 motor çekirdeği başlangıç sürümüyle birebir aynı. Yeni firmware iki motorun bağımsız durumlarını bir robot seviyesi çıkış kilidiyle birleştiriyor. ST tabloları TIM1/TIM3 encoder, TIM16/TIM17 PWM, TIM14 kontrol kesmesi ve USART2 için çakışmasız pinleri gösteriyor. [Pin tablosu ve eğitim](docs/learning/milestone-02c-stm32.md)

### Çalıştırılan kontroller

| Kontrol | Sonuç |
| --- | --- |
| PC GCC ve CTest | GCC 13.3.0 ile `-Werror` derlemesi ve **11/11 CTest** geçti. Milestone 2B'nin 10 testi ve yeni `robot_safety` testi çalıştı. |
| Ortak hata yönetimi | Sol ve sağ encoder arızaları ayrı ayrı enjekte edildi. Her durumda iki PWM kapandı. Timeout, timing fault ve geçersiz hedef de ortak kilidi tetikledi. Reset ve enable, eski hedefi geri yüklemedi. |
| UART ve zaman hesabı host testi | Geçersiz karakterler, taşan satırlar, ±80 sınırı ve satırın yeniden eşitlenmesi sınandı. 24 bit sayaç sarması ve 20 ms aralığın reddi doğrulandı. Bunlar host kodu testleridir. |
| Sentetik encoder host testi | İki kanal +25/−25 RPM hedefleriyle birim hız çözünürlüğü içinde yakınsadı. Komutlar kesilince iki PWM de sıfırlandı. |
| ARM GCC | Kurulu Windows CubeIDE ARM GCC **14.3.1** ve STM32CubeC0 **1.4.1** ile iki ELF derlendi. GCC mevcut `pid.c` içindeki enum alt sınırı için bir `-Wtype-limits` uyarısı verdi. Derleme yalnızca bu uyarı sınıfını `-Werror` dışında tutar. |
| ELF incelemesi | İki ELF de ARM EABI5, ARMv6S-M ve Thumb-1. Reset, HardFault, TIM14 ve USART2 vektörleri ilgili adresleri gösterdi. İlk stack adresi `0x20003000`. Heap ayırma sembolleri yok. |
| Wokwi devre kontrolü | Wokwi CLI 0.29.1 ile `lint` geçti. Simülasyon çağrısı `WOKWI_CLI_TOKEN` bulunmadığından başlamadı. UART, gerçek kesme süresi ve PWM dalga şekli ölçülemedi. |
| Kart ve watchdog | Fiziksel kart yüklemesi, encoder ve sürücü testi yapılmadı. Wokwi IWDG desteklemediği için watchdog reset testi yapılmadı. |

### Bellek ölçümü

ARM linker bölge raporu ve `size` ile ölçüldü. Flash programı ve RAM'e kopyalanacak 4 bayt başlangıç verisini içerir.

| Profil | Flash / 32 KiB | Statik RAM / 12 KiB | Statik RAM ve stack rezervi |
| --- | ---: | ---: | ---: |
| `board` · timer encoder + IWDG | 11.684 B (%35,66) | 700 B (%5,70) | 2.748 B |
| `wokwi` · sentetik encoder | 11.568 B (%35,30) | 716 B (%5,83) | 2.764 B |

Linker en az 2.048 B stack alanı bırakır. Bu değer ölçülmüş çalışma zamanı stack tepesi değildir. ELF, BIN, MAP ve ham derleme çıktıları `build/stm32` altında yerel olarak oluşur.

### Teknik sınırlar

- TIM14 ve PWM hedefleri nominal 100 Hz ve 20 kHz. SysTick kesme aralığını ölçen kod ve PA5 analizör çıkışı hazır. Hedef üzerinde ölçüm, VCD kaydı ve IWDG davranış testi açık.
- 2048 sayım/tur ve 10 ms pencerede encoder çözünürlüğü yaklaşık 2,93 RPM. Sabit sayım kendi başına encoder donmasını tanılamaz.
- Firmware kanal başına ±80 RPM kabul eder. Gazebo'da doğrusal ve açısal limitler aynı anda istendiğinde hızlı tekerleğin ideal hızı yaklaşık 84,75 RPM olabilir. ROS kontrolcü davranışı değiştirilmedi.
