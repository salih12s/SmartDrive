# SmartDrive V1 yayın adayı · Son doğrulama

9 Aralık 2026. Çalışma `feature/v1-release` dalındaki `66dde0499c996260669ac3aa23a456bc38f7f0ba` revizyonuna dayanıyor. Temiz firmware ve ROS derlemeleri bu izlenen kaynakla yapıldı. Yerel `firmware/stm32/command_uart.c` eğitim düzenlemesi bu derlemelere ve yayın adayına alınmadı.

## Bu çalışmada koşulan doğrulamalar

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| Temiz firmware Release CMake ve CTest | **17/17 geçti**. Önceki 16/16 raporu `protocol` testi eklenmeden yapılandırılmış eski derleme ağacına aitti. | [CTest](firmware-ctest.log), [karşılaştırma](../report.md) |
| Eski overlay olmadan ROS 2 Jazzy konteyner derlemesi | **5/5 proje derlendi**. `smartdrive_description`, `smartdrive_control`, `smartdrive_simulation`, `smartdrive_navigation` kuruldu ve `ros2 pkg prefix` ile bulundu. Beşinci proje `smartdrive_embedded_lab` CMake lab yürütülebilirini derledi ve colcon ortam dosyalarını yazdı. Proje bir ROS paket kaydı veya lab ikilisi kurulum kuralı içermiyor. | [colcon ve kurulum kontrolü](ros-build.log) |
| Mission Control Docker üretim derlemesi | **Geçti**. Önbelleksiz .NET 10 restore/publish, `npm ci`, TypeScript ve Vite derlendi. Kuyruk kontrolü eklendikten sonra API yeniden derlendi. Vite, mevcut yaklaşık 1,01 MB 3B paket için boyut uyarısı verdi. | [Üretim derlemesi](production-build.log) |
| Gerçek Gazebo RevF1, Nav2, Edge ve Mission Control | **1 tamamlanan taşıma, 19/19 tarayıcı kontrolü**. Başsız Gazebo yerel çalışan overlay ile ayrı kabul domain'inde çalıştı. Görev duvar süresi 39,133 sn. Gerçek CAD, canlı poz/yön/rota, yükleme ve boşaltma onayları, kamera, 2B/3B, tam ekran, mobil ve hata geri dönüşleri görüldü. | [Tarayıcı JSON](gazebo-browser.json) |
| Gazebo API ve PostgreSQL yeniden başlatma | **5/5 geçti**. Tamamlanan görev ile olay geçmişi kaldı. Robot çevrimdışı ve devre dışı açıldı. Son API değişikliğiyle de kontrol geçti. | [Kalıcılık JSON](postgres.json) |
| Görev ve süreç korumaları | İkinci gateway ve gateway bağlıyken Compose yeniden başlatma reddedildi. API başlarken hazır olma denetlendi. Eski bekleyen görev gateway başlatmasını engelledi, iptal geçmişte kaldı ve robot etkinleşmedi. Kuyruk kontrolü, panelin son 100 görev sınırından bağımsız olarak tüm veritabanına bakıyor. | [Kuyruk JSON](queue-guard.json), [Başlatıcı log özeti](launcher.log) |
| Isaac kabul profili | **Servis kontrolü geçti**. Bağımsız 8085 API ve 3005 panel, boş kuyruk, ayrı PostgreSQL ve DDS profil dosyası doğrulandı. Windows PowerShell başlatıcısı sözdizimi kontrolünden geçti. | [Başlatıcı log özeti](launcher.log) |
| STM32 emülatörü başlatma ve kapatma | **Kısa yerel kontrol geçti**. PTY ve kontrol soketi açıldı, ikinci oturum reddedildi, Ctrl+C ikisini temizledi. | [Başlatıcı log özeti](launcher.log) |
| Medya ve statik kontroller | İki MP4 baştan sona çözüldü. Bash, Python, Node ve CAD türevi GLB/harita kontrolü geçti. README ve bu adayın belgelerindeki depo içi dosya bağlantıları denetlendi. | [Çözümleme ve SHA-256](video-check.json) |

