# SmartDrive V3.0 · Fabrika vardiyası

Tek robot bir oturum boyunca aynı 80 gramlık küpü A, B ve C arasında taşır. D şarj noktasıdır. Her iki simülatörde de dünya yalnızca yeni bir oturum başlatıldığında sıfırlanır. Oturum başında küp A'da, robot D'dedir. Bu çalışma simülasyonla sınırlıdır.

![Gazebo vardiyası sırasında Mission Control](figures/v3/gazebo.png)

## V2.6–V3.0 kapsamı

| Sürüm | Davranış | Kontrol |
|---|---|---|
| V2.6 | Mission Control görevleri oluşturulma sırasıyla işler. Kaynak, son teslimatın hedefidir. | API yanlış kaynak için 409 döndürür. Bir görev iptal edilir veya başarısız olursa ona bağlı görevler de iptal edilir. |
| V2.7 | Robot, yük almadan önce enerjisini kontrol eder. Rezervin altında D'ye döner. | Şarj yalnızca D'de ve boşken başlayabilir. |
| V2.8 | Forklift ve yaya geçişi sırasında robot bekleyebilir veya yeniden rota hesaplayabilir. | Gazebo lidar ve Nav2 kullanır. Isaac senaryosunda 10 cm ızgara üzerinde A* çalışır. |
| V2.9 | Geçici veri kaybı hareketi durdurur. Kalıcı arıza, kayıp yük veya hatalı bırakma görevi sonlandırır. | Isaac Sim dayanıklılık testinde 10, 40 ve 80. görevlerin hareket öncesinde trafik verisi 0,65 saniye kesilir. |
| V3.0 | Isaac Sim ve Gazebo için ayrı Mission Control profilleri vardır. | Isaac Sim'de 100 görevlik bağımsız koşu ve olay kaydı denetimi yapılır. |

## Kurulum ve çalıştırma

Depo kökünde Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic ve Docker Compose kullanılır. [V2 kurulumunu](v2-manipulation.md) tamamla. Ortak Python modüllerini ve Gazebo uygulamasını derlemek için bir kez `bash tools/v2/run.sh --factory` çalıştır. Bu komut ayrıca V2.5 fabrika turunu çalıştırır.

Isaac için WSL üzerinden Windows PowerShell ve Windows tarafında NVIDIA Isaac Sim 6.2 gerekir. Varsayılan kurulum dizini Windows masaüstündeki `isaac-sim-standalone-6.2.0-windows-x86_64` klasörüdür. Farklı kurulumlar için `tools/v3/isaac.ps1` içindeki `IsaacHome` parametresini ayarla.

İlk terminalde bir profil seç ve servisleri başlat.

```bash
bash tools/run_acceptance.sh gazebo-v3 services
bash tools/run_acceptance.sh gazebo-v3 gateway
```

