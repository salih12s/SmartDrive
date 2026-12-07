# Milestone 5 Isaac Sim doğrulama raporu

Tarih: 7–8 Aralık 2026. Dal: `feature/isaac-sim`; taban: `589f3ed`. Bu rapordaki Isaac sonuçları Windows'taki gerçek Isaac Sim 6.2.0 çalıştırmalarından, Gazebo sonuçları ayrı bir Gazebo Harmonic koşusundan gelir. Fiziksel STM32 kartı bu çalışmada test edilmedi.

## Ortam ve kapasite

Windows Isaac Sim `6.2.0-rc.14+release.52805.02189a84.gl`, RTX 5060 Laptop GPU, 8151 MiB VRAM, 617.42 sürücü. Isaac uyumluluk aracı GPU ve sürücüyü tanıdı, **VRAM denetimini başarısız** bildirdi: 8,55 GB ondalık bellek, aracın 10 GB eşiğinin altında. Resmi 6.2 asgari donanım tablosu 16 GB VRAM ister. Bu koşular ürünün desteklenen konfigürasyonda olduğunu kanıtlamaz. Windows–WSL Fast DDS eşleri geçici XML profiliyle kuruldu; güvenlik duvarı değiştirilmedi.

## Gerçek koşular

| Alan | Sonuç | Ölçüm / kanıt |
|---|---|---|
| RevF1 aktarımı | **Geçti** | Resmi URDF aktarıcısı `1 succeeded, 0 failed`; Windows yerel geçici dizininden taşınabilir USD. Sahne açılışında 6 eklem ve 20 collision prim doğrulandı. |
| PhysX manuel sürüş | **Geçti** | İleri, geri, yerinde dönüş ve duruş kontrollerinin altısı geçti. İleri bitiş x=0,199 m; dönüş sonrası yaw=0,333 rad; son z=0,080 m. [Drive verisi](drive.json). |
| LiDAR, IMU, kamera, saat | **Geçti** | WSL Jazzy abonesi 51 adet 270°/1081 örnekli `/scan`, 201 IMU, 226 RGB görüntü, 602 `/clock` aldı. [Sensör verisi](sensors.json). |
| SLAM ve harita kaydı | **Geçti, kapsamı sınırlı** | Gerçek SLAM Toolbox `/map` akışı; `map_saver_cli` 177×139 hücre, 0,05 m/piksel PGM/YAML kaydetti. Fabrikanın tamamı keşfedilmedi. [Haritalama](mapping.json), [topic gözlemi](mapping-topics.json). |
| EKF ve TF | **Geçti, kısa gözlem** | Canlı `map → odom → base_link`. Bir hareket koşusu sonunda EKF (0,3510; 0,0216), Isaac ground truth (0,3547; 0,0202) m: örnek konum farkı yaklaşık 0,0039 m. Bu tek örnek istatistiksel doğruluk değildir. |
| AMCL ve Nav2 | **Yakın hedef geçti** | Taze Nav2 koşusunda `NavigateToPose` `SUCCEEDED`, son konum hatası 0,1945 m ve duvar süresi 24,6 s. Bir önceki koşuda 0,1892 m ve 6,3 s. Hedef `(0,2; -0,2)` ve Nav2 XY toleransı 0,2 m olduğu için **uzun rota başarı testi sayılmaz**. |
| Görev iptali | **Geçti** | Hareketli hedef için iptal kabul edildi; action durumu `CANCELED` (5). |
| Ulaşılamayan hedef | **Geçti** | Raf içindeki `(0,95; 0,75)` hedefi `ABORTED` (6), Nav2 hata kodu 208. |
| Hareket sırasında LiDAR kesintisi | **Geçti** | Hareket komutu görüldükten sonra `/scan` kesildi; sayaç 27'de kaldı. Son `/isaac/cmd_vel` komutları sıfırdı ve collision monitor geçersiz kaynağı raporladı. [Nav2 action kaydı](navigation.json). |
| Tekrar | **Kısmi** | Yakın hedef iki taze koşuda ve tekrar koşularında başarılı; iptal/kesinti koşulları tekrar edildi. Uzun mesafe görev serisi tamamlanmadı. |
| Gazebo / firmware regresyonu | **Ayrı koşular** | Gazebo ilk koşu 14/15, temiz tekrar 15/15; ayrıntı aşağıda. Firmware host `ctest` 17/17 geçti. Sandbox içindeki LeakSanitizer başlatma hataları başarı sayılmadı, sandbox dışı gerçek tekrar geçmiştir. |

