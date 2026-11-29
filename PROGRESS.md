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