## Başarısız veya bloklu kontroller

- İlk Windows Docker denemesinde WSL ortam değişkenleri taşınmadı ve Compose eski profilin 8080 portuna yöneldi. İzole port değişkenleri WSLENV ile geçirildi. Gazebo 8084/3004 ve Isaac 8085/3005 üzerinde yeniden doğrulandı. İlk kuyruk kontrolünün API açılışında gördüğü bağlantı sıfırlaması, sağlık endpoint'ini bekleyen başlatıcıyla tekrar sınandı.
- Bu Windows/WSL ortamında `ros-jazzy-pal-statistics` ve `ros-jazzy-pal-statistics-msgs` kurulu. `ros-jazzy-hardware-interface` ve `ros-jazzy-nav2-smac-planner` eksik. Temiz ROS çalışma zamanı yerelde doğrulanamadı. Paket kurma ve bağımlılık çözme komutları temiz kurulum rehberinde. [Temiz kurulum](../../../v1-clean-install.md) · [Önceki yerel temiz derleme hatası](../closure/ros-native-blocked.log)
- GitHub Actions hesap faturalandırma engeli açık. Bu çalışma Actions'ı çalıştırmadı ve hesap ayarlarını değiştirmedi. [Önceki CI kaydı](../closure/report.md)

## Bu çalışmada tekrar edilmeyenler

Manuel kabulün 14 adımı kullanıcı tarafından henüz gerçekleştirilmedi. Başsız uçtan uca Gazebo görevi, klavye, RViz, SLAM, aktif görev iptali veya engelli rota adımlarının kullanıcı kabulü yerine geçmez. Yeni fiziksel test, ARM/Wokwi serisi ve Isaac 6.2 fizik/navigasyon koşusu yapılmadı. Isaac başlangıç profili ve servis kontrolü, DDS üzerinden canlı navigasyon kanıtı değildir. Daha önceki gerçek Isaac Mission Control taşımacılığı, iki başarısız deneme ardından işaretlenmiş sabit engelin olduğu haritada bir kez başarıyla tamamlandı. Önceki Gazebo aktif iptal, ulaşılamayan hedef ve bağlantı kaybı sonuçları ayrı duruyor. [Manuel kabul](../../../v1-manual-acceptance.md) · [Isaac ve Gazebo kapanış raporu](../closure/report.md) · [Görev güvenlik sonuçları](../../mission-control/report.md)

## Açık mühendislik ve yayın kararları

- Ön destek tekeri süreksiz temas ediyor. Gazebo yeniden planlama hatası aralıklı olarak açık.
- Önceki Isaac hareketli engel işlevsel testi 5/5. Uzun seri 10/11, seri sonucu başarısız. Bilinmeyen alçak engeller için algılama ve koruyucu duruş doğrulaması açık. [Isaac tekrarlı koşular ve engel bulguları](../../isaac/5b/report.md)
- Fiziksel STM32, batarya, motor, yük taşıma, robot sürüşü ve güvenlik devresi testleri bekliyor. V1, bir simülasyon ve dijital ikiz prototipi.
- Teslimata eklenen dosyalar ve üretim yollarında gizli anahtar biçimleri, yerel mutlak kullanıcı yolları ve aynı adları taşıyan izlenen medya/ortam dosyaları tarandı. Adaya kişisel kimlik, yerel anahtar veya demo videosu eklenmedi. Yerel iki MP4'ün konumu ve sağlama toplamı video kaydında.
- Proje sahibi manuel kabulü tamamlamalı, ürün ve paket sürüm kapsamını ve lisans/dağıtım haklarını belirlemeli. Paket metadata'sı `0.1.0`, UART protokol sözleşmesi mevcut sürümünde. Resmi etiket, Release ve main birleştirmesi ayrı karar. [Yayın notu taslağı](../../../v1-release-notes-draft.md)
