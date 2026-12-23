# SSDrive M-10 · Karşı yönlü iki aks

23 Aralık 2026 · Mekanik ön tasarım ve Gazebo Sim 8

**Dönüş kontrolü iyileşti.** 12 ortak koşu M-09’daki rota, yük ve bırakma eşiklerini sağladı. İki ek koşuda da rota izlendi. Direksiyon tahriki, mekanik dayanım, engebeli zemin ve istasyona giriş için açık noktalar aşağıda.

[Düz montaj STEP](SSDrive_M10.step) · [Dönüş STEP](SSDrive_M10_turn.step) · [Düz FreeCAD](SSDrive_M10.FCStd) · [Dönüş FreeCAD](SSDrive_M10_turn.FCStd)

## Değişiklik

- Ön ve arka kirişler 800 mm aralıklı iki düşey eksende ters yönlere dönüyor. Teker merkezleri düz konumda X = ±400, Y = ±190 mm. Tekerler Ø200 × 60 mm. K01, 534–589 mm tabla ve 559 mm istasyon korundu. 2,5 m yarıçapta nominal açı arctan(0,400/2,5) = 9,09°. Fizik modelindeki sınır ±0,19 rad.
- İki aksın her birine düşey pim, itme halkası, kiriş, göbekler ve direksiyon tahriki için hacim ayrıldı. Eski motorlar yeni göbeklere yerleştirilmedi. Göbek tahriki için ayrılan silindir Ø118 × 104 mm. Güç, redüktör, bağlantı, fren ve kablo güzergâhı bu hacme göre yeniden seçilmeli.
- FreeCAD taramasında 0°, ±5°, ±9,09°, ±10,89° ve her birinde 0/25/55 mm strok kontrol edildi. 122 katılı 21 montajda 0,001 mm³ üzerinde kesişim görülmedi. Ortalanmış taşıyıcıyla en küçük lastik–ayak mesafesi 27,76 mm. Tarama sürekli hareket ve toleransları kapsamıyor.
- Düz girişte 1.098 × 450 mm dış dikdörtgenin 520 mm geçitte 15 mm merkez hatasıyla 2° payı 0,98 mm’ye düştü. 3°’de −8,42 mm. Araç uzadığı için giriş toleransı M-09’dan daha dar. Gazebo koşuları taşıyıcının altından başlıyor, giriş ve çıkış manevraları açık.

## Deney ve sonuç

M-09’un taşıyıcısı, K01 eşdeğer kaldırma kuvveti, 460 kg içerik, 40 kg taşıyıcı ve 220 kg araç bütçesi korundu. 180 kg sabit bütçede her kiriş 15 kg, her teker 5,5 kg kabul edildi. Gövde ataleti yaklaşık kutu, ağırlık merkezi önceki düşey bütçeye ayarlı. Direksiyon mafsalı ve tekerler kuvvet/momentle sürülüyor. Ön ve arka hedefler ters işaretli. Geri besleme konum ve yön hatasına dayanıyor. İvme ileri beslemesi ve iki yandaki teker momenti farkı sürüşü düzeltiyor. Eğim ve durum ölçümleri ideal. Yanal kayma katsayıları 3, 12 ve ek duyarlılık koşusunda 0.

| 6 m hedefte son bırakma hatası | M-09 | M-10 |
|---|---:|---:|
| Düz | 0,013 mm | 0,001 mm altında |
| +5° çıkış, 80/40 mm | 13,138 mm | 0,261 mm altında |
| −5° iniş, 80/40 mm | 13,112 mm | 0,262 mm altında |
| Sol yay | 4.709 mm | 53,64 mm |
| Sağ yay, 80/40 mm | 4.726 mm | 52,70 mm |
| Sol, yanal kayma katsayısı 12 | 1.454 mm | 155,31 mm |

Düzde 10 mm, dönüşte 250 mm ve yön için 1° eşikleri kullanıldı. En büyük yön hatası 0,137° altında. Karşılaştırma iki tam sistem arasındadır. Kazancı yalnız mekanik değişime atfetmek mümkün değil. Gerçek algılayıcı ve sürücü gecikmeleri modellenmedi.

## Boyutlandırma kararı

- 14 koşuda en yüksek sürüş momenti 25,30 Nm, direksiyon momenti 60,95 Nm. Son değer ek sıfır yanal kayma katsayılı koşuda görüldü. 1,5 katsayısıyla 91,43 Nm, deneydeki 90 Nm sınırını aşıyor. Simülasyonun doygunluğa girmemesi tasarım payını karşılamaya yetmiyor. JSON içindeki failed sürüş eşiklerini, steer_margin_Nm ayrı boyutlandırma payını gösteriyor.
- 567 düz sürüş yük durumunda en yüksek 1,5 katsayılı düşey tepki 4.081,73 N. Gazebo’da en yüksek karşılığı 3.991,91 N. 4.100 N değeri M-09 karşılaştırma referansı. Yeni göbeğin katalog kapasitesi belirlenmedi.
- Dört eşit yayla küçük sehim yaklaşımında, tek köşede 1 mm kot artışı ve 200 N/mm örnek rijitlik 80/40 mm kaçıklıkta 4.156,73 N veriyor. 40/20 mm için aynı değer 3.810,82 N. 2 mm ve 400 N/mm örneğinde 40/20 mm için 4.035,82 N. Lastik rijitliği, yük dengeleme ve süspansiyon ihtiyacı teker tartımı ve zemin ölçümüne bağlı. 40/20 mm sonraki doğrulama adayıdır.
- M-10 ile Rev E kasa aktarımı denenmedi. Rev E, Rev F2’nin 350,2 mm tablasını kullanır.

## Tekrar

Proje kökünden aşağıdaki komutlar model ve sonuçları üretir. Son değerlendirme için yalnız `python3 -m engineering.ssdrive_family.m10.validation --report-only` çalıştırılabilir.

```bash
source /opt/ros/jazzy/setup.bash
python3 -m engineering.ssdrive_family.m10.loads
bash engineering/ssdrive_family/m10/run.sh
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/engineering/ssdrive_family/m10/assembly.py")"
python3 -m pytest -q tests/engineering/test_m10.py
```

[Hesap](loads.json) · [FreeCAD](assembly.json) · [Gazebo](gazebo.json) · Ham kayıtlar `build/ssdrive_family/m10_validation/<koşu>/` dizininde.
