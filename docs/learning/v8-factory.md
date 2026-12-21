# V8 · Üç boyutlu fabrika

V8, PLC lisansı veya fiziksel robot gerektirmeyen bir üretim simülasyonu. V7 atlandı. Aynı salonu altı SSDrive RevF2, iki forklift ve iki çalışan paylaşıyor. Üç hat hammadde alıp ürün sevk ediyor. Tarayıcıdan bir sipariş verdiğinde görev dağıtıcısı uygun robotu, yolu ve kalkış anını seçiyor.

![Altı robotun çalıştığı salon ve Y hattına verilen görev](figures/revf2/console.png)

[SSDrive yakın plan](figures/revf2/factory.png) görünümünde ön ve arka teker kapaklarını ve yük tablasını inceleyebilirsin. [Ölçüler ve Gazebo testi](../../engineering/revf2/README.md) ayrı kaydedildi. V8 için planlayıcı, yeni gövdeyi hesaba katarak araç merkezleri arasında en az 1,18 m ayırır.

## İlk çalıştırma

Depo kökünden çalış. Python 3, NumPy, OpenCV, Node.js 24 ve WebGL 2 destekli bir tarayıcı gerekiyor. Web paketlerini bir kere kur.

```bash
(cd mission-control/web && npm ci)
tools/v8/run.sh
```