İlk PhysX sürtünme/tork denemeleri duruşta sıçrama nedeniyle başarısız oldu. Son ayarlar altı hareket kontrolünden geçti; bunlar fiziksel malzeme ölçümü değildir. İlk Nav2 denemelerinde raf yakınındaki hedef `ABORTED` ve bir uzun hedefde süre dolması görüldü. Tekrar ve başarısız koşular `build/isaac/` günlüklerinde saklıdır; bu dizin geçici çalışma çıktısıdır.

## Gazebo regresyonu

Aynı RevF1 ve Jazzy/Gazebo kodu ile ilk başsız koşuda haritalama geçti, navigasyonda 14/15 kontrol geçti. Eklenen palet costmap'te 100 maliyetle işaretlendi, yeni yol paletten 0,669 m açıldı; fakat robot hedefe ilerlerken planner daha sonra yol bulamadı ve `replanned_goal` `ABORTED`/104 ile bitti. [İlk başarısız sonuç](gazebo-regression-first.json) saklandı.

Aynı kayıtlı haritayla temiz Gazebo navigasyon tekrarında **15/15 kontrol geçti**. Yeniden planlanan hedef `SUCCEEDED`, 48,466 s simülasyon süresi, 0,197 m son hata ve 0,623 m palet açıklığı verdi. İptal ve LiDAR kesintisinde durma sırasıyla 0,80 s ve 0,92 s idi; fabrika görevlerinde çarpışma mesajı yoktu, ayrı temas probu ölçüm hattını doğruladı. [Geçen tekrar sonucu](gazebo-regression-repeat.json). İlk başarısızlığın kök nedeni kesin ayrıştırılmadı; bu iki koşu uzun dönem güvenilirlik kanıtı değildir.

## Performans

| Koşul | FPS | Gerçek zaman oranı | VRAM / GPU |
|---|---:|---:|---|
| Yalnız PhysX hareket safhaları | 50,4–58,6 | 0,84–0,98 | Ölçülmedi |
| ROS sensörleri ve RGB kamera | yaklaşık 17,2 | yaklaşık 0,287 | 2734 MiB, GPU %35 tek örnek |
| Nav2 + LiDAR, kamera kapalı | yaklaşık 29,0 | yaklaşık 0,483 | 2650 MiB, GPU %14 tek örnek |

FPS, ana Isaac döngüsünde işlenen kare sayısının duvar süresine bölümüdür; gerçek zaman oranı 60 Hz simülasyon saatinin duvar süresine oranıdır. GPU kullanım değerleri anlık örnektir, ortalama veya tepe değildir. Kamera kapalı Nav2 koşusu için 5212 kare/180 s kullanıldı. [Performans verisi](performance.json) hesap yöntemini ve örnekleri içerir. Önceki RevF1 Gazebo raporunda nominal hedef 22,863 s ve 0,1763 m hata ile bitmişti; Isaac hedefi ve harita farklı olduğundan süreleri doğrudan performans üstünlüğü olarak karşılaştırmak geçersizdir.

## Açık doğrulama sınırları

- Hareketli engelden kaçınma ve **yeniden rota planlama** başarılı bir görevle kanıtlanmadı. RTX LiDAR günlüğü Motion BVH kapalıyken hareketli nokta bulutunun doğru olmayacağını ayrıca bildiriyor.
- 0,09 m alçak engel, yaklaşık 0,385 m yükseklikteki 2B LiDAR düzleminin altındadır. Bu kör nokta geometrik olarak tespit edildi; engelle fiziksel çarpışma, temas kuvveti ve çarpışma sayısı ölçülmedi. Dört tekerleğin sürekli temas ettiği de contact sensörüyle ölçülmedi.
- Tam fabrika keşfi, güvenilir uzun mesafe Nav2 görevi, geniş görev tekrarı ve RViz ekran görüntüsü yapılmadı. Kayıtlı harita ve Isaac kamera görüntüsü mevcut; [fabrika görüntüsü](overview.png), [harita görüntüsü](factory-map.png).
- Malzeme kütleleri, atalet ve sürtünmeler önceki RevF1 varsayımlarıdır; fiziksel tartım, yüzey ölçümü ve STM32 kart testi yoktur. Yazılımın sıfır hız komutu sertifikalı acil durdurma değildir.

## Komutlar

Tekrarlanabilir hazırlık ve çalışma komutları [teknik eğitim belgesinde](../../milestone-05-isaac-sim.md#tekrar-çalıştırma) bulunur. Çıktıların kaynağı `tools/isaac/run_factory.py`, `run_ros_factory.py`, `verify_topics.py`, `map_and_save.py` ve `nav_test.py` betikleridir.
