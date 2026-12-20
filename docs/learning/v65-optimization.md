# V6.5 · Analiz ve bakım

[Üretim merkezinin kullanımı](v6-production.md) · [Karşılaştırma sonuçları](results/v65/comparison.json)

## Hızlı deneme

1. Proje kökünde `tools/v6/run.sh` çalıştırın. [Analiz ve bakım ekranını](http://127.0.0.1:3009/production#analiz) açın.
2. **Otomatik sipariş** seçeneğini açın. Sistem duraklatılmışken **30 dk ilerlet** düğmesine iki kez basın. Her basış mevcut kaydı 450 adım ilerletir, gelen siparişleri işler ve sistemi duraklatır.
3. **Enerji önceliği** ve **Kestirimci bakım** seçeneklerini bağımsız olarak değiştirebilirsiniz. İlk kurulumda ikisi de açıktır. Ayar değişiklikleri atanmış rotaları ve devam eden bakımı kesmez.
4. Bir hattın **Bakım başlat** düğmesi simülasyonda 24 saniyelik bakım başlatır. Hat bu sırada yeni görev almaz. Yoldaki parçalar ayrılan tampona teslim edilir. Arıza komutu verilirse onarıma kadar bakım sayacı da bekler.

Eski V6 üretim kayıtları açıldığında siparişler, robotlar ve bantlar kaldığı yerden devam eder. Analiz sayaçları geçiş anından başlar. Vardiya ayarlarını aynı kayıtta değiştirirseniz toplam göstergeler önceki adımları da içerir. Eşit koşullarda karşılaştırma için aşağıdaki deneyi kullanın.

## Ne ölçülüyor?

**Talep.** Beş dakikada bir, önceki iki aralığın sipariş sayısı ve hat başına talep miktarları ile vardiya bilgisi kullanılır. Ridge regresyonu son 144 tamamlanmış aralıktan öğrenir. Altı aralık biriktikten sonra başlayan tahminler, ilgili aralık kapanmadan puanlanmaz. Mavi çubuklar gerçekleşen siparişleri, yeşil çizgi daha önce üretilen tahminleri gösterir. X, Y ve Z tahminleri ürün adedidir. Bir sipariş birden fazla ürün içerebilir. Grafik en son 12 aralığı gösterir. Ortalama mutlak hata tüm puanlanmış aralıklardaki sipariş sayısına aittir.

**Enerji ve görev seçimi.** Öncelik, bekleme süresi, şarj koşulları ve geçiş rezervasyonları korunur. Enerji seçeneği açıkken rota araması bir hareket adımına bekleme adımının yaklaşık üç katı maliyet verir. Uygun adaylar, mevcut batarya modelinde alma, taşıma, bekleme, yükleme ve dönüş için öngörülen Wh değerine göre sıralanır. Eşitlikte kısa rota, ardından yüksek batarya seviyesi tercih edilir. Ayar kapalıyken V6 süre puanı kullanılır. Tüketim robotun görev sırasında harcadığı enerjiyi kapsar. Şarj kayıpları, makineler ve tesis elektriği kapsam dışındadır.

**Hat durumu.** Sanal motor yalnız işlem yaparken aşınır. Son 16 titreşim örneğine doğrusal eğilim uydurulur. En az sekiz örnek ve pozitif eğim varsa 4,5 mm/s senaryo eşiğine kadar tahmini aktif çalışma süresi gösterilir. Süre 48 saniye veya altına geldiğinde ilk işlem boşluğunda, sekiz saniye veya altına indiğinde ise işlem sırasında da bakım başlayabilir. Planlı bakım 24 saniye, eşik aşımının neden olduğu onarım 120 saniye sürer. Süreler ve eşik bu simülasyona özgüdür. Gerçek ekipman verisi kullanılmadı.

**Verimlilik.** Üretim hızı ürün rafına ulaşan adetlerin geçen saate oranıdır. Ürün başına enerji, robot tüketiminin bu adede bölünmesiyle hesaplanır. Aktif işlem oranı, bir hattın işlem yaptığı sürenin analiz süresine oranıdır. Toplam duruş üç hattın bakım ve arıza sürelerini toplar. Aynı anda duran iki hat ayrı sayılır. Ürün rafı nedeniyle bekleme ayrıca gösterilir.

## Tekrarlanabilir deney

```bash
tools/v6/run.sh test
tools/v6/run.sh compare
```

İlk komut Python testlerini ve V6 referans vardiyasını çalıştırır. İkincisi dört ayrı temiz simülasyon kurar, sekiz saatlik talep akışını karşılaştırır ve `build/v65/comparison.json` üretir. Açık panelin SQLite kaydı değişmez. Her koşuda aynı 238 sipariş, sekiz hatalı parça, iki dış kaynaklı duruş ve aynı aşınma modeli kullanılır. V6 referans koşusunda aşınma kapalıdır.

| Ayar | Robot enerjisi | Ortalama sipariş süresi | Aşınma arızası | Bakım | Toplam hat duruşu |
|---|---:|---:|---:|---:|---:|
| Süre önceliği, arızadan sonra onarım | 806,95 Wh | 112,47 sn | 14 | 0 | 33 dk |
| Enerji önceliği, arızadan sonra onarım | 789,25 Wh | 124,47 sn | 14 | 0 | 33 dk |
| Süre önceliği, kestirimci bakım | 806,95 Wh | 107,04 sn | 0 | 15 | 11 dk |
| Enerji önceliği, kestirimci bakım | 789,25 Wh | 119,06 sn | 0 | 15 | 11 dk |

Sipariş süresi, siparişin oluşturulduğu an ile son ürünün rafa çıktığı an arasındaki süredir. Her koşuda sekizinci saatin sonunda 368 ürün üretilmiş, 367 ürün sevk edilmişti. Kalan sevkiyatlar 124 saniye sonra bitti. Enerji ve duruş toplamlarına bu ek süre dahildir. Tahmin hatası ilk sekiz saat içinde puanlanan 90 aralıkta 0,448 sipariş oldu. Önceki aralığı tekrar eden yöntemde hata 0,733 siparişti. Bu sonuçlar yalnız bu sentetik talep ve aşınma senaryosunu temsil eder.

Tarayıcı testi için boş bir deney dosyasıyla `tools/v6/run.sh --port 3014 --db build/v65/web-test.db --interval 0.12` çalıştırın. Playwright bağımlılıkları yüklüyse `mission-control/web` dizininde `node tests/insights_live.mjs 3014` komutunu kullanın.
