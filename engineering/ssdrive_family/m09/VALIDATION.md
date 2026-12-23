# SSDrive M-09 · Mekanik ve Gazebo doğrulaması

23 Aralık 2026 · **Düz zemin geçti. Eğim, dönüş ve eksantrik yük sınırı açık.**

Bu deneyde M-09 kendi 559 mm istasyonuyla eşleştirildi. SSArm’ın kasa bıraktığı 350,2 mm Rev F2 tablası ayrı bir araçtır. M-09 için eski sürüş sonuçları aktarılmadı.

## Montaj ve yük hesabı

- FreeCAD 1.1 ile 0–55 mm strok boyunca 15 konumda 114’er katı kontrol edildi. Geçersiz katı ve 0,001 mm³ üzerinde kesişim bulunmadı. Tabla 534 mm’den başlıyor. 24,9 mm stroktaki 0,1 mm açıklık 25 mm’de kapanıyor, dokuz kayıttan yedisi temas ediyor. Tam strokta nominal ayak açıklığı 30 mm. Bu tarama ara konumlar için sürekli bir çarpışma kanıtı sağlamaz.
- 520 mm geçitte 15 mm merkez hatasıyla 2° için tek yanda 2,338 mm, 3° için −6,383 mm kalıyor. Esneme, zemin ve imalat sapmaları bu hesaba dahil edilmedi.
- Toplam 720 kg, bunun 180 kg’ı sabit, 40 kg’ı hareketli, 40 kg’ı taşıyıcı ve 460 kg’ı içerik. Aşağıdaki kaçıklıklar yalnız içeriğin merkezine ait. 567 ayrı durumda eşit düşey rijitlik varsayımıyla kuvvet ve moment dengesi ikinci bir matris çözümüyle karşılaştırıldı. Her eksendeki işaretler, −5/0/+5° eğimler ve ±0,35 ile ±0,10 m/s² ivmeler ve sıfırları tarandı.

| X/Y kaçıklık büyüklüğü (mm) | Analitik en yüksek ×1,5 (N) | Gazebo +5° örneği ×1,5 (N) | 4.100 N üstünde süre (s) |
|---|---:|---:|---:|
| 0 / 0 | 3.533 | 3.701 | 0 |
| 30 / 15 | 3.838 | 4.005 | 0 |
| 40 / 20 | 3.940 | 4.106 | 0,457 |
| 80 / 40 | 4.348 | 4.511 | 13,569 |

Analitik taramada X/Y = 2 doğrusu üzerinde pay yaklaşık 55,67/27,84 mm’de sıfıra iniyor. Gazebo sütunu yalnız belirtilen çıkış örneğindeki negatif X ve Y yönlerini gösteriyor. Tekerdeki tahmini düşey kuvvet, eklemden aktarılan düşey kuvvete 5,5 kg tekerin zemine dik ağırlığı eklenerek hesaplandı. 1,5 katsayısı iki sütuna da uygulandı. [Projede kullanılan 4.100 N radyal referans](README.md) ile bu gösterge yalnız ön eleme için karşılaştırılabilir. Rulman yükü, ömrü ve tekerin gerçek kuvvet bileşenleri ayrıca doğrulanmalı. 30/15 mm yalnız yeni deney adayı.

## Gazebo Harmonic

Serbest taşıyıcı ve dört şaşırtmalı Ø200 × 60 mm teker ile 1 ms adımda 12 koşu ikişer kez yürütüldü. İkinci turda her koşunun kararları aynı çıktı. Kuvvet kontrollü deney yazılımı M-02’den kullanıldı. M-09 kütleleri, teker konumları, kaldırma kotları ve tahrik sınırı yeni sahnede tanımlandı. SDF içindeki m02 adı, mevcut deney yazılımının model tanımlayıcısıdır.

| Koşul | Son bırakma konumu hatası | Yön değişimi | Karar |
|---|---:|---:|---|
| Düz 6 m, merkez ve 80/40 mm | 0,013 mm | 0° | İki koşu geçti |
| +5° çıkış, dört konum | 13,138 mm geride | ≈0° | 10 mm aşıldı |
| −5° iniş, iki konum | 13,112 mm ileride | ≈0° | 10 mm aşıldı |
| Sol, 0,25 m/s | 4,709 m | 35,34° | Hedef +137,51° |
| Sağ, 80/40 mm | 4,726 m | −35,13° | Hedef −137,51° |
| Sol, 0,125 m/s | 4,891 m | 31,11° | Yavaşlatma yetersiz |
| Sol, yanal kayma katsayısı 3’ten 12’ye | 1,454 m | 109,06° | Modele duyarlı |

- Dönüşte 2,5 m yarıçaplı 6 m yay, 250 mm konum ve 1° yön sınırı, düzde 10 mm konum sınırı kullanıldı. Tüm koşul kayıtlarında taşıyıcının kalkması, inişi, yük aktarımı, hız, tahrik momenti ve teker yükü ayrı hesaplandı. Sürüşte en az 27,54 mm ayak açıklığı kaldı. Taşıyıcıyla araç arasındaki yatay fark 0,041 mm altında kaldı. Düz zeminde 0,5 m/s komutundan normal yavaşlama başlangıcıyla indirme arasındaki yol 0,508 m. Acil fren modeli yok.
- Araç gövdesi basitleştirildi. Eğim yerçekimi vektörüyle verildi, sürtünme 0,6, yuvarlanma katsayısı 0,02. Kontrol eğimi biliyor. Dönüşte yanal kayma parametresi ölçülmedi. Gazebo’daki teker dönme ataleti 0,02589 kg·m². Analitik tahrik hesabındaki yansıtılmış motor ve redüktör ataletleri sürüş deneyine eklenmedi. Kaldırma için eşdeğer doğrusal kuvvet kullanıldı. Motor sıcaklığı, mekanik fren, K01 iç kuvvetleri ve yapısal dayanım açık.
- Sonraki öncelik sırasıyla teker yük paylaşımı ve yanal kaymanın ölçümle karşılaştırılması, dönüş denetimi ve eğimde son konum geri beslemesi. Aynı test seti yeni parametrelerle tekrar edilmeli.

## Yeniden yürütme

Proje kökünde ROS 2 Jazzy, Gazebo Sim 8, FreeCAD 1.1 ve mevcut Python ortamı kullanılır. İlk komut grubu dinamik deneyleri ve JSON’u yeniden üretir. Yalnız kayıtları değerlendirmek için Python komutu yeterli.

```bash
source /opt/ros/jazzy/setup.bash
bash engineering/ssdrive_family/m09/run_validation.sh
python3 -m engineering.ssdrive_family.m09.validation --report-only
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/engineering/ssdrive_family/m09/stroke_check.py")"
python3 -m pytest -q tests/engineering/test_m09_validation.py
```

[15 CAD konumu](stroke-results.json) · [Hesap ve koşu sonuçları](validation-results.json) · [Gazebo modeli](validation.py) · Ham kayıtlar `build/ssdrive_family/m09_validation/<koşu>/` altında. `failed` alanı sağlanmayan ölçütleri gösterir. Programın çalışması ve regresyon testlerinin geçmesi, tüm senaryoların ölçütleri sağladığı anlamına gelmez.
