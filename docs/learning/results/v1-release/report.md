# SmartDrive V1 release adayı — son entegrasyon raporu

Tarih: 9 Aralık 2026. Dal: `feature/v1-release`; taban commit: `cdb9df3`. Bu çalışma bir **release adayıdır**; `main` merge'i veya resmi GitHub sürüm etiketi yapılmadı. Son commit numarası teslim mesajında verilir. Gazebo/Isaac simülasyonu ile fiziksel donanım kanıtı ayrıdır.

## Gerçek sonuçlar

| Kontrol | Sonuç | Kanıt ve sınır |
|---|---|---|
| RevF1 STEP bütünlüğü | PASS | Depodaki STEP SHA-256 `4ffed230eebfb3f720618d61d762b8985522a39a27c20800bf4341c90ccd83f7`, [CAD dokümanıyla](../../milestone-04c-revf1.md) eşleşti. CAD ölçüleri 652 × 555 × 419 mm; kütle/atalet varsayımdır. |
| Firmware temiz `Release` CMake + CTest | **17/17 PASS** | Düzeltme sonrası sıfırdan `build/v1-release/firmware-final-clean` oluşturuldu. [CTest çıktısı](firmware-ctest-release.log). `protocol` testinin `assert` kontrolleri Release'de etkin kaldı (`-DNDEBUG ... -UNDEBUG`). Fiziksel STM32 testi değildir. |
| Mission Control API derlemesi | PASS | `dotnet.exe build ... --no-restore -v:q`: 0 hata, 0 uyarı. |
| React/TypeScript üretim derlemesi | PASS | `npm run build`: TypeScript ve Vite tamamlandı, 57 modül. SignalR paketindeki iki Rollup açıklama uyarısı derlemeyi etkilemedi. |
| Temiz ROS 2 colcon paketi derlemesi | **BLOKE** | `smartdrive_description` tamamlandı; `smartdrive_control` CMake üretiminde `/opt/ros/jazzy/include/pal_statistics_msgs` eksik. `ros-jazzy-pal-statistics-msgs` bu yerel WSL kurulumunda yüklü değil. `sudo` parola gerektirdiğinden sistem paketi kurulmadı. [Başarısız derleme kaydı](ros-build-failed.log). Daha önceki Gazebo çalışma paketi yerel overlay'de mevcut; bu sonuç temiz derleme PASS değildir. |
| Gerçek Gazebo + RevF1 + Mission Control, final görev 1 | **PASS 1/1** | [Ham görev](gazebo-demo-1/summary.json), 39,41 s duvar süresi, pickup hata 0,182 m, dropoff hata 0,195 m; yükleme/boşaltma API onayları ve ROS harita/telemetri kontrolleri geçti. |
| Gerçek Gazebo + RevF1 + Mission Control, final görev 2 | **PASS 1/1** | [Ham görev](gazebo-demo-2/summary.json), 58,54 s duvar süresi, pickup hata 0,194 m, dropoff hata 0,190 m. İkinci koşu canlı panel görüntüsünü yakalamak için çalıştırıldı; uzun stres serisi değildir. |
| Edge panel canlı görev ekranı | **PASS 3/3** | [Tarayıcı kontrolü](browser-capture.json), [ekran görüntüsü](../../figures/v1-release/mission-active.png). Gerçek Gazebo API'sinde aktif görev, harita, poz ve `routeJson` verisi vardı. Görüntü görev başında alındığından rota çizgisinin tamamı görünmeyebilir. |
| Final görevin PostgreSQL kalıcılığı | **PASS 5/5** | API yeniden başlatıldı, [görev/olay kaydı ve devre dışı durum](gazebo-persistence.json) doğrulandı. Restart sonrası ilk erken istek bağlantı sıfırlama hatası verdi; health 200 döndükten sonraki kontrol başarılıdır. |
| **Tek kontrollü Isaac Sim + Mission Control taşıma görevi** | **FAIL 0/1** | Backend, `/clock`, `/scan`, odometri, harita, AMCL/Nav2 ve gateway kaydı sağlandı; [görev](isaac-attempt/summary.json) ilk pickup yolunda Nav2 `ABORTED: 105` / `Failed to make progress` ile `FAILED` oldu. Operatör load/unload adımlarına ulaşılmadı. Tekrarlanmadı; Isaac Mission Control kabulü açık. |
| Fiziksel kart ve robot | **YAPILMADI** | STM32, enkoder, motor, akım, batarya, LiDAR/IMU kalibrasyonu ve gerçek duruş mesafesi doğrulanmadı. |

Final Gazebo görevi akışı: gateway `/smartdrive/backend=gazebo` ile kaydoldu; operatör etkinleştirmesi ardından görev oluşturuldu; robot Nav2 ile pickup'a gitti; yükleme onayı alındı; dropoff'a gitti; boşaltma onayı sonrası `COMPLETED` ve UTC zamanları PostgreSQL'e yazıldı. Panelin görevi, gerçek AMCL pozunu, rota topic'inden gelen yolu, EKF hızını ve diagnostikleri gösterdiği tarayıcıyla kontrol edildi. Görev süresi duvar saatidir; bu final testte simülasyon süresi ayrıca ölçülmedi. Yeni görüntü final canlı panelinden alındı; README'deki Gazebo ve Isaac görselleri önceki gerçek simülasyon koşularından korunmuştur. Önceki [Milestone 6 raporu](../mission-control/report.md) üç gerçek Gazebo görevini ve iptal, ulaşılamayan hedef, bağlantı kaybı senaryolarını ayrıca içerir.

