# SSDrive RevF2 · Dört tekerli taşıma robotu

[Stüdyo görünümü](../../docs/learning/figures/revf2/SSDrive.png) · [Fabrikada yakın plan](../../docs/learning/figures/revf2/factory.png) · [FreeCAD](SSDrive_RevF2.FCStd) · [STEP](SSDrive_RevF2.step) · [Blender](SSDrive_RevF2.blend)

## Gövde ve tekerler

SSArm ve SSVision ile aynı metalik kırmızı (`#AA0505`) ve altın (`#FBCA03`) kullanıldı. [Boyut ve renk verileri](../../src/smartdrive_description/config/revf2.json) CAD, ROS ve web modeliyle paylaşılır. Ölçüler milimetredir.

| Özellik | RevF2 |
|---|---|
| Ana gövde, boy × en | 936 × 768 |
| Tampon, boy × en | 966 × 795 |
| Kamera ve LiDAR dahil dış ölçüler | 972 × 795 × 419 |
| Üst tabla, boy × en | 864 × 690 |
| Kaymaz yüzeyin dış ölçüsü | 650 × 654 |
| Teker sayısı ve ölçüsü | 2 ön, 2 arka, her biri Ø160 × 35 |
| Teker merkezi, zeminden | x = ±270, y = ±335, z = 80 |
| Aks aralığı ve iz genişliği | 540 ve 670 |

İlk yuvarlatılmış sürümde tabla 576 × 460 mm idi. Boy ve en %50 arttı. Dış ölçülerin çarpımı 2,25 katına çıktı. Köşe yuvarlatmaları ve LiDAR nedeniyle tablanın tamamı yük yüzeyi olarak kullanılamaz. Gövde yüksekliği ve lastik çapı sabit kaldı.

RevF1 STEP modelinden lastik ve göbek alındı. İki enine taşıyıcıyı iki boyuna profil bağlıyor. Dört tekerin her birinin kendi dönme ekseni var. Sabit yan kapaklar jantları örter. Alt kenar zeminden 39 mm yukarıdadır. Lastik çevresindeki nominal boşluk 12 mm, iç yan boşluk 11,5 mm, jant kapağının dış duvara mesafesi 8,5 mm'dir.

FreeCAD üreticisi 152 katıyı kontrol etti. Statik yerleşimde 0,001 mm³ üzerinde ortak hacim bulunmadı. STEP tekrar açıldı. Dört lastiğin de en alt noktası z = 0. Bu dış geometri ve yerleşim çalışmasında motor, redüktör, kapak bağlantıları ve üretim toleransları kesinleşmedi. Yük altında sehim, yorulma, devrilme ve taşıma kapasitesi fiziksel olarak doğrulanmadı.

## Gazebo deneyi

[Ölçüm kaydı](../../docs/learning/results/revf2/drive.json) yüksüz simülasyondan alındı. Gövde için 48 kg ve teker başına 1,2 kg kabul edildi. Gövde ataleti 936 × 768 × 300 mm homojen kutu yaklaşımına dayanıyor. Gövde kütle merkezi aksların ortasından 25 mm geride varsayıldı. Dört sabit tekerin dönüşte yana kaymasına izin veren Gazebo WheelSlip parametresi 3,0 seçildi. Kütle ve lastik parametreleri fiziksel ölçüm bekliyor.

Başlangıçta A rafı tamponun 257 mm önündedir. Test, açık koridora 750 mm geri çıkarak başlar. Sonraki 500 mm ileri hareket 500,22 mm ölçüldü. Geri dönüşte başlangıca uzaklık 0,25 mm, 1,332 radyanlık dönüşte merkez kayması 5,18 mm oldu. Dört tekerde zemin teması ve doğru dönme yönü gözlendi. Son konum kestirim hatası 6,19 mm idi.

ROS 2 Jazzy ortamında depo kökünden çalıştırın.

```bash
colcon build --symlink-install --packages-up-to smartdrive_navigation
source install/setup.bash
bash tools/revf1/run_drive_check.sh build/revf2/drive revf2
ros2 launch smartdrive_description display.launch.py robot_variant:=revf2
```

V8 tarayıcı ve Isaac Sim gösterimleri kinematiktir. Ayrı V1 Isaac Sim, STM32 ve V2 mobil kol profilleri RevF1'i kullanmaya devam eder. V8 için `tools/v8/run.sh` çalıştırıp [SSDrive yakın planı](http://127.0.0.1:3018/hall#ssdrive) açın.

## Model dosyalarını yenileme

WSL, Windows FreeCAD 1.1 ve Blender 5.3 ile depo kökünde `engineering/revf2/regenerate.sh` çalıştırın. Betik RevF2 CAD, OBJ, GLB, Blender, USD ve stüdyo görselini yeniden yazar. RevF1 STEP dosyasını yalnızca okur. Web modeli için `python3 tools/revf1/prepare_dashboard.py --check` çalıştırabilirsiniz.

## P01 · Ortak istasyon deneyi

`cell.json` üç bağımsız çalışma alanındaki ortak ölçü kaydıdır. `cell.py` RevF2 tanımından iz ve yarıçapı okur. İki taraftaki teker açılarından S–A hareketini yeniden hesaplar. Gövde ölçüleri, görev kimliği, istasyon, 80 g yük, teker örnekleri veya son park konumu geçersizse devir yapılmaz. Fiziksel sürücüye komut göndermez.

`cd ../SSVision && bash tools/run.sh line` komutu SSDrive kökünden ortak ROS 2 deneyi için çalıştırılabilir. Taşımada 7,60 m yüklü yol izlendi. SSArm tarafında parçanın kayması ve yerleştirme konumu simüle edildi. İki SSVision aynı parçayı sırayla inceledi. Parçanın C istasyonuna geçişi veri olarak temsil edildi. Arayüz yalnızca sanal deney içindir.

SLAM üst menzili `revf_sensors.xacro` ile aynı 10 m sınırını kullanır. Değişiklik sonrası `python3 -m pytest -q tests/navigation` ile sınır ve taşıma testleri çalıştırılabilir. Xacro bileşenleri değiştiğinde eski `build/v2/install` kopyasını kullanmadan önce `tools/v2/run.sh` derlemesini güncelle.
