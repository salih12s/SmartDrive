# SmartDrive V1 görsel son düzenleme ve 3B Mission Control doğrulaması

**Tarih:** 9 Aralık 2026. **Dal:** `feature/v1-release`. **Başlangıç:** `ef0125c`. Bu kayıt Gazebo simülasyonu ve gerçek Edge tarayıcı testidir; fiziksel robot kanıtı değildir. `main` birleştirilmedi, resmi sürüm yayımlanmadı.

## Teslim edilen görünüm

Mission Control koyu temalı, solda navigasyon, ortada fabrika, sağda görev/telemetri/diagnostik ve altta kuyruk/geçmiş olacak biçimde düzenlendi. Masaüstü 3B, mobil 2B başlar. 3B sahne mevcut Gazebo SDF sınırları, rafları ve paletlerini görsel referans alır; raf metal detayları, endüstriyel zemin çizgileri ve RevF1 gövde/teker/LED görünümü UI katmanındadır. ROS `/map`, Gazebo collision, Nav2 costmap, URDF/CAD ve sensör yerleşimleri değiştirilmedi.

3B sahneye robot pozu/yönü, Nav2 rota noktaları, API istasyon koordinatları ve aktif hedef girer. Orbit, izometrik, üstten, robot takip, yakınlaştırma, sıfırlama ve istasyon odağı çalışır. `frameloop="demand"`, lazy load ve düşük kalite modunda DPR 1/gölgesiz çizim kullanılır. WebGL2 yoksa 2B haritaya geçilir. **FPS, GPU/VRAM ve gerçek zaman oranı bu UI çalışmasında ölçülmedi; performans artışı ölçülmüş sonuç olarak sunulmaz.** Son 3B Vite parçası yaklaşık 961 KB, gzip 257 KB; bu yük ilk 3B açılışında indirilir.

| Gerçek çalışma ekranı | Dosya |
|---|---|
| Canlı Gazebo görevi, 3B rota ve hedef | [Masaüstü 3B](../../../figures/v1-release/mission-3d-desktop.png) |
| Aynı görevde ROS `/map` ve rota | [Masaüstü 2B](../../../figures/v1-release/mission-2d-desktop.png) |
| Dar ekran, varsayılan 2B görünüm | [Mobil](../../../figures/v1-release/mission-mobile.png) |

## Gerçek test sonuçları

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| Docker web üretim derlemesi | **PASS** | `npm ci`, `tsc -b`, Vite; 79 modül. SignalR açıklama ve büyük 3B parça uyarıları derlemeyi durdurmadı. |
| Edge masaüstü/mobil/2B-3B/düşük kalite/WebGL fallback | **10/10 PASS** | [Tarayıcı raporu](ui-browser.json); gerçek Edge ile localhost API/web, robot görev dışındayken UI kontrolleri. |
| Gazebo RevF1 + Nav2 + gateway + Mission Control görev 1 | **PASS 5/5** | [Ham JSON](gazebo-task-1.json): 47,55 s duvar süresi; pickup AMCL hata 0,191 m, dropoff 0,188 m. |
| Aynı uçtan uca görev 2 | **PASS 5/5** | [Ham JSON](gazebo-task-2.json): 54,54 s; pickup 0,196 m, dropoff 0,171 m. |
| Son görünümle görev 3 | **PASS 5/5** | [Ham JSON](gazebo-task-3.json): 48,38 s; pickup 0,191 m, dropoff 0,183 m. Yükleme/boşaltma API onaylarıyla tamamlandı. |
| Gerçek görevde 3B sahne/API eşleşmesi | **10/10 PASS** | [Canlı tarayıcı raporu](live-browser.json): AMCL/sahne poz ve yön farkı örnek anında sıfır; 226 Nav2 rota noktası, 4 istasyon, doğru aktif hedef, harita ve Gazebo kimliği. Bu bir anlık örneklemdir; sürekli hata üst sınırı değildir. |
| Son görevin PostgreSQL kaydı | **PASS** | [Doğrudan `psql` sonucu](postgres-persistence.json): `COMPLETED`, `CompletedAt` dolu, bir `unload_confirmed` olayı. API restart tekrar testi bu çalışmada yapılmadı; önceki V1 restart kanıtı [ana raporda](../report.md) korunur. |
| Firmware CTest tekrar koşusu | **17/17 PASS** | [CTest çıktısı](firmware-ctest.log): önceden temiz Release yapılandırılmış ağaçta testler yeniden çalıştırıldı. Bu turda sıfırdan firmware derlemesi yapılmadı. 16/16–17/17 farkının açıklaması [ana rapordadır](../report.md). |
| Temiz ROS `colcon` tekrar denemesi | **BLOKE** | [Redakte derleme kaydı](ros-build-blocked.log): `ros-jazzy-pal-statistics-msgs` artık kurulu; `ros-jazzy-pal-statistics` yok. `smartdrive_description` tamamlandı, `smartdrive_control` CMake üretiminde `/opt/ros/jazzy/include/pal_statistics` bulunamadı; kalan iki paket işlenmedi. Gazebo testi mevcut yerel ROS overlay'iyle çalıştı; temiz build PASS değildir. |

Canlı tarayıcı yakalamasının ilk denemesi durum değişimi sırasında snapshot yarışıyla, ikinci denemesi 0,2516 m eşzamanlı olmayan API/UI poz farkını 0,25 m sınırıyla karşılaştırdığı için **FAIL**, sonraki bir deneme Playwright handle ayrıştırma hatasıyla **FAIL** oldu. İkinci denemenin [ham kaydı](live-browser-attempt-2.json) korunur. Test aynı sayfa/aynı örnek anında poz yakınsamasını bekleyecek biçimde düzeltildi; nihai iki gerçek görev gözleminde kontrol geçti. Bu ara hatalar simülatör navigasyon görevi başarısızlığı olarak sayılmaz; iki görev de ayrı JSON raporlarında PASS'tir.

## Tekrar çalıştırma

Ana [README](../../../../../README.md) ve [Mission Control kurulum rehberi](../../../../../mission-control/README.md) ile Docker, Gazebo ve gateway'i başlatın. Görev testi ayrı terminalde, depo kökünden:

```bash
python3 mission-control/tests/gazebo_transport.py --missions 1 --report-dir build/visual-polish/gazebo-task
```

Edge/Playwright testleri `mission-control/web` dizininden, web/API ayaktayken:

```bash
node tests/visual_polish_test.mjs
# Bu komutu gerçek görev çalışırken başlatın:
node tests/visual_live_capture.mjs
```

`visual_live_capture.mjs` canlı görevde en az 20 rota noktası bekler; görev başlamadan açılması gerekir. `.env` içindeki operatör anahtarını yalnız yerel tarayıcı oturumu kullanır; görüntülere ve rapora anahtar yazılmaz. Docker ile yeniden derleme: `docker compose --env-file mission-control/.env -f mission-control/compose.yaml up -d --build web`.

## Korunan sınırlar

Isaac Sim Mission Control tek görev denemesi **`ABORTED: 105`**, Isaac uzun görev serisi **10/11 ve başarısız seri**, ön destek tekeri PhysX teması **açık**, Gazebo aralıklı yeniden planlama hatası **açık**. Fiziksel STM32, motor, sensör ve güvenlik devresi testi **yapılmadı**. Bu çalışmada Isaac stres veya fiziksel donanım testi tekrar edilmedi. 3B sahne sertifikalı güvenlik işlevi veya fiziksel olarak doğrulanmış RevF1 tasarımı değildir.
