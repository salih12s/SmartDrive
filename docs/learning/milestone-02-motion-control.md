# Milestone 2 · Hareket kontrolü ve manuel sürüş

Gazebo fizik motoru robotun tekerleklerini, kütlesini ve zeminle etkileşimini hesaplar. ROS tarafındaki kontrolcü gövdenin hız isteğini tekerlek hızlarına çevirir. Bu iki tarafı `gz_ros2_control` birbirine bağlar.

```mermaid
flowchart LR
    T["Klavye · /cmd_vel"] --> D["Differential drive controller"]
    D --> H["Gazebo velocity interface"]
    H --> G["Tekerlekler"]
    G --> S["Position ve velocity feedback"]
    S --> D
    D --> O["/odom ve odom → base_link"]
    S --> J["Joint state broadcaster · /joint_states"]
    J --> R["Robot state publisher · tekerlek TF"]
```

## ros2_control ve Controller Manager

`ros2_control`, bir kontrolcünün simülasyon veya gerçek donanımla konuşmasını sağlayan ROS çerçevesidir. Controller Manager donanım arayüzlerini açar, kontrolcüleri yükler ve komut arayüzünün hangi kontrolcü tarafından kullanıldığını takip eder. Bu projede yöneticiyi Gazebo eklentisi oluşturur. [Controller Manager yapılandırması](../../src/smartdrive_control/config/controllers.yaml)

Simülasyon launch'ı robot dünyaya eklendikten sonra manager servisini bekleyen spawner'ı çalıştırır. Joint State Broadcaster etkinleşince Drive spawner başlar. [Başlatma sırası](../../src/smartdrive_simulation/launch/simulation.launch.py)

## Hardware interface

Donanım arayüzü, tekerlek ile kontrolcü arasındaki sözleşmedir. `velocity` **command interface** tekerleğe istenen açısal hızı yazar. `position` ve `velocity` **state interface** Gazebo'dan tekerleğin hesaplanan açısını ve açısal hızını okur. Gerçek bir robotta motor sürücüsü ve enkoder bu sözleşmenin diğer tarafında yer alabilir. [Arayüzlerin Xacro tanımı](../../src/smartdrive_control/urdf/smartdrive_control.urdf.xacro)

## /cmd_vel nasıl harekete dönüşür?

Klavye `TwistStamped` gönderir. `linear.x` ileri veya geri hızı m/s, `angular.z` dönüşü rad/s olarak ister. Zaman damgası Gazebo'nun ROS'a köprülenen `/clock` konusundan gelir. Differential Drive Controller önce limitleri uygular. Ardından yarıçap `r`, iz genişliği `L` ve sınırlandırılmış gövde hızları `v` ile `ω` üzerinden tekerlek hedeflerini hesaplar.

```text
sol = (v − ω·L/2) / r
sağ = (v + ω·L/2) / r
```

Düz sürüşte tekerlekler aynı yönde döner. Yerinde sola dönüşte sol teker ters, sağ teker ileri döner. Pozitif yaw yukarıdan bakıldığında saat yönünün tersidir. Yanlamasına öteleme bu mekanik düzenin hareket ekseni değildir. Yarıçap yanlış girilirse hız ve alınan yol ölçeklenir. İz genişliği hatası dönüş hesabını etkiler. SmartDrive'da Xacro ve kontrolcü aynı ölçü dosyasını okur. [Tekerlek geometrisi](../../src/smartdrive_description/config/wheel_geometry.yaml)

## Joint State Broadcaster ve odometri

Joint State Broadcaster iki tekerleğin aynı simülasyondan gelen durumunu `/joint_states` üzerinden yayımlar. Robot State Publisher bu açıları kullanıp RViz'deki tekerlekleri döndürür.

`open_loop: false` ve `position_feedback: true` ile kontrolcü ardışık tekerlek açılarını okur, açı farkını yarıçapla çarpar ve her tekerleğin aldığı yolu bulur. İki yolun ortalaması ileri hareketi, farkının iz genişliğine oranı yaw değişimini verir. Bu artışlar birikerek `/odom` ve `odom → base_link` dönüşümünü oluşturur. Tekerlek ile zemin arasındaki etkileşim odometriyi Gazebo'daki gerçek pozdan ayırabilir. [Sürüş parametreleri](../../src/smartdrive_control/config/drive.yaml)

## Timeout ve frenleme

Her hareket komutu zaman damgası taşır. Gazebo saati son damgadan 0,5 simülasyon saniyesi ilerleyince kontrolcü sıfır hız istemeye başlar. Yavaşlama limiti nedeniyle tekerleklerin durması ek süre alır. Gazebo duraklatıldığında bu sayaç da durur. Tuşu bırakmak klavye yayınını keser. Ctrl+C normal çıkışta sıfır gönderir. Terminal kapanırsa son sıfırın ulaşıp ulaşmadığı kapanış şekline bağlıdır ve komut kesilirse timeout devreye girer. İlk klavye tekrar gecikmesi timeout'u aşarsa tuş basılıyken kısa bir frenleme görülebilir.

## Hız arayüzü ve motor PID

Gazebo hız arayüzü simüle edilen ekleme bir hız hedefi verir. Gerçek motor PID kontrolünde enkoderle ölçülen hız, hedef hızdan çıkarılır. Kontrol döngüsü bu hatadan sürücüye uygulanacak eforu veya PWM değerini hesaplar. Bu milestone'da ölçtüğümüz değerler Gazebo tekerlekleri ve ROS kontrolcüsüne aittir.

## Üç uygulama

1. **Üst hızı ölç.** `drive.yaml` içinde `linear.x.max_velocity` değerini 0,3 yapıp simülasyonu yeniden başlat. Klavyede `w` ile doğrusal isteği yükselt. `ros2 topic echo /drive/cmd_vel_out` ile 0,3 m/s sınırını ve `/odom` ile gerçekleşen hareketi gözle. Deney sonunda değeri 0,5 yap.
2. **Tekerlek yönlerini karşılaştır.** `ros2 topic echo /joint_states` aç. `i` ve `,` ile düz sürüş yap. `name` ile `velocity` dizilerinin sırasını eşleştir. İleri harekette iki pozitif, geride iki negatif hız bekle. `k` ile dur. İstersen `j` ile bir tekerleğin işaretinin değiştiğini gör.
3. **Komut akışını kes.** `/drive/cmd_vel_out` ve `/odom` çıktılarını iki terminalde aç. İleri tuşunu basılı tutup hareket oturduktan sonra tuşu bırak. Son `/cmd_vel` damgasından fren başlangıcına ve tekerlekler durana kadar geçen süreyi kaydet. Ardından aynı deneyi `k` ile tekrarla. `k` ile sıfır komut anında gider ve yavaşlama timeout beklemeden başlar.
