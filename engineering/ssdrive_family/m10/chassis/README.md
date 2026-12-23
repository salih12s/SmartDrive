# SSDrive M-10 · Direksiyon, engebeli zemin ve doğrudan kasa taşıma

23 Aralık 2026 · [M-10 ana çalışması](../README.md) sonrasında yapılan ön tasarım deneyleri. Fiziksel ölçüm yapılmadı. 720 kg tam yük modeli ile 235 kg kasa modeli farklı görevleri temsil ediyor.

## 15 kg kasayla düz hareket

[534 mm STEP](M10_tray_534.step) · [589 mm STEP](M10_tray_589.step) · [Gazebo sonuçları](departure.json)

220 kg araç bütçesi korundu. Dört ayaklı taşıyıcı kaldırıldı. Çıplak tabla alt konumda, 534 mm kotunda. 600 × 400 × 320 mm kasanın 578 × 344 mm alt gövdesi 622 × 382 mm yüzeye serbest oturuyor. Dört sökülebilir dayama 20 mm yüksekliğinde, nominal yan boşluk 4 mm. Redüktör ve dayama kütleleri ayrıca dağıtılmadı. Gövde ve kasa ataletleri yaklaşık. SDF içindeki rack adı önceki kayıt kanalını koruyor.

Gazebo Sim 8, 1 ms adım, 7 s. Düz zeminde 1,5 m hedef, 0,4 m/s ve 0,32 m/s². Hareket sırasında başlangıca göre kayma ile araç merkezine göre mutlak hata ayrı ayrı en fazla 5 mm olmalı. Ek kontroller araç son hatası <10 mm, son hız <0,01 m/s ve en alt kasa köşesi >533 mm. Bunlar deney ölçütleri.

| Başlangıç | Sürtünme katsayısı | Dayama | En büyük kayma | En büyük mutlak hata | Sonuç |
|---|---:|---|---:|---:|---|
| Merkez | 0,60 | Yok | 0,005 mm | 0,005 mm | Tamam |
| Merkez | 0,02 | Yok | 157,665 mm | 157,665 mm | Sınır aşıldı |
| Merkez | 0,02 | Var | 4,022 mm | 4,022 mm | Tamam |
| +3 mm yanal, +100 mm ağırlık merkezi | 0,02 | Var | 4,022 mm | 5,027 mm | Sınır aşıldı |
| −3 mm yanal, −100 mm ağırlık merkezi | 0,02 | Var | 4,022 mm | 5,009 mm | Sınır aşıldı |

Sekiz koşunun beşi tüm ölçütleri karşıladı. İki küçük aşım, temas modelinin belirsizliği yanında çok küçük. Dayamaların esnemesi ve darbe yükleri ayrıca ölçülmeli. SSArm, merkez koşusunun 1–7 s arasındaki X konumunu tek yönde kullanıyor. MuJoCo ayrıca anlık tabla kuvvetine bakıyor. Düşük sürtünmeli iki aktarım, dayama temasından önce bu kontrolde kesildi. Ayrı incelemede dayamalarla kayma yaklaşık 4 mm bulundu. Gerçek sürtünme, kuvvet sinyali ve konum belirsizliği ölçülmeden geçiş onayı verilemez.

## İki direksiyon mafsalı

[14 sürüşün momentleri](steering.json) · [12 CAD konumu](geometry.json)

Ön ve arka eksenlerin ayrı zaman serilerinde en yüksek anlık moment 60,953 Nm, en büyük etkin değer 53,361 Nm. 1,5 ile çarpınca 91,43 ve 80,04 Nm. 90 Nm deney sınırına göre tepe payı −1,43 Nm. En yüksek değer left_rigid ön aksında 28,337 s’de. 100 oran ve varsayılan %75 verimle giriş momenti 1,219 Nm, en yüksek giriş hızı 189,34 dev/dk. Uç değerler aynı anda olmak zorunda değil.

| 2UH adayı | Dış çap × B | Anma | Tekrarlı tepe | 115 mm genişliğe sığma |
|---|---:|---:|---:|---|
| CSG-25-100 | 107 × 52 mm | 87 Nm | 204 Nm | Her yanda 4 mm kalıyor |
| CSG-32-100 | 138 × 62 mm | 178 Nm | 433 Nm | 23 mm ek genişlik gerekiyor |

[Harmonic Drive CSG/CSF, s. 126–129](https://www.harmonicdrive.net/_hd/content/documents/CSG-CSF_GearUnits.pdf) anma momentini 2.000 dev/dk giriş için veriyor. Küçük adayın anması hesaplanan tepenin altında, tekrarlı tepe değeri üzerinde. Isıl görev çevrimi, ömür, kalkış verimi, bağlantı ve rulman yükü kontrol edilmedi. İki redüktör zarfı ve üstte Ø90 × 120 mm motor hacmi, 0/55 mm strok ve 0/±10,89° açı kombinasyonlarında tarandı. Her birinde 117 katı. Hacimsel çakışma saptanmadı. Dışa aktarılan iki model geniş seçeneği gösteriyor.

## Tek teker altında 80 mm uzunluğunda tümsek

[48 koşu ve üç zaman adımı](suspension.json) · Düşey öteleme ile iki eğilme açısını içeren doğrusal model. 220 kg araç, 40 kg taşıyıcı, 460 kg yük. 5° çıkış, ileri ivme 0,35 m/s² ve yanal ivme 0,1 m/s². Ağırlık merkezi yüksekliği 0,787 m. Bir arka tekerde 1 veya 2 mm yükselip inen kosinüs profili. Rijitlikler 100, 200, 400 N/mm, örnek sönüm oranı 0,30. İdeal çapraz bağlantı yalnız gövdede net kuvvet ve moment üretmeyen köşegen yük farkının rijitliğini 40 N/mm’ye indiriyor.

| Ağırlık merkezi kaçıklığı | Hız | Bağımsız 200 N/mm | Çapraz bağlantılı | 4.100 N karşılaştırması |
|---|---:|---:|---:|---|
| 40/20 mm | 0,25 m/s | 4.080 N | 4.002 N | İki değer de altında |
| 40/20 mm | 0,50 m/s | 4.261 N | 4.155 N | İki değer de üstünde |

Tablo 2 mm tümsekte en büyük teker tepkisinin 1,5 katını gösteriyor. Merkezde ve 80/40 mm kaçıklıkta aynı bağlantı 0,50 m/s hızda sırasıyla 3.760 ve 4.551 N verdi. 40/20 mm bağımsız düzende 1, 0,5 ve 0,25 ms çözüm adımları 4.261,425 / 4.261,457 / 4.261,459 N. Eski 4.100 N yalnız karşılaştırma değeri. Yeni göbek kapasitesi, gerçek ataletler, yaysız kütle, lastik esnekliği ve bağlantı geometrisi henüz doğrulanmadı. Hız önerisi için teker tartımı ve zemin profili gerekiyor.

## Yeniden üretim

M-10 ana koşularının steering.csv dosyaları ve gazebo.json gerekir. Ara sonuçlar build/ssdrive_family/m10_chassis altında.

```bash
cd ~/smartdrive_ws
source /opt/ros/jazzy/setup.bash
python3 -m engineering.ssdrive_family.m10.chassis.steering
python3 -m engineering.ssdrive_family.m10.chassis.suspension
bash engineering/ssdrive_family/m10/chassis/run.sh
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/engineering/ssdrive_family/m10/chassis/cad.py")"
python3 -m pytest -q tests/engineering/test_m10_chassis.py
```