[Salonu aç](http://127.0.0.1:3018/hall). İlk açılışta üç sipariş ve toplam altı ürün bekler. Her yeniden başlatmada panel duraklatılmış olarak açılır. V8 verileri `build/v8/hall.sqlite3` dosyasındadır. Eski kayda dokunmadan yeni bir senaryo için farklı bir dosya adı ver.

```bash
tools/v8/run.sh --db build/v8/deneme.sqlite3 --port 3019
```

WSL üzerinde Windows Node kullanıyorsan `npm ci` komutunu Windows tarafındaki proje klasöründe veya WSL içindeki Linux Node ile çalıştır. Windows komut satırı UNC yolunda paket kurarken çalışma dizinini değiştirebilir. Bir kez kurulan paketleri kullanan başlatıcı, Windows ve Linux için uygun Node ikilisini seçer.

## İlk kontrol turu

1. Otomatik siparişi kapat. Sahnedeki **B · Depo** veya **Hat Y** etiketini seç. Adedi 2, önceliği **Acil** yap ve **Görev ver** düğmesine bas. Son görev satırında numara ve ilerleme görünür.
2. **Arıza ver** ve **Başlat** ile çalıştır. Y hattı kırmızıya döner. X ve Z çalışmaya devam eder. Arıza öncesi yola çıkmış bir robot ayrılan tampon yerine ulaşabilir.
3. **Onar** düğmesine bas. Filo listesinden Y hattına giden robotu seç. Kesikli çizgi kalan yolu gösterir. Kamera menüsünde genel bakış, giriş deposu, üretim hattı, robot takibi, robotun ön kamerası ve **SSDrive yakın plan** var. Ev simgesi genel bakışı geri getirir.
4. **Üretim hatları** görünümünde kutuyu giriş, işlem ve çıkış konumlarında izle. **2/2 tamamlandı** üretimin bittiğini gösterir. Sevkiyat sayacı ürün raftan çıkınca artar.
5. **Otomatik depo** seçimini kaldır. Dolu rafı **Sevk et** ile boşalt. Hammadde azaldığında **Stok yenile** ile ekle. Otomatik depoyu açınca eksik stok ve sevkiyat işlemlerini yazılım devralır.
6. Duraklat ve sayfayı yenile. Aynı görev, raflar ve robot konumları korunur. [Mobil görünüm](figures/v8/mobile.png) için dar ekranda kontrol paneli sahnenin altına geçer.

## Modelin işleyişi

| Bileşen | Uygulama |
| --- | --- |
| Zaman | Bir adım 4 simülasyon saniyesi. Varsayılan duvar saati aralığı 0,65 saniye. Başlatırken `--interval 1` ile yavaşlatabilirsin. |
| Salon | 24 × 16 m, 1,25 m aralıklı hücreler, 6 kişisel şarj yeri, üç giriş ve üç çıkış noktası. |
| Taşıma | A → X, B → Y, C → Z. Enerji ve bekleme maliyetleri ile gidiş, servis ve dönüş birlikte planlanır. |
| Trafik | Forkliftler ve çalışanlar belirli rotalarda ilerler. Forkliftin ön ve arka uzantıları da rezerve edilir. Planlayıcı adımlar arasında doğrusal hareket için en yakın mesafeyi kontrol eder. |
| Üretim | Her hattın 8 giriş gözü, 2 tampon yeri, 3 bant konumu ve 4 çıkış gözü var. Arıza, bakım veya dolu raf üretimi bekletebilir. |
| Otomasyon | Her 10 adımda sıradaki hatta 1 veya 2 ürünlük sipariş denenir. Hat başına bitmemiş ürün sayısını 5 üzerine çıkaracak otomatik istek atlanır. Elle sipariş sınırı görev başına 24 adettir. |
| Depo | Otomatik mod stok 2 veya altına indiğinde 8 adım sonra ikmal yapar. Her 15 adımda dolu çıkış gözleri sevk edilir. |
| Görüntü | WebGL ve Isaac Sim aynı metre cinsinden sahne tanımını ve nesne konumlarını okur. Tarayıcı adım kaçırdığında sonraki doğrulanmış konuma geçer. |

Yazılımın izlediği yol `hall.py` → `production.py` → `engine.py` → `planner.py`. Görsel nesnelerin fiziksel ölçüleri ve anlık konumları `hall_scene.py` içinde. Kat planı ve trafik takvimi `hall_layout.py` içinde. Dosyalar [fleet dizininde](../../mission-control/fleet).

## Isaac Sim 6.2

Windows üzerinde Masaüstü altındaki `isaac-sim-standalone-6.2.0-windows-x86_64` kurulumu ve WSL kullanıldı. Farklı kurulum için PowerShell giriş noktası `tools/v8/isaac.ps1` içindeki `-IsaacHome` parametresini kullan. Tarayıcı tek başına çalışabilir.

| Komut | Sonuç |
| --- | --- |
| `tools/v8/run.sh live` | Panel açıkken ikinci terminalde çalıştır. Isaac Sim penceresi yerel salondan durum okur. Komutları tarayıcıdan ver. Farklı port için örneğin `live 3019` kullan. |
| `tools/v8/run.sh check` | Çalışan simülasyondan 12 güncelleme alarak altı robotu penceresiz Isaac Sim içinde kontrol eder. |
| `tools/v8/run.sh isaac` | Panelden bağımsız olarak 8 simülasyon dakikasını kaydeder. Y hattı 60. saniyede durur ve 120. saniyede geri gelir. Üretilen `build/v8/hall.usdc` dosyasını Isaac Sim'de açıp zaman çizelgesini oynat. |

![Isaac Sim koridor kamerası](figures/v8/aisle.png)

[Genel kamera](figures/v8/overview.png) · [USD konum denetimi](results/v8/isaac.json) · [Canlı bağlantı denetimi](results/v8/live.json)

**Sınırlar** — Bu sahne kinematik bir gösterimdir. Araçların konumlarını filo planlayıcısı belirler. Kameralar simüle edilir. Kutuların taşınması ve raf geçişleri iş durumlarına bağlıdır. Bağımsız tekerlek dinamiği, raf tutucusunun fiziksel teması ve çalışan davranışları bu modelde doğrulanmaz. V5'teki fizik deneyleri ayrı çalışır. Mesafe sonuçları bu senaryodaki planlayıcı ölçümleridir. Donanım üzerinde doğrulama yapılmadı.

## Tekrarlanabilir testler

```bash
tools/v8/run.sh test
tools/v8/run.sh shift
```

[8 saatlik vardiya raporunda](results/v8/shift.json) 646 sipariş, 967 istenen ürün ve 8 hatalı parça var. İki planlı arıza, vardiya değişimi, bakım ve şarj dahil. Sekiz saat sonunda 958 ürün tamamlandı ve 957 ürün sevk edildi. Yeni sipariş kapatıldıktan 304 simülasyon saniyesi sonra 967 ürünün tamamı sevk edildi. Altı robot sırasıyla 163, 161, 167, 166, 162 ve 148 ürün teslim etti. En küçük robot merkezleri arası uzaklık 1,25 m oldu.

Tarayıcı testi için boş bir veritabanı ve Edge gerekiyor. İlk terminalde sunucuyu açıp ikinci terminalde Playwright testini çalıştır. Windows Node kullanıyorsan ikinci komutta `node.exe` yaz.

```bash
tools/v8/run.sh --port 3028 --interval .28 --db "build/v8/ui-$$.sqlite3"
(cd mission-control/web && node tests/hall_live.mjs 3028)
```

[Baştan sona inceleme ve düzeltme kaydı](results/v8/review.md)
