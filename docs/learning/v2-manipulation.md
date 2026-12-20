# SmartDrive V2 · İki istasyon arasında otonom taşıma

RevF1, A istasyonunda turuncu küpü kavrıyor, kolunu taşıma pozisyonuna alıyor ve 1,6 m ilerleyerek B istasyonunda bırakıyor. 48 mm kenarlı, 80 g kütleli küp görev boyunca aynı Gazebo dünyasında kalıyor. Tutucu parçayı sürtünme ve temas kuvvetleriyle taşıyor. Görev sırasında yazılım küpün konumunu değiştirmiyor veya onu tutucuya sabitlemiyor.

## Deney 6 · Kesintisiz fabrika turu

V2.5 senaryosu [V1 fabrikasını](../../src/smartdrive_navigation/worlds/smartdrive_factory.sdf), V2 kolunu ve üç çalışma masasını tek Gazebo dünyasında birleştirir. [Kurulumdan](#kurulum-ve-ilk-deneyi-çalıştırma) sonra depo kökünde çalıştır.

```bash
tools/v2/run.sh --factory
```

![RevF1 raf koridorunda](figures/v2-bench/factory.png)

| Durak | Robot ne yapar? | Doğrulama |
| --- | --- | --- |
| D → A | Haritada bulunmayan taşıma arabası geçerken bekler. | Araba hareket ederken duruş, ardından yolun tamamlanması |
| A | İşaret 7 ile hizalanır. Tepe kamerasıyla ölçtüğü küpü kavrar. | 500 ms kesintisiz duruş ve taşıma pozisyonu |
| A → B | Yükle döner, rafların arasından geçer ve işaret 12'de yükü bırakır. | Yükseklik, şasi eğimi, temaslar ve bırakma hatası |
| B → C | B'deki kamera aynı serbest küpü yeniden ölçer. Robot küpü kavrayıp işaret 23'e taşır. | İkinci ölçümün önceki teslimatla tutarlılığı ve bırakma hatası |
| C → D | Kolu toplar ve başlangıç noktasına döner. | İşaret 30 ve park denetimi |

![Robot B istasyonunda önceki teslimatın küpünü yeniden kavrarken](figures/v2-bench/factory-regrip.png)

[Konum kestirimi](../../src/smartdrive_manipulation/scripts/factory_nav.py) tekerlek açılarını ve IMU'nun düşey eksen açısal hızını V1 EKF yapılandırmasıyla birleştirir. AMCL, lidar taramalarını duvar, raf, kasa, palet ve masa desteklerinden çıkarılan haritayla eşleştirir. Nav2'nin iki maliyet haritası da canlı taramaları kullanır. Yerel denetleyici dönüşte robotun kapladığı alanı denetler. İleri hareket için ayrıca lidar ölçümlerine dayanan bir mesafe sınırı vardır. [Taşıma arabası](../../src/smartdrive_manipulation/worlds/crossing.sdf) ilk kalkışta sabit bir hatta 0,62 m/s ile 3 m gider.

[Yanaşma denetimi](../../src/smartdrive_manipulation/scripts/factory_ops.py) geniş açılı zemin kamerasında doğru işareti arar. İlk ölçüm 17 cm veya 0,17 rad sınırının dışındaysa tur durur. Robot gerekirse geri çıkar, açı ve mesafeyi düzeltir, sonra tekrar ölçer. Son duruşta **4 mm ve 0,015 rad** sınırları geçerlidir. Doğrulanan işaret AMCL için yeni bir konum referansı sağlar. Gazebo'nun gerçek şasi ve küp pozları fizik denetimi ve kayıt için kullanılır.

Küpün pozunu teslimatlar arasında sıfırlayan veya küpü çenelere bağlayan bir işlem yoktur. MoveIt/FCL planlanan ve ölçülen kol hareketlerini sınar. Gazebo yük taşınırken küp merkezinin tutucu merkezinden 6 mm'den fazla uzaklaşmasını veya şasi eğiminin 0,01 radyanı aşmasını hata sayar. Her teslimatta son 500 ms boyunca küp merkezi hedefin en fazla 10 mm uzağında kalmalıdır.

Çıktılar `build/v2/factory/` altında tutulur. `result.json` görev sayısını, ölçümleri ve hata nedenini, `trace.csv` ise 50 Hz fizik kaydını içerir. `A/` ve `B/` altındaki kamera kareleri ayrı zaman damgaları taşır. `nav2.log` sunucu kayıtlarını içerir. Web bağımlılıkları kuruluysa `replay.html` dosyasında genel görünüm, yakın takip ve üstten görünüm arasında geçiş yapabilirsin. Hareket başladıktan sonra kesilen bir koşuyu incelemek için `node tools/v2/replay.mjs build/v2/factory` kullan.

### İki yerel koşunun sonuçları

| Ölçüm | Komut satırı | Pytest |
| --- | ---: | ---: |
| Simülasyonda geçen süre | 179,16 s | 179,18 s |
| Tamamlanan teslimat | 2/2 | 2/2 |
| Araba geçerken hareketsiz bekleme | 1,82 s | 1,70 s |
| A → B yüklü yol | 6,001 m | 5,916 m |
| B → C yüklü yol | 4,134 m | 4,140 m |
| B'de bırakma hatası | 1,251 mm | 0,445 mm |
| B'de ikinci kameranın ölçümü ile fizik kaydı arasındaki fark | 0,547 mm | 0,375 mm |
| C'de bırakma hatası | 1,201 mm | 1,278 mm |
| D'de işarete göre konum hatası | 0,764 mm | 1,230 mm |

Her iki koşuda da izlenen engellerle temas sayacı sıfır kaldı. Bekleme süresi, araba hareket ederken `brake` durumunda hızın 3 mm/s veya altında olduğu örneklerden hesaplandı. Yüklü yol, ölçülen şasi hızının 20 ms aralıklarla toplanmasıyla elde edildi. Bırakma hatası son yarım saniyenin en büyük üç boyutlu sapmasıdır. Bu iki koşu uzun süreli güvenilirlik ölçümü sağlamaz.

### Deney sınırları

V2.5 için pasif tekerleklerin dönüş sönümü 0,05'ten 0,002 N·m·s/rad değerine indirildi. Bu değer simülasyon varsayımıdır ve donanımda ölçülmedi. V1 ve V2'nin varsayılanları korunur. Kol hareketi sırasında şasi kilitlidir. Bir sonraki sürüşten önce konum verisi yenilenir. İki işin sırası sabittir. D park noktasıdır. Şarj, batarya tüketimi ve Mission Control üzerinden bu dünyaya yeni iş ekleme kapsam dışındadır.

## Deney 5 · A → B teslimatı

[Kurulum gereksinimlerini](#kurulum-ve-ilk-deneyi-çalıştırma) sağladıktan sonra depo kökünde çalıştır.

```bash
tools/v2/run.sh --delivery
```

Bu komut paketi derler, iki Nav2 yolunu ve iki kol hareketini çalıştırır. `mission-control/web` bağımlılıkları kuruluysa **`build/v2/delivery/replay.html`** dosyasını da üretir. Tarayıcıda kaydı açıp yakın planı seç. Sürüş sırasında kamera robotu takip eder. Yaklaşık 15. saniyede kavramayı, 23. saniyede yüklü sürüşü, 33. saniyede bırakmayı görebilirsin.

![RevF1 B istasyonunda küpü hedefe indirirken](figures/v2-bench/delivery.png)

### Görev akışı

1. Robot A'nın 1,4 m gerisinden hareket eder. Nav2, statik bir haritada iki masa desteğini hesaba katar. Şasinin konumu tekerlek odometrisiyle izlenir.
2. [Şasi altındaki kamera](../../src/smartdrive_manipulation/scripts/fiducial.py) zemine 50 mm uzaktan bakar. Gazebo 640 × 480 görüntüyü 10 Hz hızında üretir. OpenCV, 48 mm genişliğinde ArUco 4×4 işaretinin dört köşesinden boyuna ve yanal hatayı, ayrıca yön açısını hesaplar. A için 7, B için 12 numaralı işaret gerekir. İstasyon konumunun hesaplanmasında Gazebo'nun doğrudan X, Y ve yön bilgisi kullanılmaz.
3. [Yanaşma denetimi](../../src/smartdrive_manipulation/scripts/delivery.py) yanal hata 4 mm'yi veya yön hatası 0,015 radyanı aşarsa işlemi durdurur. Boyuna düzeltme ileri yönde 24 mm/s ile sınırlıdır. Her düzeltmeden sonra yeni görüntü gerekir. Kol hareketi için 500 ms boyunca 26 duruş ölçümü ve ikinci bir görsel doğrulama gerekir.
4. A'daki tepe kamerası duruştan en az 400 ms sonra RGB-D görüntüsüyle küpü bulur. MoveIt 2 ve FCL iki istasyonda da eklem hareketini yürütmeden önce 1 ms aralıklarla çarpışmaya karşı denetler. Bu deneyde iki doğrudan hareket de açık. OMPL ile alternatif yol arama Deney 3'te sınanır.
5. [Fizik deneyi](../../src/smartdrive_manipulation/src/bench_physics.cpp) sürüşe izin vermeden önce kolun toplandığını ve parmakların küpü tuttuğunu kontrol eder. Yüklü sürüşte takım merkezinden 6 mm'den fazla kayma, 0,01 radyandan fazla şasi eğimi veya istasyon engeliyle temas deneyi keser. Bu kontroller simülasyon ölçümlerine dayanır.
6. Robot B'de yeniden görsel doğrulama yapar. Küpü hedefe indirir, parmakları açar ve kolu toplar. Son yarım saniyede küp merkezi hedefin 10 mm çevresinde kalmalıdır.

[Başarılı koşu](results/v2-bench/delivery.json) iki istasyonun kamera ölçümlerini ve kol denetimlerini içerir. `trace.csv` her 20 ms'de bir şasinin, kolun ve serbest küpün durumunu saklar. `tag-7-verified.png` ile `tag-12-verified.png` son kamera görüntüleridir. `approach.json` ve `approach_b.json` Nav2 yollarını içerir.

**Yanlış istasyon deneyi** için `tools/v2/run.sh --wrong-tag` çalıştır. Nav2 A'ya ulaşır, fakat kameraya 7 yerine 9 numaralı işaret görünür. Beklenen çıkış kodu 2, [ret nedeni](results/v2-bench/wrong-tag.json) `missing_or_wrong_marker`. Kol açılmaz ve kavrama komutu üretilmez.

### Mission Control ile çalıştırma

`--delivery` ile ilk derlemeyi tamamladıktan sonra Docker Compose çalışırken aşağıdaki komutları ayrı terminallerde başlat.

```bash
tools/run_acceptance.sh gazebo-v2 services
tools/run_acceptance.sh gazebo-v2 gateway
```

[Paneli aç](http://127.0.0.1:3006). Yerel `build/acceptance/profiles/gazebo-v2/.env` dosyasındaki `MISSION_OPERATOR_KEY` ile oturum aç. **Robotu etkinleştir** ve **Görev oluştur** düğmelerini kullan. Panelde şasi, kol ve küp üstten görünür. Çene açıklığı, küp yüksekliği ve hareket aşaması Gazebo kaydından gelir. API 8086 numaralı portu, görev geçmişi ayrı bir PostgreSQL birimini kullanır.

![Mission Control üzerinden yüklü geçiş](figures/v2-bench/mission-control.png)

[Gateway](../../mission-control/gateway/delivery_gateway.py) her yeni görev için başlangıç konumunda ayrı bir simülasyon açar. Kaldırma doğrulanınca API'ye `LOADED` sonucu gönderir. B komutu aynı göreve aitse robot ikinci etaba geçer. Bırakma, geri çekilme ve konum denetimleri geçince `DELIVERED` sonucu görevi tamamlar. Operatörün ara yük onayı vermesi gerekmez. V1 profillerinde mevcut onay akışı devam eder.

İptal, API bağlantı kaybı veya zaman aşımı o görevin simülasyon süreçlerini sonlandırır. İptalden sonra gönderimi yeniden etkinleştirmek gerekir. Kapatırken aktif görevi iptal et, gönderimi devre dışı bırak, gateway terminalinde Ctrl+C kullan ve `tools/run_acceptance.sh gazebo-v2 stop` çalıştır. Görev klasörleri `build/v2/missions/` altında kalır. Bir görevi 3B olarak izlemek için `node tools/v2/replay.mjs build/v2/missions/<görev-kimliği>` kullan.

### Deneyin kapsamı

Bu sürüm, iki sabit istasyonu olan düz ve boş bir koridoru kapsar. Masa destekleri koridordan uzak kenardadır. İlk yerleşimde Nav2 desteğin etrafından dolanırken yaklaşık 21 mm yanal hata oluştu ve kol açılmadı. Yanal hata ve açılı yaklaşma için otomatik düzeltme, yüklü dönüşler, bilinmeyen engeller ve aralıksız çoklu görevler açık konulardır. Her görev yeni bir dünyada başlar. Bu deneyde canlı LiDAR, AMCL, Isaac Sim ve gerçek donanım kullanılmaz.

Önceki dört deney aşağıda aynı komutlarla tekrarlanabilir.

## Deney 4 · Mobil şasiyle yanaşma

```bash
tools/v2/run.sh --dock
```

**`build/v2/dock/replay.html`** dosyasını tarayıcıda aç. Sürüşte turkuaz çizgi Nav2 yolunu, beyaz köşeler park alanını gösterir. Yaklaşık 9,5 saniyede kol açılmaya başlar. 21,5 saniyede yakın plana geçerek küpün kırmızı engelin yanından geçişini izleyebilirsin. Zaman çubuğundaki her aşama aynı Gazebo koşusundan gelir.

![Toplanmış kol, RevF1 ve Nav2'nin istasyona yaklaşma yolu](figures/v2-bench/docking.png)

### Kolun açılmasına nasıl karar veriliyor?

1. Robot hedefin 1,4 m gerisinde, masaya dönük ve kolu toplanmış halde başlar. Gazebo'da şasiyi dünyaya bağlayan sabit eklem yoktur. Kolun sürüş pozisyonunu koruduğu fizik adımlarında kontrol edilir.
2. [Nav2 istemcisi](../../src/smartdrive_manipulation/scripts/station_nav.py), V1'in RevF1 ayak izini ve denetleyici ayarlarını kullanır. NavFn, `ComputePathToPose` ile rotayı bulur. Regulated Pure Pursuit, `FollowPath` ile diferansiyel tekerlek hızlarına dönüştürülecek komutları üretir. Konum hesabı iki tekerleğin ölçülen dönüşlerine dayanır. 250 ms'den eski bir komut silinir ve yenisi gelene kadar hız sıfırlanır.
3. [Yanaşma kontrolü](../../src/smartdrive_manipulation/scripts/docking.py) Nav2 başarısından sonra şasinin konumunu ayrıca denetler. Bu deneyde **Gazebo'nun şasi pozu ideal bir istasyon sensörü olarak kullanılır**. Robot en fazla 40 mm geride, yanal hata en fazla 4 mm ve yön hatası en fazla 0,015 radyan ise son yaklaşmaya izin verilir. Son düzeltme yalnızca ileri yönde, 24 mm/s hızla yapılır.
4. Kolun açılması için 500 ms boyunca 50 Hz hızında kesintisiz ölçüm gerekir. Yatay konum hatası en fazla 4 mm, hız en fazla 3 mm/s ve açısal hız en fazla 0,01 rad/s olmalıdır. Yön, şasi eğimi, aks yüksekliği, tekerlek komutları ve kol pozisyonu da kontrol edilir.
5. Kamera duruş doğrulamasından sonra en az 400 ms bekleyerek yeni bir RGB-D ölçümü alır. Küp ve hedef koordinatları park eden robotun çerçevesine dönüştürülür. MoveIt 2 kolun açılmasından tekrar toplanmasına kadar tüm planı denetler. İşlem boyunca tekerlek komutları sıfırda kalır.

![Küpü taşıyan kol ve doğrulanmış duruş bilgisi](figures/v2-bench/docked-transfer.png)

| 18 Aralık 2026 tarihli yerel kayıt | Ölçüm |
|---|---:|
| Nav2 sonrasında istasyona uzaklık | 16,104 mm |
| Son düzeltmeden sonra istasyona uzaklık | 1,705 mm |
| Şasinin ileri hareketi | 1.398,295 mm |
| Kolun ilk hareketi | 9,50 s |
| Engelle veya masa ayağıyla temas görülen adım | 0 |
| Küpün hedef merkezine son uzaklığı | 0,185 mm |
| Kol tekrar toplandığında toplam simülasyon süresi | 29,42 s |

[Başarılı koşunun ölçümlerinde](results/v2-bench/dock.json) tekerlek odometrisini, bağımsız konum kontrolünü ve kolun 19.940 komut örneğine ait denetim sonuçlarını bulabilirsin.

**Erken duruş deneyi** için ayrı bir hedef verilir.

```bash
tools/v2/run.sh --dock-short
```

Nav2'ye istasyonun 120 mm gerisindeki nokta gönderilir. [Erken duruş kaydında](results/v2-bench/dock-short.json) Nav2 kendi hedefini başarılı saydı. İstasyon kontrolü 135,659 mm uzaklık ölçtü ve `outside_capture_zone` nedeniyle kolu kapalı tuttu. Beklenen çıkış kodu **2**. Bu koşuda araç hareket ettiği için **`build/v2/dock-short/replay.html`** üretilir. Kavrama komutu dosyası yazılmaz.

Her iki klasörde de `approach.json` Nav2 yolunu, `nav2.yaml` ve `nav2.log` etkin ayarları ve günlükleri içerir. `trace.csv` şasi konumunu, tekerlek açılarını, hız komutlarını ve kol ölçümlerini kaydeder. `result.json` içindeki `docking` bölümü Nav2 sonucunu ve son konum kontrolünü ayrı gösterir. Nav2 sistem saatini, fizik kaydı simülasyon saatini kullanır. Süre ve son konum yeniden çalıştırıldığında biraz değişebilir.

Bu deney tek istasyonda düz yaklaşmayı kapsar. Nav2, masa ayağını içeren statik bir harita ve tekerlek odometrisi kullanır. AMCL, canlı LiDAR, Mission Control ve fiziksel sürücüler bu koşuda devrede değildir. Bu koşuda küp aynı masada taşınır. İstasyonlar arası sürüş Deney 5'te yer alır.

## Deney 3 · Engelden kaçınma

```bash
tools/v2/run.sh --obstacle
```

**`build/v2/obstacle/replay.html`** dosyasını tarayıcıda aç. Yakın planda 10. saniyeye gelince kolun küpü kırmızı engelin yanından geçirdiğini görebilirsin. Kesikli turuncu çizgi elenen düz yolu, turkuaz çizgi planlanan yolu gösterir. Çizgiler tutucu merkezinin planından, kolun ve küpün hareketi Gazebo ölçümlerinden gelir. Üstten görünümde iki yolu karşılaştırabilirsin.

![Turuncu küp engelin yanından geçerken planlanan ve elenen yollar](figures/v2-bench/obstacle.png)

Kamera, başlangıç işaretinden 80 mm ileri kaymış küpü buluyor. Kırmızı engel 160 × 40 × 280 mm boyutlarında ve konumu önceden biliniyor. [Planlayıcı](../../src/smartdrive_manipulation/scripts/obstacle.py) ve Gazebo aynı masa ve engel geometrisini kullanıyor. Planlayıcı her engel yüzeyine 12 mm pay ekliyor. Bu sayı ölçülmüş en kısa mesafeyi belirtmiyor.

1. [MoveIt 2 ve FCL](../../src/smartdrive_manipulation/src/v2_planning.cpp), [kol modeli ve çarpışma kurallarıyla](../../src/smartdrive_manipulation/config/smartdrive_v2.srdf) önce açık tutucunun hizalanmasını, sonra küple birlikte taşımayı denetliyor. Her iki düz yolda da tutucu gövdesi engelle kesişiyor.
2. OMPL RRTConnect, tutucu aşağı bakarken omuz ve dirseğin üç bağımsız açısı üzerinden iki ayrı yol arıyor. Bilek açıları bu yönelimi koruyacak şekilde hesaplanıyor. Taşıma sırasında küp, çarpışma hesabında tutucuya bağlı kabul ediliyor. Gazebo'da ise küp serbest ve kayabilir.
3. Hareket başlamadan önce tüm plan 1 ms aralıkla eklem konumu, hız ve çarpışma açısından kontrol ediliyor. Hareketten sonra 50 Hz hızında ölçülen eklem konumları yeniden denetleniyor. Ayrıca Gazebo, engelle temas olan fizik adımlarını sayıyor.

| Yerel Gazebo koşusu | Sonuç |
|---|---:|
| Hareket süresi, kamera ve planlama beklemesi hariç | 14,86 s |
| Kontrol edilen komut / ölçülen eklem örneği | 14.860 / 743 |
| Gazebo'da engelle temas görülen adım | 0 |
| Ölçülen eklem konumlarında bulunan çarpışma | 0 |
| Taşıma sırasında küpün en düşük kaldırılma yüksekliği | 113,52 mm |
| Küp merkezinin hedefe son uzaklığı | 0,193 mm |

`paths.json` hizalama ve taşıma için iki yolu metre cinsinden saklar. `result.json` içindeki `planning` bölümü ilk çarpışan parçaları ve denetim sonuçlarını içerir. `trace.csv` içindeki `barrier_contact_ticks` birikimli temas sayacıdır. [Kontrol testinde](../../src/smartdrive_manipulation/test/test_planning.py) aynı sayaç masaya uygulandı ve masada duran küpün teması 400 adım boyunca algılandı.

**Kapalı geçişi denemek için** aşağıdaki komutu çalıştır.

```bash
tools/v2/run.sh --blocked
```

420 × 40 × 420 mm engel, arama alanı boyunca geçişi kapatır. Beklenen çıkış kodu **2**. `build/v2/blocked/result.json` içinde `no_collision_free_path: align` ve `motion_samples: 0` görülür. Kol gözlem konumunda kalır. Görev tamamlanmadığı için `passed` değeri `false` olur. Hareket komut dosyası ve oynatma kaydı üretilmez.

## Deney 2 · Kamerayla kavrama

```bash
tools/v2/run.sh --vision
```

Küpü ilk deneydeki konumundan X yönünde 80 mm ileri taşıyoruz. Kol sabit bir gözlem konumunda bekliyor. Masa üzerindeki [RGB-D kamera](../../src/smartdrive_manipulation/worlds/overhead.sdf) 640 × 480 piksel çözünürlükte, 5 Hz hızında renk, derinlik ve kamera kalibrasyonu yayınlıyor. [Algılama kodu](../../src/smartdrive_manipulation/scripts/rgbd.py) ilk 400 ms içindeki kareleri atlıyor. Üç mesajın simülasyon zamanı aynı olmalı.

Turuncu bölgenin üst yüzeyini derinlikten ayırıyoruz. Üst yüzeyin yüksekliğini, genişliğini ve doluluk oranını kontrol ediyoruz. Ölçülen piksel merkezini kamera iç parametreleriyle üç boyuta taşıyıp sabit kamera konumuna göre dünyaya dönüştürüyoruz. Küpün merkezini bulmak için üst yüzeyden 24 mm aşağı iniyoruz. Küpün simülasyondaki gerçek konumu yalnızca deney sonrasında hata ölçmek için kullanılıyor. Bırakma noktası önceden belirlenmiş durumda.

![Kaydırılmış küpü taşıyan kol ve kameranın işaretlediği ilk görüntü](figures/v2-bench/vision.png)

**`build/v2/vision/replay.html`** dosyasında soldaki düğme ilk geçerli renk görüntüsüyle derinlik haritası arasında geçiş yapar. Çerçeve, hesaplamada kullanılan üst yüzeyi gösterir. Bu panel hareketten önceki ölçümü gösterir, kol hareket ederken güncellenmez. Sağdaki değerler ve 3B oynatma, Gazebo hareket kaydından gelir.

| Yerel Gazebo deneyi | Kamera merkez hatası | Hedef merkezine son uzaklık | Sonuç |
|---|---:|---:|---|
| Sabit komut, X +80 mm | — | 368,782 mm | Kavrama kaçtı |
| Kameralı, X +80 mm | 0,420 mm | 0,253 mm | Taşındı |
| Kameralı, X −52 mm ve Y +56 mm | 0,715 mm | 0,462 mm | Taşındı |
| Boş masa | — | — | Yaklaşma başlamadı |
| X +130 mm ve Y +32 mm | — | — | Hizalama hedefi erişim dışında kaldı |

Kameralı +80 mm koşusunda 11,2 saniyelik hareketin 2,2 saniyesi hizalamaya ayrıldı. Gözlem için beklenen süre bu kayda dahil değil. Ölçüm dosyaları aynı dizinde bulunur.

- `rgb.png`, `depth.npy` ve `camera.json` sırasıyla renk görüntüsünü, metre cinsinden ham derinliği ve zaman damgalı kamera iç parametrelerini saklar. `depth.png` yalnızca renkli bir önizlemedir.
- `scan.txt` gözlem konumunu belirtir. `commands.txt` yalnızca bir hedef bulunup bütün hareket planı eklem sınırı kontrolünden geçince yazılır.
- `result.json` içindeki `vision` alanı tespiti veya bekleme nedenini kaydeder. Ölçüm geçersizse, birden fazla aday varsa veya plan sınırları aşıyorsa program 2 koduyla çıkar ve yaklaşma komutu göndermez. Kamera veya Gazebo altyapı hataları ayrıca incelenmelidir.

Farklı girişler için önce yukarıdaki betiği çalıştır. Aşağıdaki ilk iki komut beklenen bekleme durumlarını üretir. Bağımsız sonuç klasörleri, önceki ölçümlerin üzerine yazılmasını önler.

```bash
source /opt/ros/jazzy/setup.bash
source build/v2/install/local_setup.bash
ros2 run smartdrive_manipulation pick_place --vision --empty
ros2 run smartdrive_manipulation pick_place --vision --offset-mm 130 32 --output build/v2/unreachable
ros2 run smartdrive_manipulation pick_place --vision --offset-mm -52 56 --output build/v2/diagonal
```

## Kurulum ve ilk deneyi çalıştırma

Proje kökünde Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic ve mevcut [V1 geliştirme ortamı](v1-clean-install.md) kullanılır. Paket ayrıca Gazebo C++ geliştirme dosyalarını (`ros-jazzy-gz-sim-vendor`), Xacro ve testler için `ros-jazzy-ament-cmake-pytest` kullanır. Kameralı deneyde ayrıca Gazebo Transport Python bağları, OpenCV (`python3-opencv`), NumPy (`python3-numpy`) ve Ogre 2 için EGL gerekir.

Engel deneyleri için `ros-jazzy-moveit-core`, `ros-jazzy-ompl`, `pybind11-dev` ve Python geliştirme dosyaları gerekir. MoveIt Core veya OMPL eksikse [kurulum betiği](../../tools/v2/local_moveit.sh) eksik Jazzy paketlerini yapılandırılmış APT depolarından indirip `build/v2/moveit/overlay` altına açar. Sistem paketlerini değiştirmez. İlk indirme için güncel APT dizini ve ağ erişimi gerekir. ROS dışındaki geliştirme bağımlılıklarının sistemde kurulu olması gerekir. İlk iki deney MoveIt kurulmadan da çalışır.

Mobil deneyler için ayrıca V1 çalışma alanındaki `smartdrive_navigation` paketi, `ros-jazzy-nav2-controller`, `ros-jazzy-nav2-planner`, `ros-jazzy-nav2-navfn-planner`, `ros-jazzy-nav2-regulated-pure-pursuit-controller` ve `python3-yaml` paketleri gerekir. Deney 6 ayrıca `ros-jazzy-nav2-amcl`, `ros-jazzy-robot-localization` ve `ros-jazzy-tf2-ros-py` paketlerini kullanır. Deney 5 ve 6 için OpenCV kurulumunda `cv2.aruco` modülü bulunmalıdır. Betik, yalnızca yerel makinede ayrı bir ROS ad alanıyla planlayıcı ve denetleyiciyi başlatıp işlem sonunda kapatır. V1'in fabrika navigasyonunu başlatmak gerekmez.

```bash
tools/v2/run.sh
```

Betik kendi derleme alanını `build/v2/` altında oluşturur. Mission Control, Docker, STM32 ve çalışan bir Gazebo sunucusu gerekmez. `mission-control/web` bağımlılıkları kuruluysa betik ayrıca **`build/v2/bench/replay.html`** üretir. Bu dosyayı WebGL destekli bir tarayıcıda aç. Fareyle sahneyi döndürebilir, yakın plana geçebilir ve zaman çubuğunu sürükleyebilirsin. Kaydın verileri ve model dosyanın içindedir.

İlk kurulumda yalnızca fizik deneyi çalıştıysa oynatıcıyı sonradan da üretebilirsin. Web bağımlılıkları ile Node.js aynı işletim sistemine ait olmalı. WSL içinde Windows Node.js kullanıyorsan son komutta `node.exe` kullan.

```bash
(cd mission-control/web && npm ci)
node tools/v2/replay.mjs
node tools/v2/replay.mjs build/v2/vision
node tools/v2/replay.mjs build/v2/obstacle
node tools/v2/replay.mjs build/v2/dock
node tools/v2/replay.mjs build/v2/dock-short
```

| Dosya | İçerik |
|---|---|
| `build/v2/bench/robot.urdf` | RevF1, direk, altı döner eklem, iki doğrusal parmak ve takım merkezi |
| `build/v2/bench/scene.sdf` | Sabitlenmiş şasi, masa, hedef alanları ve serbest küp |
| `build/v2/bench/commands.txt` | Her milisaniye için planlanan eklem konumları |
| `build/v2/bench/trace.csv` | Gazebo'dan 50 Hz hızında alınan eklem konumları, tutucu yüksekliği ve küp pozu |
| `build/v2/bench/result.json` | Kabul ölçümleri ve her kontrolün sonucu |

Oynatıcı, ölçülen eklem konumları ve küp pozunu kullanır. Karşılaştırma için iki kayıt incelenirken her kaydın HTML dosyasını kendi çıktı klasöründe yeniden üret.

## Deney 1 · Sabit koordinatlar

![Gazebo kaydının 3B oynatıcısında kavranmış küp ve RevF1](figures/v2-bench/transfer.png)

17 Aralık 2026 tarihinde yerel Gazebo koşusu 9 saniyelik simülasyon verisi üretti. Kenarı 48 mm olan 80 g küpün merkezi başlangıçta (520, 180, 704) mm, hedefte (520, −180, 704) mm konumundadır. Referans noktası, tekerlek aksı hizasındaki `base_link` çerçevesinin zemine izdüşümüdür.

| Kontrol | Geçme koşulu | Ölçüm |
|---|---|---|
| Yatay taşıma boyunca en düşük kaldırma yüksekliği | En az 100 mm | 119,996 mm |
| Son konumun hedef merkezine 3B uzaklığı | En fazla 10 mm | 0,117 mm |
| Bırakma sonrası açıklık | İki parmak da merkezden 38 mm'den uzakta | Toplam 84 mm |
| Bırakma sonrası tutucunun yükselmesi | En az 100 mm | 118 mm |
| Son 0,6 saniyede son konuma en büyük uzaklık | En fazla 1 mm | 0,001 mm altında |

**Olumsuz deney** için küpü X yönünde 80 mm kaydırıp aynı kol komutlarını gönderiyoruz. Küp masada kalıyor. Kaldırma ve yerleştirme kontrolleri başarısız oluyor. Bu senaryoda komutun çıkış kodu 1 olmalı. Sonuçlar `build/v2/miss/` altındadır.

```bash
source /opt/ros/jazzy/setup.bash
source build/v2/install/local_setup.bash
ros2 run smartdrive_manipulation pick_place --miss
```

## Otomatik testler

`tools/v2/run.sh --delivery` ile derledikten sonra aşağıdaki komutlar 28 pytest senaryosunu ve ayrıca beş gateway kontrolünü çalıştırır. Dokuz test kavrama ve kamerayı, üç test engel planlamasını kapsar. [Altı mobil test](../../src/smartdrive_manipulation/test/test_docking.py) duruş süresini, hatalı geri bildirimi, koordinat dönüşümünü, gecikmiş komutları ve iki Nav2 koşusunu sınar. [Altı teslimat testi](../../src/smartdrive_manipulation/test/test_delivery.py) farklı açılardaki işaretleri, geçersiz görüntüyü, yanlış istasyonu ve yüklü sürüşü kapsar. [Dört fabrika testi](../../src/smartdrive_manipulation/test/test_factory.py) harita geometrisini, lidar koridorunu, eski veriyle sürüş kilidini ve kesintisiz turu sınar.

```bash
source /opt/ros/jazzy/setup.bash
source tools/v2/moveit_env.sh
source build/v2/install/local_setup.bash
colcon --log-base build/v2/log test --build-base build/v2/build \
  --install-base build/v2/install --packages-select smartdrive_manipulation \
  --return-code-on-test-failure
colcon test-result --test-result-base build/v2/build/smartdrive_manipulation --verbose
python3 -m pytest -q mission-control/tests/test_delivery_gateway.py
```

Canlı testi boş kuyruk, çevrimiçi gateway ve devre dışı gönderimle başlat. `mission-control/web` dizininde `node tests/delivery_live.mjs 3` komutu Edge ve Playwright ile bir görevi hareket sırasında iptal eder, ardından üç görev oluşturur. WSL'de Windows Node.js kullanıyorsan `node.exe` yaz. [Kontrol sonuçları](results/v2-bench/report.md)

## Tasarım sınırları ve sıradaki deney

- [V2 Xacro](../../src/smartdrive_manipulation/urdf/smartdrive_v2.urdf.xacro) mevcut RevF1 modelini içerir. 360 ve 320 mm kol segmentleri, kütleler, ataletler ve eklem sınırları prototip varsayımlarıdır. Bu verilerle motor veya taşıma kapasitesi seçilmemeli.
- [Hareket planı](../../src/smartdrive_manipulation/scripts/pick_place.py) yukarıdan kavramaya özel analitik ters kinematik ve yumuşak geçişler kullanır. Kameralı deneyde 48 mm kenarlı turuncu küp, sabit aydınlatma, kalibre edilmiş tepe kamerası ve hareketsiz masa varsayılır. Her kavramadan önce bir ölçüm yapılır. Hareketli nesne takibi ve genel nesne tanıma henüz yoktur.
- [Gazebo deneyi](../../src/smartdrive_manipulation/src/bench_physics.cpp) kol için ideal hız kontrolü, her parmak için 6 N ile sınırlandırılmış kuvvet kontrolü kullanır. Sonuçlar gerçek donanım hassasiyetini, yük altında dengeyi veya güvenliği göstermez. Otomatik değerlendirme koşu bittikten sonra yapılır.
- Engel deneyi doğrudan MoveIt Core ve OMPL kullanır. Arama, sabit istasyondaki belirli bir çalışma hacmiyle ve yukarıdan kavramayla sınırlıdır. Kamera yalnızca küpü bulur. Kolun hareket alanında bilinmeyen engelleri algılama, kol hareketi sırasında yeniden planlama ve fiziksel robot üzerinde doğrulama henüz yapılmadı.
- Sonraki adım, Mission Control kuyruğundan aynı fabrika oturumuna iş alıp uzun süreli koşularda hata ve toparlanma oranlarını ölçmektir.
