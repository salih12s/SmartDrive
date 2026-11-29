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

Bu tablo, komutlar gerçekten çalıştırıldıktan sonra doldurulmalıdır.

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

### Sonraki aşama

Sürücü ve encoder varsayımları belirlendikten sonra motor kontrolünü ekle. Ardından odometri ve sensör modellerine geç. Bu milestone'da Nav2, SLAM, STM32, PID, kontrol paneli ve ABB entegrasyonu kapsam dışıdır.
