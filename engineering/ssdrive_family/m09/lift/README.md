# SSDrive M · K01 · Merkezi kaldırma ve kılavuzlar

**M-04 istasyonuna bu kriko sığmıyor.** Aracın mevcut tabla üstü 225 mm, taşıyıcı altı 250 mm. Alternatif modül, zeminden 220 mm yükseklikte bir şasi arayüzü ve taşıyıcı altında **559 mm** ister. Bu değişiklik istasyonu ve yük ağırlık merkezini 309 mm yükseltir. Eski denge hesabı geçerliliğini kaybeder. İstasyon korunacaksa bu modül elenmeli.

[A3 ölçülü pafta](K01.pdf) · [Alt konum STEP](module.step) · [Hesap](results.json) · [Çakışma kaydı](interference.json)

## M-04 ile karşılaştırma

[Eski parça ölçüleri](../../m04/layout.py) ve [koordinatlar](../../m08/coordinates.csv) esas alındı. Kotlar zemine göre mm cinsinden.

| Kontrol | M-04 | Katalogla karşılaştırma |
|---|---|---|
| Kriko | Sill üstü Z46, tabla altı Z201. Aralık 155 | [ZIMM ZE-10-SN ölçü resmi](https://zimm.com/wp-content/uploads/2024/12/S-Trapezoidal-screw-ZE-series-10kn.pdf#page=1) üzerinden F yüzeyinin üstünde 74 + 16 + 22 = 112, altında 69 + 55 + 5 = 129. Dönme korumalı tipte oturma yüzeyine kadar 241 gerekir. M14 uç için ayrıca 20 ayrılır. Korumasız 221 de sığmaz. |
| Flanş | Ø20 mil, Ø30 geçiş, Ø28 × 78 burç, Ø42 × 6 flanş | [THK LMF20 UU, katalog s. 37–38](https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/388E_LinearBushingSeries.pdf#page=37) gövdesi Ø32 × 42, flanşı Ø54 × 8. Ø43 bölüm dairesinde 4 × Ø5,5 ve Ø9,2 × 5,4 baş yuvası gerekir. Köprü ve kapağın delikleri uyuşmuyor. |
| Kılavuz | Dört adet 126 uzunlukta mil | Bir milde 60 aks aralıklı iki LMF20 için uç payları hariç 42 + 60 + 55 = 157 gerekir. Mevcut tek burcun moment kapasitesi belgelenmemiş. |

[500 kg brüt taşıyıcının](../../family.json) 40 kg darası merkezde, 460 kg yükü [M-04 kaçık yük durumundaki](../../m04/review.py) gibi X80 ve Y40 uzakta kabul edildi. Düz zeminde park hâlinde merkezden kaldırırken moment 460 × 9,80665 × √(0,08² + 0,04²) = 403,5 Nm. Ön boyutlandırma katsayısı 1,5 ile 605,2 Nm. Eşit paylaşan dört milde varsayımsal 60 mm aralıklı çiftin her burcuna 605,2 / (4 × 0,06) = 2.522 N düşer. Katsayısız bile 1.681 N, THK katalog statik yük değeri 1.370 N'yi aşar. Yalnız delikleri büyütmek yeterli olmaz.

## K01 montajı

- **Taban** 640 × 400 × 8, Z220–228. İki adet 110 × 12 × 130 gövde sacı Y±85'te 110 × 190 × 12 plakayı taşır. F yüzeyi Z370. Kriko merkezi X0 Y0. Dört M8 geçişi Ø8,5, X±35 ve Y+66/−46 konumunda. 50 kare boruya 60 kare pencere ayrıldı.
- **Strok** mekanik 65, komut aralığı 5–60. İki uçtaki 5 mm varsayımsal duruş payı test gerektirir. Dönme korumalı boru altı Z231, tabana **3 mm** kalır. ESSET seçeneğinde boru Z179'a iner ve tabanı keser. Harici algılayıcılar ve bağımsız son sınırların yerleşimi açık.
- **Tabla** alt konumda vida omzu Z487, M14 uç Z507, tabla altı Z510. Ø52 × 23 adaptörde uç payı **3 mm**. Tolerans, esneme, diş kavraması ve yanal kuvvet aktarmayan bağlantı doğrulanmalı. Tabla 640 × 400 × 20, kaplama 4. Üst yüzeyi Z534–589, istasyona giriş boşluğu 25, ayakların yerden kalkışı 30.
- **Kılavuzlar** için [HIWIN montaj kılavuzu, §12.3 HGH20CA ve HGR20R tabloları](https://www.hiwin.de/medias/sys_master/hiwinDocumentMedia/h46/h09/14750854610974/HIWIN%20ASSEMBLY%20INSTRUCTIONS%20LINEAR%20GUIDEWAY/HIWIN-ASSEMBLY-INSTRUCTIONS-LINEAR-GUIDEWAY.PDF?attachment=true#page=75) kullanıldı. Dört hareketli rayın sırtı X±210 ve Y±100 konumunda. Her biri 260 uzunlukta, 10 uç mesafeli, 60 adımlı beş M5 × 20 bağlantılı. Delik Ø6, baş yuvası Ø9,5 × 8,5. 16 mm çelik sırtta nominal kavrama 20 − (17,5 − 8,5) = 11 mm. Her dikmede iki sabit araba, her arabada 32 × 36 aralıklı dört M5 × 6 diş. Dikme delikleri ve baş yuvaları detaylandırılacak.
- **Uç payı** iki sınırda da (260 − 55 − 100 − 77,5) / 2 = 13,75 mm. Yağlama nipeli, sıyırıcı ekleri ve tamponlar hariç. Dört paralel ray sıkışmaya duyarlı. Referans yüzeyleri işlenmeli, dikmeler ayarlanabilir bağlanmalı ve strok boyunca sürtünme kuvveti ölçülmeli.
- **Statik kontrol** 100 mm aralıklı iki çift etkinse araba başına 3.026 N, yalnız tek çift etkinse 6.052 N çıkar. Katalog C₀ = 27.760 N ile oranlar 9,17 ve 4,59. C = 17.750 N dinamik yük değeridir. Model ray hizasızlığı, ön yük, frenleme ve eğim etkilerini içermez.

## Tahrik ve yük tutma

Tabla ve kaplama 14,874 kg, raylar 4 × 0,26 × 2,21 kg ve 60 × 16 × 270 çelik sırtlar 7.850 kg/m³ kabulüyle toplam 25,31 kg eder. Eski 20 kg bütçe aşılıyor. Hareketli bütçe geçici olarak 40 kg seçildi. Eksenel tasarım kuvveti 1,5 × (500 + 40) × 9,80665 = **7,94 kN**. [ZIMM ZE-10-S Tr20×4](https://zimm.com/product/10kn-20x4-s-trapezoidal-screw-ze/) için belirtilen 10 kN ile fark 2,06 kN. Kılavuz sürtünmesi, darbeler ve ısıl sınır ayrıca incelenmeli.

N tipi 4:1, giriş turu başına 1 mm. 20 mm/s varsayımında 1.200 dev/dk ve ivmelenme hariç 2,75 s gerekir. Faydalı güç 159 W. 400 W mekanik çıkış ancak bu çalışma noktasında mevcutsa toplam verim en az %39,7 olmalı. Örneğin 3.000 dev/dk anma hızında 2,5:1 ek redüksiyon değerlendirilir. Giriş Ø14 k6, eksen Y32 Z407. STEP'te X70–310 arası Ø90 hacim motor, kaplin, redüktör ve fren için tahmini rezervdir. Tork eğrisi, motor desteği, kablo, gerçek gövde, 10 dakikalık çalışma oranı ve üretici ısıl eğrisiyle seçim açık.

[ZIMM tasarım notları](https://zimm.com/wp-content/uploads/2024/12/Design-advice.pdf#page=2) titreşimde kendinden kilitlemenin sınırlarına dikkat çeker. Enerji kaybında yükü tutacak yay baskılı fren, somun arızasına karşı bağımsız düşme önleyici düzenek ve bakım için mekanik dayama tasarlanmalı. Fren torku ve duruş mesafesi doğrulanana, emniyet düzenekleri yerleştirilene ve yeni ağırlık merkeziyle devrilme, kaynak, bağlantı, burkulma ve yük testleri tamamlanana kadar **imalat ve işletme onayı yok**.

## Tekrar üretme

Bu dizinde WSL, FreeCAD 1.1 Python ve Linux Python 3 + Matplotlib ile çalıştırın.

```bash
"/mnt/c/Program Files/FreeCAD 1.1/bin/python.exe" "$(wslpath -w "$PWD/module.py")"
python3 check.py
```

[Geometri betiği](module.py) 35 basitleştirilmiş katıyı strok 0, 27,5 ve 55 mm noktalarında ikili kesişim hacmiyle sınar. Eşik 0,001 mm³. [Hesap ve çizim betiği](check.py) sonuçları ve K01 paftasını üretir. STEP'te dişler, bağlantı elemanları, toleranslar ve koruyucular modellenmedi. Üç konumun temiz çıkması sürekli hareket, montaj erişimi veya yük altında açıklık garantisi sağlamaz.
