# SmartDrive V1 mühendislik kapanışı ve Isaac RTX sunumu

9 Aralık 2026 · `feature/v1-release` · Taban `6336abc`

## Son doğrulama

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| Isaac RTX sunumu | **5/5, 1920×1080** | Gerçek 6.2 viewport çekimleri. RevF1 USD, gövde, tahrik tekerleri, kaporta ve LiDAR geometrisi. [Render kaydı](showcase.json) |
| Isaac + Mission Control başlangıç | **FAIL** | Action, Nav2 lifecycle henüz inactive iken keşfedildi. Görev reddedildi. Gateway artık ACTIVE durumunu bekliyor. [Koşu](isaac-startup-rejected.json) |
| Isaac + Mission Control eski harita | **FAIL, 105** | Lifecycle düzeltmesinden sonra plan ve komut üretildi. Gövde sabit alçak engelin sınırında kaldı. [Görev](isaac-lidar-map-failed.json) · [Telemetri](isaac-trace-summary.json) |
| Isaac + Mission Control alçak engel haritası | **1/1, 5/5** | Batı pickup, doğu dropoff ve iki onay. 88,78 s duvar. AMCL hedef hatası 0,183 m / 0,210 m. İlk yaklaşım bir progress hatasından sonra BT ile toparlandı. [Görev](isaac-transport.json) · [PostgreSQL sorgusu](postgres.json) |
| Isaac Motion BVH hareketli engel | **5/5** | Cart 2,80 m hareket etti. LiDAR ve costmap algısı, yeni plan ve hedef tamamlandı. 28,47 s simülasyon / 65,32 s duvar. PhysX hedef hatası 0,156 m. [Ham rapor](isaac-moving.json) · [1280×720 viewport](../../../figures/v1-release/closure/moving-obstacle-viewport.png) |
| Gazebo RevF1 + Mission Control | **19/19** | Panelden oluşturma, yükleme ve boşaltma onaylarıyla gerçek taşıma. 52,13 s duvar, 126 rota noktası. Örnek anda sahne ile API poz/yön farkı 0. [Ham rapor](gazebo-browser.json) |
| Bağımsız ROS 2 Jazzy derlemesi | **5 paket geçti** | Resmi `ros:jazzy-ros-base` imajında, eski overlay’ler olmadan. Bu sonuç Nav2/Gazebo çalışma zamanı kurulumunu kapsamaz. [Çıktı](ros-container.log) |
| WSL sistem derlemesi | **BLOKE** | İki PAL paketi kurulu. Sistem önekinde `hardware_interface` ve `nav2_smac_planner` eksik. [Derleme hatası](ros-native-blocked.log) · [Kurulum](../../../v1-clean-install.md) |
| Temiz firmware Release CTest | **17/17** | Temel commit’in kaynakları ile temiz koşu. Yerel `command_uart.c` düzenlemesi test ve commit dışında. [CTest](firmware-ctest.log) |
| Python, .NET ve web | **Geçti** | Python compileall, CAD/manifest tutarlılığı, Docker .NET ve TypeScript/Vite derlemeleri. Actions dört CPU tabanlı işi tanımlar. |
| GitHub Actions | **BLOKE** | İlk push’ta dört iş de GitHub hesap faturalandırma kilidi nedeniyle başlamadı. GitHub iş adımı veya derleme logu oluşturmadı. Yerel ve konteyner sonuçları yukarıda yer alır. [Actions koşusu](https://github.com/salih12s/SmartDrive/actions/runs/48333383683) |

## Isaac 105 hatası

Eski koşu logunda Smac Planner2D planları RPP’ye yaklaşık saniyede bir ulaştı. Nav2 aynı pickup için üç kez progress hatası verdi. Yeni orijinal harita koşusunda map, odom ve base_link TF zinciri, EKF, IMU, LiDAR ve costmap akışları vardı. Collision monitor sonrasında ileri komut **0,40 m/s** iken PhysX hızı yaklaşık **0,00007 m/s** ve gerçek poz `(-1,067, -0,397, -2,555 rad)` seviyesinde kaldı. EKF çıkışı küçük değişimler göstermeyi sürdürdü.

Alt şasi tabanı nominal 67,5 mm, sabit blok 90 mm ve LiDAR düzlemi yaklaşık 385 mm yüksekte. Gerçek durma pozunda USD alt şasi ve blok ayak izleri arasındaki hesaplanan yatay açıklık yaklaşık sıfır. Bu geometri, komuta rağmen gövdenin durması ve değiştirilmiş harita sonucu birlikte alçak blok temasını güçlü biçimde destekliyor. Gövde temas sensörü bu taşıma koşusuna eklenmedi.

İki istasyon x=±1,5 m, y=−2,2 m konumunda boş hücreye düşüyor. 0,05 m çözünürlükte en yakın serbest olmayan hücre merkezlerine uzaklık 0,626 ve 0,639 m. Padded RevF1 footprint kenarından açıklık yaklaşık 0,282 m. USD bloğunun ayak izi ayrı haritada 90 hücreye işlendi. Smac, RPP, progress ve collision monitor eşikleri aynı kaldı. Harita sabit ve yeri bilinen bloğu kapsar. Bilinmeyen alçak engel algısı ve tekrar güvenilirliği açık.

Progress checker 0,12 m / 10 s simülasyon eşiğini, backend 0,30 s duvar saati watchdog’unu kullanır. Yeni harita oturumu 33,66 FPS, 0,561 gerçek zaman oranı ve 2.831 MiB tepe VRAM ölçtü. İzlenen hareket komutlarının simülasyon aralığı yaklaşık 49,33 s. NVIDIA, Isaac 6.2 için 16 GB VRAM sınıfı belirtir. 8.151 MiB RTX 5060 üzerinde saha koşusu ve RTX sunum çekimi ayrı oturumlardadır. [Ham özet](isaac-trace-summary.json) · [NVIDIA gereksinimleri](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html)

## Açık mekanik ve Gazebo konuları

- **Ön destek teması.** Ön pivot +245 mm, ön yuvarlanma merkezi +233 mm, arka merkez −257 mm. İki destek nominal olarak tahrik tabanıyla hizalı. Ön destek ile aks arası 223 mm olduğundan 0,25° pitch yaklaşık 1 mm açıklık farkı üretir. USD ve URDF’ye göre gövde kütle merkezi x=−29 mm ve pitch ataleti 0,812 kg·m². Yaklaşık CAD toplam kütlesi 28,92 kg, birleşik x=−25,1 mm ve pitch asal atalet 0,881 kg·m². Yalnız aks ve arka desteğin yüklü olduğu statik varsayım arka desteğe yaklaşık 37 N yük verir. Mevcut swivel ve teker eklemlerinde düşey yay, amortisör veya ön yük yok. PhysX caster sürtünmesi 0,01 dinamik ve 0,02 statik, Gazebo caster mu1/mu2 0,8. Gerideki yük dağılımı, montaj toleransı ve rijit temas olası etkenler. Tek kök neden ayrıştırılmadı. Önceki %50 durağan ve %39,6 hareketli ön temas bulguları açık. [Temas örnekleri](../../isaac/5b/contact.json)
- **Gazebo yeniden planlama.** Palet algılanıp 1,0735 m açıklıklı alternatif yol bulunmasına rağmen sonraki Navfn isteği 208 ile sonuçlanmıştı. Başka kayıtta RPP çarpışma öngörüsü ilerlemeyi durdurdu. GUI ve açık kalmış süreçlerin yükü bir koşuda eşzamanlıydı. Yeni başarılı taşıma, aralıklı engel ve yeniden planlama kabulünü kapatmaz. [Başarısız RevF1 koşusu](../../revf1/stress-observation.json) · [5B karşılaştırması](../../isaac/5b/report.md)
- **Fiziksel ve uzun seri kapsamı.** Isaac 10/11 uzun seri başarısız seri olarak korunur. Uzun stres, fiziksel STM32, batarya, gerçek robot ve sertifikalı durdurma doğrulaması bu turda yapılmadı.

## Görseller ve video

[Fabrika](../../../figures/v1-release/closure/factory.png) · [Ön](../../../figures/v1-release/closure/front.png) · [Yan](../../../figures/v1-release/closure/side.png) · [İzometrik](../../../figures/v1-release/closure/isometric.png) · [Yakın plan](../../../figures/v1-release/closure/detail.png)

[Gerçek LiDAR taraması](../../../figures/v1-release/closure/lidar.png) · [Nav2 planı ve PhysX ölçümleri](../../../figures/v1-release/closure/navigation.png) · [Hareketli engel ölçümleri](../../../figures/v1-release/closure/moving-obstacle.png) · [Isaac paneli](../../../figures/v1-release/closure/isaac-mission.png) · [Gazebo paneli](../../../figures/v1-release/closure/gazebo-mission.png)

MP4 dosyaları yerel `build/closure` dizinindedir. Birleşik `smartdrive-v1-demo.mp4` 74,33 s. Gazebo bölümü gerçek taşımanın 1,25× panel kaydıdır. Isaac bölümü etiketli bir RTX sunum karesi ve 23,38 s canlı Isaac Mission Control kaydıdır. Isaac masaüstü uygulamasından gerçek viewport ekran görüntüleri alındı. Ayrı klipler `gazebo-mission-control.mp4` ve `isaac-mission-control.mp4` olarak saklandı. [Video ölçümleri](demo-video.json)

[Kurulum, komutlar, sürüm ve lisans incelemesi](../../../v1-clean-install.md)
