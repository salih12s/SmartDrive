# SmartDrive · V8 sonrası proje incelemesi

21 Aralık 2026. İnceleme üç bağımsız çalışma alanına ayrıldı. İlkinde motor denetimi, firmware ve ROS 2 ele alındı. İkincisinde görev yönetimi ve simülatör bağlantıları, üçüncüsünde filo, üretim ve 3D görünüm incelendi. Bulgular aynı çalışma alanında düzeltilip tekrar sınandı.

## Hangi akışlar kontrol edildi?

| Alan | Deneme ve gözlem |
| --- | --- |
| Motor denetimi | CMake Release ve sanitizer derlemelerinde 17 testin tamamı geçti. Yeni ROS 2 komut korumasının testi de geçti. Güncel sürücü sanal seri hat ile 14 kontrolden geçti. |
| ROS 2 Jazzy ve Gazebo | Yeni haritada 4 kontrol ve navigasyonda 15 kontrol geçti. Bunlar arasında engelde rota değiştirme, erişilemeyen hedef, iptal, tarama kesintisi ve toparlanma var. |
| V1 görev yönetimi | Gecikmiş Nav2 kabulü, hatalı telemetri ve yeniden bağlantı için sahte istemci testleri geçti. .NET API derlendi. Bellek içi SQLite testi, 101 bekleyen ve 101 kapatılan iş yanında aktif görevin görünür kaldığını doğruladı. |
| V2 görüntülü taşıma | [Yeni Gazebo RGB-D testinde](vision.json) kaldırma, taşıma, bırakma, geri çekilme ve yerleşim kontrolleri geçti. Yerleştirme hatası 0,253 mm ölçüldü. |
| V3 vardiya | Önceden kaydedilen Isaac Sim çalışmasının 100 işi bağımsız denetleyiciyle tekrar okundu. 3 kesintiden toparlanma ve D istasyonuna dönüş doğrulandı. Bu uzun fizik koşusu yeniden çalıştırılmadı. Yükleme ile teslimat arasındaki iptale ayrı test eklendi. |
| V4 filo | İki politika ve 10 görev kümesinin her bir politika için toplam sonucu 1.200 teslim ve 60 red. Rota maliyetine göre seçimde toplam süre 49.336 simülasyon saniyesi oldu. |
| V5 ikiz | RevF1 modeli, seri emülatör, Gazebo telemetrisi ve kayıt oynatma kontrol edildi. [Yeni Gazebo deneyinde](factory.json) A → B → C teslimatları, geçişte durma, temassız hareket ve D’ye dönüş geçti. Önceki üç robotlu Isaac PhysX deneyi bu incelemede tekrarlanmadı. |
| V6 ve V6.5 | Sekiz saatlik senaryoda 367 ürün sevk edildi. Kalan 3 ürün 124 saniyede sevk edildi. Dört politika tekrar karşılaştırıldı. Birleşik politikada robot enerjisi %2,19 azaldı. |
| V8 | [Vardiya sonucu](shift.json) iki koşuda aynı çıktı. Edge testi sahne üzerinden sipariş, durdurma, arıza, onarım, beş kamera ve mobil görünümü kapsadı. Isaac Sim, [726 kayıtlı konumu](isaac.json) denetledi ve [12 canlı güncellemede](live.json) altı robotu izledi. |

ROS ortamında `python3 -m pytest -q mission-control/tests/test_*.py tests` ile 83 test geçti. ROS gerektirmeyen 59 test bu sayının içinde. Edge üzerinde V4 filo, V5 ikiz, V6 üretim ve V6.5 analiz ekranlarının tarayıcı testleri geçti. Windows üzerinde temiz npm kurulumu, TypeScript ve Vite derlemesi tamamlandı. Vite ana uygulamanın büyük JavaScript paketi hakkında uyarı verdi.

## Düzeltilen sorunlar

- Seri bağlantı iş parçacığı eski hız komutunu süresiz yenileyebiliyordu. Son denetleyici yazımını izleyen 150 ms sınırı ve durdurma isteğine öncelik eklendi. Düşük hızda sabit enkoder için ek denetim [sürücü kılavuzunda](../../milestone-04d-hardware.md) anlatılıyor.
- Nav2 hedefi iptal talebinden sonra kabul edilebiliyordu. Geç kabul edilen hedefe de iptal gidiyor. Bağlantı yeniden kurulmadan önce hedefin sonucu bekleniyor. Geçersiz sayısal telemetri gönderim hatası durdurma isteğini tetikliyor.
- V3 yük aldıktan sonra görev kimliğini erken siliyordu. Kimlik teslimata kadar izleniyor. İptalde simülatör oturumu sonlanıyor. Yeni oturum açılması gerekiyor.
- Eski API yanıtında aktif işler, 100 yeni görevden sonra görünmez hale gelebiliyordu. Sınır artık yalnızca tamamlanmış, iptal edilmiş veya başarısız olmuş görevlerin geçmişinde uygulanıyor.
- V8 otomatik siparişleri birikiyordu. Hat başına beş bitmemiş ürün sınırı eklendi. İstek ve yanıt birlikte işleniyor. Böylece başka bir sekmenin siparişi araya giremiyor.
- Tarayıcı bir adım kaçırdığında önceki konum ile uzak bir konumu birleştirerek gerçekte izlenmeyen bir rota çiziyordu. Kaçırılan adımlarda en son doğrulanmış konuma geçiyor. Duraklatılmış stok değişimleri de görüntüye yansıyor.

## Kapsam

V7 ve PLC entegrasyonu kapsam dışı. Testler simülasyon, yazılım emülasyonu ve yerel veritabanlarıyla yapıldı. PostgreSQL ve SignalR ile tam canlı V1 görev zinciri bu turda yeniden çalıştırılmadı. Isaac Sim canlı veri bağlantısı penceresiz koşuda sınandı. Masaüstü penceresindeki kullanıcı etkileşimleri elle denenmedi. Önceki fiziksel doğrulama eksikleri ve Isaac Sim ön destek tekerleğinin kesintili temas bulgusu açık kalıyor.