Isaac Sim için her iki komutta da `isaac-v3` kullan. Her profilin PostgreSQL verisi ayrıdır. Terminalde `Factory online` yazdıktan sonra [Gazebo panelini](http://127.0.0.1:3007) veya [Isaac panelini](http://127.0.0.1:3008) aç. İlgili `build/acceptance/profiles/<profil>/.env` dosyasındaki `MISSION_OPERATOR_KEY` ile bağlan. Anahtarı depoya ekleme.

1. Hedef olarak B'yi seçip bir görev oluştur. Sonraki görevde kaynak otomatik olarak B olur.
2. Hedef C olacak şekilde ikinci görevi kuyruğa ekle. Robotu etkinleştir.
3. Haritada turuncu küpü, sarı forklifti ve pembe yayayı izle. Durum satırı batarya düzeyini, tamamlanan görevleri ve yeniden planlamaları gösterir.
4. Kuyruk boşaldığında robotu devre dışı bırak. Gateway'i Ctrl+C ile kapat. `bash tools/run_acceptance.sh gazebo-v3 stop` ile seçtiğin profilin servislerini durdur.

Bağlantı kesilirse API, son haberleşmeden altı saniye sonra yapılan ilk kontrolde robotu çevrimdışı işaretler. Aktif görevin başarısız olması veya aktif taşımanın operatör tarafından iptal edilmesi halinde yeni simülasyon oturumu başlat. Yeniden başlatmadan önce panelde bekleyen görevleri gözden geçir ve iptal et. Sistem otomatik olarak yeniden etkinleşmez.

### Canlı kabul testi

Yeni, boş, çevrimiçi ve henüz etkinleştirilmemiş bir oturumda ikinci terminalden çalıştır. Bu test gerçek simülasyon görevleri oluşturur. İlk iki işte yanlış kaynak ve zincirleme iptal kontrolü yapılır. Ardından iki teslimat tamamlanır ve robot devre dışı bırakılır.

```bash
python3 tools/v3/accept.py gazebo-v3 2
```

Aynı test `isaac-v3` ile de çalışır. İsteğe bağlı `--check-disarm` seçeneği ek bir görevi yük alma sırasında durdurur, ona bağlı görevin iptalini doğrular ve oturumu sonlandırmayı gerektirir. Tarayıcı üzerinden bir görev daha çalıştırmak için web bağımlılıklarını ve Edge'i kurup `mission-control/web` dizininden `node tests/factory_live.mjs gazebo-v3` çalıştır. WSL'de Windows Node kurulumunu kullanıyorsan `node.exe` çağır. Oturum dosyaları `build/v3/<oturum kimliği>/` altında tutulur.

### Bağımsız dayanıklılık testi

Aşağıdaki komutlar Mission Control gerektirmez. Yeni bir çıktı dizini seç. Aynı PhysX sahnesinde A → B → C → A döngüsünü 100 teslimata kadar sürdürür. Ardından robot D'ye döner ve şarj olur.

```bash
bash tools/v3/isaac.sh build/v3/shift-100 --jobs 100
python3 tools/v3/verify.py build/v3/shift-100
```

Depodaki kaydı simülatör olmadan yeniden denetlemek için aşağıdaki komutları kullan.

```bash
python3 tools/v3/verify.py docs/learning/results/v3
python3 -m pytest -q mission-control/tests/test_factory_gateway.py
```

Denetleyici her teslimatın iki benzersiz komutunu, görev kimliğini, istasyon sırasını, en az 100 mm kaldırmayı, en az 2,9 m yüklü yolculuğu ve en çok 10 mm bırakma hatasını kontrol eder. Ayrıca sensör kesintisi sırasındaki duruşları, farklı rota kullanımını, şarj kayıtlarını, toplam süreyi ve D'ye dönüşü denetler.

## Modelin sınırları

- Gazebo'da RevF1 tekerleklerle hareket eder. Robot, zemin işaretleri ve RGB-D ölçümleriyle konum doğrular. MoveIt 2 kol yolunu kontrol eder. Küp iki parmak arasındaki sürtünmeyle taşınır. Nav2 planlama hatasında en fazla iki ek deneme vardır.
- Isaac Sim'de hareketler 20 Hz'de kinematik şasi ve Kartezyen tutucuyla uygulanır. Vakumlu tutucu bir PhysX sabit eklemi kullanır. Küp serbest bırakıldığında dinamik bir rijit cisimdir. Konum doğrudan sahneden okunur. Bu düzenek RevF1 kolunun, tekerlek dinamiğinin veya görüntü algısının doğruluğunu ölçmez.
- Yaya ve forklift önceden tanımlı hareketler yapan çarpışma kutularıdır. Isaac Sim'de trafik akışı 0,8 saniyelik öngörü sağlar. 250 ms'den eski veriyle ilerlenmez. Beş deneme sonunda veri hâlâ yoksa görev durur. Açıklık ölçümü, şasinin 0,43 m yarıçaplı çevre çemberi ile modellenmiş engeller arasındadır.
- Batarya 48 Wh, başlangıç doluluğu %20, rezerv 12 Wh ve şarj gücü 180 W kabul edilir. Güç modeli watt cinsinden `38 + 245 × |v| + 24 × |ω| + 85 × kol_aktif` kullanır. Şarj süresi operasyon saatine eklenir. Park halindeki fizik simülasyonu şarj boyunca ilerletilmez. Katsayılar gerçek batarya ölçümüne dayanmaz.

## Ölçümler

[Gazebo kayıt özeti](results/v3/gazebo.json) aynı dünyadaki üç teslimatı kapsar. İlk iki görev API'den, üçüncüsü tarayıcıdan oluşturuldu. Toplam 196,72 saniyelik simülasyonda 9.836 örnek toplandı. İzlenen engel ve sehpa temas sayaçları sıfır kaldı.

| Teslimat | Yüklü yol | En düşük kaldırma | Bırakma hatası |
|---|---:|---:|---:|
| A → B | 5,976 m | 111,385 mm | 1,756 mm |
| B → C | 4,102 m | 111,381 mm | 2,393 mm |
| C → A | 5,063 m | 111,384 mm | 1,492 mm |

Güncellenen kayıt okuyucusuyla ikinci Gazebo oturumunda iki görev daha tamamlandı. B ve C için bırakma hataları sırasıyla 0,503 mm ve 1,404 mm oldu. Ardından ayrı bir durdurma testinde operatör robotu yük alma aşamasında devre dışı bıraktı. API aktif işi `FAILED`, ona bağlı işi `CANCELLED` olarak işaretledi ve kuyruk boşaldı.

### Isaac Sim 6.2 · 100 teslimat

Tek bir PhysX sahnesinde 100 yük alma ve 100 bırakma kaydedildi. Robot 100. teslimattan sonra D'ye döndü ve şarj oldu. [Ham olaylar](results/v3/events.jsonl), [simülatör özeti](results/v3/summary.json) ve [denetim sonucu](results/v3/audit.json) birlikte saklanır. Bu koşuda görevleri doğrudan simülatörün vardiya döngüsü verdi. Mission Control entegrasyonu ayrı canlı testlerle ölçülür.

| Ölçüm | Sonuç |
|---|---:|
| Tamamlanan görev | 100 / 100 |
| Yüklü mesafe | 455,735 m |
| Yeniden planlama | 37 işlem, 36 rota değişikliği |
| Veri kesintisinden sonra devam | 3 / 3 |
| Şarj | Başlangıç ve bitiş dahil 5 |
| En küçük modellenmiş şasi açıklığı | 33,17 mm |
| Fizik süresi | 83.570 adım, 4.178,5 saniye |
| Şarj dahil operasyon süresi | 7.403,25 saniye, yaklaşık 2 saat 3 dakika |

Bırakma hatası bu ideal konum kontrollü vakum modelinde 0,002 mm altında kaldı. Bu değer gerçek robot hassasiyetini temsil etmez. Uzun koşudaki 100 görev, farklı fabrika düzenleri veya rastgele arızalar için bir güvenilirlik istatistiği sağlamaz.

### Mission Control ve Isaac Sim

[Ayrı canlı oturum](results/v3/isaac-live.json) A → B ve B → C görevlerini API üzerinden, C → A görevini Edge ve Playwright üzerinden tamamladı. Üç görevin de son durumu `COMPLETED` oldu. Robot devre dışı bırakıldı ve sıradaki kaynak A olarak doğrulandı. Gazebo'daki ilk tarayıcı denemesinin süreci son kontrol öncesi kapandığı için o teslimatın sonucunu API ve fizik kaydından doğruladık.

![Isaac Sim'de C'den A'ya taşıma sırasında Mission Control](figures/v3/isaac.png)
