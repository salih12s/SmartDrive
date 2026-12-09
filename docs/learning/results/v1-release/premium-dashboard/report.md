# SmartDrive V1 Mission Control tasarım ve doğrulama raporu

9 Aralık 2026 · `feature/v1-release` · Başlangıç `0ed54f4`

## Tasarım

Fabrika görünümü ana çalışma alanını kaplar. Sağ inspector, görev kontrollerini, telemetriyi ve diagnostikleri sekmelere ayırır. Alttaki açılır kayıt paneli, kuyruk, geçmiş ve olayları aynı alanda gösterir. Navigasyon daraltılabilir. Masaüstü sabit bir çalışma alanı kullanır, mobilde ekranlar dikey akışa geçer. Grafit ve platin ana renklerdir. Kobalt etkileşimi ve rotayı, amber istasyon türünü ve dikkat gerektiren bağlantı durumunu belirtir.

Foxglove’un konum ve sahne bağlamını birlikte sunma yaklaşımı, Omniverse’ün tesis modeli, MiR’ın merkezi görev yönetimi ve Ignition’ın operatöre yönelik durum göstergeleri tasarım araştırmasında kullanıldı. [Foxglove 3B paneli](https://docs.foxglove.dev/docs/visualization/panels/3d) · [NVIDIA tesis dijital ikizleri](https://www.nvidia.com/en-us/use-cases/industrial-facility-digital-twins/) · [MiR Fleet](https://mobile-industrial-robots.com/products/software/) · [Ignition Platform](https://www.docs.inductiveautomation.com/pdf/81/DOC-81-3-1-platform-gateway-and-projects.pdf)

GLB on beş CAD OBJ parçasını beş PBR malzeme grubunda toplar. Model 241.816 üçgen, indeksli konumlar ve nicemlenmiş normaller içerir. Önden arkaya 652 mm, genişlik 555 mm ve yükseklik 419 mm ölçülmüştür. Robot kökü AMCL poz ve yönüne göre hareket eder. Teker açısı telemetrisi alınmadığından GLB teker açıları statiktir. Marka etiketi ve durum halkası tarayıcıda eklenir. Model hatasında açıkça etiketlenen hafif işaretçi gösterilir.

SDF ve USDA kaynaklarından üretilen iki manifest, statik fabrika yerleşimlerini taşır. Duvarların kamera tarafı görsel kesit olarak alçaltılmıştır. Beton, raflar, paletler, trafik çizgileri ve yaya geçidi tarayıcıda çizilir. Isaac hareketli arabası için canlı poz akışı bulunmadığından gösterilmez. Rotanın noktaları düz parçalarla bağlanır. Görev ayağı değiştiğinde panel, son noktası güncel istasyona 0,25 m içinde olan planı bekler. Telemetri 8.192 noktaya kadar tam planı aktarır. Daha uzun planlarda kısmi bir yol çizmek yerine rota alanı temizlenir.

## Gerçek görüntüler

- [1440×900, canlı Gazebo taşıma görevi](../../../figures/v1-release/premium-dashboard/desktop-1440.png)
- [1920×1080, geçmiş açık](../../../figures/v1-release/premium-dashboard/desktop-1920.png)
- [Mobil, 390 piksel genişlik ve gerçek 2B harita](../../../figures/v1-release/premium-dashboard/mobile.png)
- [RevF1 CAD yakın planı ve telemetri](../../../figures/v1-release/premium-dashboard/robot-closeup.png)
- [Tam ekran fabrika, görev sonrası son bilinen robot pozu](../../../figures/v1-release/premium-dashboard/factory-fullscreen.png)

## Doğrulama

| Kontrol | Sonuç | Gözlem |
|---|---|---|
| Docker API ve web üretim derlemeleri | Geçti | .NET derleme ve yayımlama, TypeScript ve Vite tamamlandı. Vite 3B paket boyutu ve SignalR açıklamaları için uyarı verdi. |
| CAD ve fabrika varlıklarının tekrar üretimi | Geçti | `prepare_dashboard.py --check` iki dosyayı bayt düzeyinde kaynaklarla karşılaştırdı. |
| İlk gerçek Edge taşıma görevi | Tamamlandı | 38,90 s. Görsel inceleme görev başında önceki rotanın kısa süre görünebildiğini ortaya çıkardı. [İlk koşu](browser-initial.json) |
| Ara tekrar | Başarısız | Önceki testten kalan gateway ile ikinci gateway aynı oturumu yeniledi. HTTP 409 ve zaman aşımı kaydedildi. Test görevi iptal edildi. [Ara koşu](browser-conflict.json) |
| Son gerçek Edge ve Gazebo koşusu | **19/19 geçti** | Panelden etkinleştirme, görev oluşturma, pickup ve dropoff, iki operatör onayı ve geçmiş kaydı. 46,54 s duvar süresi. Görülen 126 noktalı Nav2 planı, aktif istasyon ve sahne pozu eşleşti. Örnek anında API ile sahne poz/yön farkı ve rota uç noktası farkı 0. [Son koşu](browser.json) |
| WebGL ve CAD fallback | Geçti | Edge’de WebGL kapatılınca 2B harita açıldı. GLB isteği engellenince sahnede yedek işaretçi ve model hatası etiketi göründü. Bu iki hata senaryosu tarayıcıda kontrollü olarak oluşturuldu. |
| Tam ekran ölçüsü | Geçti | Yeniden boyutlandırma sonrasında 1440×900 pencerede 1438×793 çizim alanı. [Ölçüm](fullscreen.json) |
| Kayıt ve uzun rota | Geçti | PostgreSQL sorgusu `COMPLETED`, tamamlanma zamanı ve boşaltma olayını doğruladı. İstemci kontrolünde 1.200 noktalı sentetik rotanın tamamı korundu, uygunsuz eski plan elendi. [PostgreSQL sonucu](postgres.json) |
| Bağımsız temiz ROS derlemesi | Bloklu | `ros-jazzy-pal-statistics-msgs` yüklü, `ros-jazzy-pal-statistics` hâlâ eksik. Bu turda bağımsız derleme tekrarlanmadı. Gazebo koşusu mevcut overlay ile yürütüldü. [Önceki derleme kaydı](../visual-polish/ros-build-blocked.log) |

Edge WebGL, RTX 5060 Laptop GPU üzerinde ANGLE D3D11 kullandı. Kısa orbit örneği yaklaşık 167 tarayıcı frame callback/s verdi. Bu değer R3F’nin sürekli çizim hızı veya Gazebo FPS’si yerine tarayıcı callback sıklığını ölçer. `nvidia-smi` birer saniye arayla 67 sistem geneli örnek aldı. GPU kullanımı %0–7, toplam VRAM kullanımı 1.226–1.588 MiB, kapasite 8.151 MiB olarak kaydedildi. Ölçüm diğer Windows süreçlerini de içerir. GLB disk boyutu 8.753.780 bayt, yerel Nginx gzip aktarımı 2.305.770 bayttı. Lazy load, instancing ve sahne değiştikçe render kullanılır. Düşük kalite DPR 1 ve gölgesiz çizim kullanır. [Ham GPU örnekleri](gpu-aggregate.csv)

## Yeniden çalıştırma

[Kurulum rehberi](../../../../../mission-control/README.md) ile Docker Compose, ROS 2 Gazebo ve gateway’i başlatın. Boş kuyruklu yerel Gazebo test veritabanı kullanın.

```bash
python3 tools/revf1/prepare_dashboard.py --check
cd mission-control/web
npm ci
node tests/premium_dashboard.mjs
```

Windows Edge ve Node WSL üzerinden kullanılıyorsa son satırda `node.exe` çalıştırılabilir. Test gerçek görev oluşturur ve tamamlanma onaylarını panelden verir.

## Açık konular

Isaac Mission Control kabulü `ABORTED: 105` olarak açık. Isaac uzun görev serisi 10/11, ön destek tekerinin PhysX teması süreksiz ve Gazebo yeniden planlama hatası aralıklı. Isaac stres testi tekrarlanmadı. Fiziksel STM32 ve robot doğrulaması yapılmadı. Firmware CTest 17/17 sonucu önceki Release kaydından korunuyor. [V1 entegrasyon raporu](../report.md)