## 16/16 ile 17/17 farkı

Milestone 6'nın [16/16 çıktısında](../mission-control/report.md) test listesinde `protocol` yoktur; daha önceki [17/17 kaydında](../isaac/5b/firmware-ctest.log) vardır. Aynı kaynak ağacında önceden yapılandırılmış CMake build dizini yeniden yapılandırılmadığı için bir test eksik sayılmıştır. Temiz `cmake -S firmware -B build/v1-release/firmware-final-clean -DCMAKE_BUILD_TYPE=Release`, `cmake --build ...` ve `ctest --test-dir ...` gerçek güncel sayıyı **17** olarak doğruladı. İlk Release derlemesinde `protocol_tests` içindeki `assert` ifadeleri `NDEBUG` yüzünden derlenmemişti; CMake hedefi için `-UNDEBUG` eklendi ve sonraki temiz 17/17 koşusunda test vektörleri gerçekten çalıştı. Eski 16/16 raporu tarihsel kayıt olarak korunur, güncel toplam olarak kullanılmaz.

## Kaynak, bağımlılık ve güvenlik denetimi

- CAD STEP hash'i ve RevF1 80 mm yarıçap/520 mm iz ayarları kaynaklarda eşleşiyor. Gazebo ve Isaac backend'leri ayrı; Mission Control yalnız `gazebo`/`isaac` kimliği ve ayrı ROS domain'i ile görev dağıtır. STM32 için görev dispatch kapalıdır.
- Git geçmişi `cdb9df3` üzerinden yeni feature dalına ayrıldı. Geçici `build/`, `.env`, `node_modules`, `dist` ve yerel Docker sırları commit kapsamına alınmadı. İzlenen metinlerde özel anahtar bloğu veya gerçek API anahtarı saptanmadı. CAD araçlarındaki kişiye özel Windows STEP varsayılan yolu depo içi STEP'e çevrildi; tarihsel CTest kaydındaki kullanıcı yolu redakte edildi.
- React için `package-lock.json`, API için sabit `Npgsql.EntityFrameworkCore.PostgreSQL` 10.0.0 vardır. Docker/ROS imaj ve apt paketleri yama sürümünde tam sabitlenmediği için temiz ortamda bağımlılık çözümlemesi tekrar gerekir. Eksik `ros-jazzy-pal-statistics-msgs` paketi bunun somut örneğidir.
- API anahtarları yerel `.env` içinde rastgele oluşturulur; operatör/gateway anahtarları ayrıdır. Portlar localhost'a bağlanır. Bu yerel V1 güvenlik sınırı internete açık, çok kullanıcılı üretim dağıtımı için TLS ve kurumsal kimlik yerine geçmez. Simülasyon yazılımı sertifikalı acil durdurma değildir.
- İlk Isaac denemesi öncesi yanlış/eksik ROS overlay ve API port çakışması düzeltildi; nihai tek görev denemesinin başarısız Nav2 sonucu gizlenmedi. GPU/VRAM/FPS raporu backend elle sonlandırıldığı için üretilmedi; önceki [5B performans ölçümleri](../isaac/5b/report.md) geçerlidir. Bu çalışmada yeni Isaac performans iddiası yoktur.

## Açık mühendislik konuları ve teslim sınırı

Isaac PhysX ön destek tekeri temas sürekliliği başarısızdır. Isaac uzun görev serisi **10 başarı / 11 deneme**, dolayısıyla seri `passed=false`; Motion BVH hareketli engel fonksiyonel testi **5/5** başarılıdır. Gazebo'daki aralıklı yeniden planlama hatası kesin çözülmedi. Tek Isaac Mission Control görevi bu çalışmada başarısız olduğundan entegrasyon kabulü açık kalır. Fiziksel donanım ve sertifikalı güvenlik doğrulaması yapılmadı. Kısa demo videosu üretilmedi; gerçek çalışma ekran görüntüsü sağlandı. Bu aday fiziksel üretime veya sahaya hazır ürün olarak sunulmaz.

## 9 Aralık 2026 görsel son düzenleme eki

Bu raporun yukarıdaki sonuçları tarihsel V1 release adayı kanıtı olarak korunur. Sonraki [3B Mission Control raporunda](visual-polish/report.md) yeni koyu panel, 2B/3B geçişi, üç ek gerçek Gazebo taşıma görevi (**3/3 PASS**), canlı Edge sahne/API kontrolü (**10/10 PASS**), ekran görüntüleri ve PostgreSQL doğrudan kayıt sorgusu bulunur. Temiz ROS derlemesi yeniden denendi: `pal_statistics_msgs` kurulduktan sonra `pal_statistics` paketi eksik olduğu için **yine BLOKE**. Yeni çalışma Isaac veya fiziksel donanım kabulünü değiştirmedi.

## Mission Control yeniden tasarımı

[Son tasarım doğrulaması](premium-dashboard/report.md), CAD kaynaklı RevF1 GLB’yi, backend’e göre fabrika manifestlerini ve yeni operatör iş alanını kapsar. Son gerçek Gazebo ve Edge koşusu **19/19** geçti. Önceki mühendislik kayıtları ve temiz ROS derlemesinin eksik bağımlılık durumu korunur.

## Son mühendislik doğrulaması

[Son rapor](closure/report.md) ayrı alçak engel haritasıyla başarılı tek Isaac taşımasını, 105’in tekrarlandığı eski harita denemesini, yeni Motion BVH 5/5 koşusunu, Gazebo demo kaydını ve temiz konteyner derlemesini içerir. Temas ve tekrar güvenilirliği konuları açıktır.
