# Milestone 2C · NUCLEO-C031C6 firmware

Bu projede aynı C11 motor çekirdeği Cortex-M0+ üzerinde derleniyor. Çekirdek her motor için ayrı encoder, PI denetleyici ve timeout tutar. STM32 katmanı iki motorun PWM kararını birlikte uygular. Bir kanalda hata görülürse iki sürücünün de EN çıkışı kapanır.

## Kart kaynakları

STM32C031C6'da 32 KiB Flash, 12 KiB RAM ve beş 16 bit genel amaçlı veya gelişmiş timer bulunur. TIM1 ve TIM3, donanımda iki girişli quadrature encoder çalıştırabilir. TIM16 ve TIM17'nin birer PWM kanalı vardır. TIM14, pin kullanmadan periyodik kesmeye ayrılabilir. Bu seçim tüm kaynakların iki motorla aynı anda kullanılmasına izin verir. Pin eşlemeleri DS13867'nin timer ve alternate function tabloları ile NUCLEO'nun MB1717 şemasından kontrol edildi. [STM32C031C6 datasheet](https://www.st.com/resource/en/datasheet/stm32c031c6.pdf) · [RM0490 referans kılavuzu](https://www.st.com/resource/en/reference_manual/dm00781702.pdf) · [MB1717 C031C6 B-02 şeması](https://www.st.com/resource/en/schematic_pack/mb1717-c031c6-b02_schematic.pdf)

| İşlev | Kaynak | Pin ve AF | Kart erişimi |
| --- | --- | --- | --- |
| Sol encoder A/B | TIM1 CH1/CH2, encoder mode 3 | PA8 / PA9 · AF2 | PA8 ST morpho CN10, PA9 Arduino D8 |
| Sağ encoder A/B | TIM3 CH1/CH2, encoder mode 3 | PB4 / PB5 · AF1 | Arduino D5 / D6 |
| Sol PWM | TIM16 CH1 | PA6 · AF5 | Arduino D12 |
| Sağ PWM | TIM17 CH1 | PA7 · AF5 | Arduino D11 |
| Sol ve sağ yön | GPIO çıkışı | PA0 / PA1 | Arduino A0 / A1 |
| Sol ve sağ sürücü enable | GPIO çıkışı, aktif yüksek | PB0 / PB1 | Arduino D10 / A3 |
| Komut ve durum | USART2, 115200, 8N1 | PA2 TX / PA3 RX · AF1 | ST-LINK VCP |
| Kontrol kesmesi | TIM14 update | İç kaynak | Hedef 100 Hz |
| Zaman gözlemi | SysTick çevrim sayacı ve GPIO | PA5 ölçüm çıkışı | Arduino D13, LD4 |
| Watchdog | IWDG ve LSI | İç kaynak | Kart profili |
| Debug | SWD | PA13 / PA14 | ST-LINK |

PWM ve DIR/EN hatları harici sürücüye giden mantık sinyalleridir. Reset sırasında MCU pinleri yüksek empedanslı olabileceği için donanım tasarımında EN hatlarının uygun harici pull-down ile kapalı tutulması gerekir. EN düşükken, PWM compare register güncellemesi timer'ın bir sonraki periyot sınırına kadar bekleyebilir. Sürücü ve encoder elektrik bağlantıları bu milestone'da test edilmedi.

## Kodun donanımla buluşması

| Kaynak | Ne öğrenebilirsin? |
| --- | --- |
| [build.py](../../firmware/stm32/build.py), [stm32c031c6.ld](../../firmware/stm32/stm32c031c6.ld) | PC GCC ile üretilen test programını işletim sistemi başlatır. ARM GCC, Cortex-M0+ Thumb talimatları üretir. Linker vektör tablosunu ve programı Flash'a, değişkenleri RAM'e yerleştirir. ST startup kodu RAM'i hazırlar ve `main()` çağırır. ELF, adresler ve debug sembollerini de taşır. |
| [board.h](../../firmware/stm32/board.h), [main.c](../../firmware/stm32/main.c) | HAL bir çevre biriminin register ayrıntılarını fonksiyonların arkasına saklayabilir. Bu projede adaptörler ST CMSIS register tanımlarını doğrudan kullanıyor. Örneğin `GPIOx->BSRR` bir pine atomik set/reset uygular. Startup ve CMSIS başlıkları mevcut CubeC0 paketinden alınır. |
| [control_timer.c](../../firmware/stm32/control_timer.c) | TIM14'te 48 MHz / 480 / 1000 nominal 100 Hz üretir. Update kesmesi örnekleri okur ve iki motoru adımlar. SysTick burada kesme üretmeden geri sayar. İki kesme arasındaki çevrim farkı nominal periyodun ±%5 aralığı dışındaysa sürüş kesilir. Ön plan son kesmeden 12 ms geçtiğini de algılar. Normal yol interrupt masking kullanmaz. Eşik aşımı görüldüğünde ön plan, kısa bir kritik bölgede kesme başlangıcını ve SysTick değerini yeniden okur. |
| [motor_hal.c](../../firmware/stm32/motor_hal.c) | PWM frekansı, sinyalin saniyede kaç kez tekrarlandığıdır. Nominal 20 kHz periyot 50 µs eder. Görev oranı, aynı periyodun ne kadarında çıkışın yüksek kaldığıdır. %25 görev oranı yaklaşık 12,5 µs yüksek seviye demektir. `CCR1` bu oranı, DIR işareti, EN ise çıkış iznini belirler. |
| [command_uart.c](../../firmware/stm32/command_uart.c) | USART kesmesi gelen baytı 128 baytlık halkaya koyar. Ön plandaki ayrıştırıcı kopuk ve bozuk satırları reddeder. Cevap bir bayt yazılabilecek durumdayken gönderilir. USART2 RX, NVIC önceliği 0 ile TIM14’ü (öncelik 1) kesebilir. Timer kesmesi seri cevabın tamamlanmasını beklemez. `PRIMASK`, komutun iki motorun durumunu birlikte değiştirdiği ve tutarlı durum kopyası alındığı kısa bölgelerde kullanılır. |
| [encoder_hal.c](../../firmware/stm32/encoder_hal.c) | Gerçek profilde TIM1/TIM3 `CNT` register'ı okunur. Çekirdek iki 16 bit sayaç değeri arasındaki sarma farkından RPM hesaplar. Wokwi profili PWM'den deterministik bir sanal sayaç türetir. |
| [robot_safety.c](../../firmware/stm32/robot_safety.c) | Son PWM çiftini uygulamadan önce iki çekirdeğin durumu kontrol edilir. Bir hata iki çıktıyı da kilitler ve hedefleri temizler. Reset için geçerli encoder örnekleri, enable için sağlıklı timer gerekir. |

### Watchdog ve duruş türleri

- **Sıfır hedef.** `RPM 0 0` iki PWM çıkışını sıfırlar. Durum armed olarak kalır. Komut zaman aşımı sayacı yenilenir ve sürücü motoru serbest bırakır.
- **Komut kesilmesi.** Son hedef sonrası 50 kontrol adımı tamamlandıktan sonra bir sonraki adımda timeout kilitlenir. Komutun tick içindeki fazına göre nominal kesme zamanı yaklaşık 500–510 ms aralığındadır. İki EN kapanır. Yeniden hareket için `RESET`, `ENABLE` ve yeni bir `RPM` komutu gerekir.
- **Timer kesmesinin kaybı.** Ön plan çalışıyorsa gecikmeyi SysTick çevrimlerinden algılar ve EN'leri kapatır. Aşırı aralık veya 8 ms işlem bütçesi aşımı da timing fault üretir. `work_us`, kesme girişinden motor çıkışlarının ve önceki PWM örneğinin güncellendiği noktaya kadar gözlenen en yüksek süreyi gösterir. Bütçe hem PWM uygulanmadan önce hem de uygulandıktan sonra kontrol edilir.
- **Ön plan veya CPU tamamen durursa.** Kart profili IWDG'yi nominal 200 ms için ayarlar. Ön plan, ancak yeni ve zamanında tamamlanmış kontrol adımı gördükçe watchdog'u besler. IWDG resetinden sonra firmware watchdog arızasıyla ve çıkışlar kapalı olarak açılır. LSI frekansı toleranslıdır. Wokwi profili IWDG'yi başlatmaz.

~10 ms yapılandırması bir zamanlama ölçümü değildir. Firmware, SysTick ile gözlenen aralığı `STATUS` cevabında `min_us` ve `max_us` alanlarına koyar. Bu iki sayaç aynı HSI kaynağına dayanır. PA5’i gözleyen logic analyzer ikinci bir ölçüm sağlar. PA5 her kesmede terslenir. Ardışık kenarlar nominal 10 ms, yükselen kenarlar ise 20 ms aralıklıdır. Wokwi VCD zamanları simülasyon saatine aittir. Fiziksel kartta HSI toleransı, ISR gecikmesi ve pin zamanlaması harici bir analizörle ölçülür.

### Hız sınırları ve encoder çözünürlüğü

2048 sayım/tur varsayımında 10 ms'de 1 sayım yaklaşık **2,93 RPM** eder. Düşük hızda birkaç örnek üzerinde pencere ortalaması gürültüyü azaltabilir. Pencere uzadıkça gecikme artar. Çok düşük hızda iki encoder kenarı arasındaki süreyi ölçmek başka bir seçenektir. Arızalı encoder'ın sabit sayacı ile gerçekten duran motor aynı görünebilir. Gelecekte hareket isteği, akım ya da bağımsız geri besleme ile tutarlılık denetlenebilir.

Firmware komutu tekerlek başına **±80 RPM** kabul eder. ROS 2 sürüş kontrolcüsünde **0,5 m/s** ve **1 rad/s** birlikte istenirse, 0,080 m yarıçap ve 0,420 m iz genişliği ile hızlı tekerlek yaklaşık **84,75 RPM**, yavaş tekerlek yaklaşık **34,62 RPM** ister. Gelecekte iki isteği orantılı ölçeklemek dönüş yarıçapını koruyabilir. Bu aşamada iki sistem birbirinden bağımsız çalışır.

## Uygulama 1 · Derle ve CubeIDE'de incele

1. Windows STM32CubeIDE içindeki `arm-none-eabi-gcc.exe` dosyasını ve `STM32Cube_FW_C0_V1.4.1` paket klasörünü bul. README'deki komutta bu iki yolu ver. İki profil için ayrı ELF dosyası oluşur. `board` gerçek timer encoder ve IWDG kodunu, `wokwi` sentetik encoder kodunu içerir.
2. CubeIDE'de **File → Open File** ile workspace'teki `firmware/stm32/main.c` dosyasını aç. Sonra `control_timer.c` ve `motor_hal.c` dosyalarına bak. WSL dosyalarına Windows Gezgini üzerinden `\\wsl.localhost\Ubuntu-24.04\home\<kullanıcı>\smartdrive_ws` yoluyla erişebilirsin.
3. `build/stm32/board/smartdrive.map` içinde `.isr_vector`, `.text`, `.data` ve `.bss` bölümlerini bul. Flash kullanımında program ve RAM'e kopyalanacak ilk değerler yer alır. RAM tablosuna 2 KiB stack rezervini ayrıca ekle. Gerçek en yüksek stack kullanımı bu statik ölçüme dahil değildir.
4. Daha sonra kart bağlandığında ayrı bir CubeIDE debug projesinde **Debug Configurations → STM32 C/C++ Application → Main → C/C++ Application** alanına `build/stm32/board/smartdrive.elf` ver. Bu seçenek bağlı kartı programlayabilir. Bu aşamada ELF'i incelemek için debug başlatman gerekmez. [CubeIDE 2.3.0 debug kılavuzu](https://dev.st.com/stm32cube-docs/stm32cubeide/2.3.0/en/docs/markup/QuickStart_Guide/QuickStart_Debugging.html)
5. CubeMX'te **Board Selector** ile NUCLEO-C031C6 seçip tabloyu pinout ekranıyla karşılaştır. Bu proje için kaynak üretimi gerekmiyor. Register ayarları adaptör dosyalarında bulunuyor.

## Uygulama 2 · Wokwi üzerinden otomatik doğrulama

C031C6 simülasyonunda GPIO, USART, SysTick ve ilgili timer modelleri bulunur. IWDG desteklenmiyor. Wokwi’nin timer desteği, karttaki TIM1/TIM3 quadrature ölçüm yolunu doğrulamaya yetmiyor. `wokwi` profili PWM’den sentetik encoder örnekleri üretir ve IWDG’yi başlatmaz. `board` profili fiziksel encoder ve IWDG yolunu derler. [Wokwi C031C6 çevre birimleri](https://docs.wokwi.com/parts/board-st-nucleo-c031c6)

1. README’deki `--profile wokwi` derlemesini çalıştır ve repo kökünde **Wokwi: Start Simulator** komutuyla yeni oturum başlat. VS Code WSL eklenti konağında Wokwi çalışıyorsa WSL’de `rfc2217://127.0.0.1:4000` kullan. Bu oturumda Windows istemcisi, WSL IP adresi üzerinden 4000’e erişti. Windows loopback üzerinden yapılan TCP denemesi başarısızdı. Windows’ta yerel çalışan eklenti için RFC2217 istemcisini Windows’ta loopback’e bağlayabilirsin. [Wokwi RFC2217 yapılandırması](https://docs.wokwi.com/vscode/project-config) · [Microsoft WSL ağ kılavuzu](https://learn.microsoft.com/windows/wsl/networking)
2. WSL’de `python3-serial` ve `python3-matplotlib` paketleriyle aşağıdaki UART aracını çalıştır. Aktif fazlarda araç hedefi yaklaşık 100 ms aralıkla yeniler. Uzun yanıtın geciktirdiği bir sonraki çevrim hemen başlar. Hedef takibinde ±4 RPM tolerans kullanılır. Timeout fazında yalnızca `STATUS` gönderilir. Bu sorgu hareket sayacını sıfırlamaz.
3. Simülatörün kare **Stop** düğmesiyle yakalamayı sonlandır. D0 PA5 tick, D1/D2 PWM, D3/D4 EN, D5/D6 DIR ve D7 USART2 TX’tir. Kullanılan eklenti yakalamayı bir milyon geçişte sonlandırdı. İki 20 kHz PWM kanalı etkin olduğunda yaklaşık 80.000 PWM kenarı/s üretilir. `--short-capture` ile aynı senaryolar daha kısa hareket fazlarında yürütülür. [Wokwi logic analyzer](https://docs.wokwi.com/parts/wokwi-logic-analyzer)
4. VCD aracı UART TX’teki `STATUS` satırını host kaydıyla eşleştirir ve kare dalganın art arda iki yükselen kenarından periyodu hesaplar. Düşen kenar, yüksek seviyede geçen süreyi verir. Son RPM komutunun `OK` yanıtının ilk bitinden EN düşüşüne kadar ölçülen aralık, yaklaşık komut kabul gecikmesidir. PWM preload nedeniyle EN düştükten sonraki bir periyot içinde PWM pininin de sıfırlandığı kontrol edilir.

```bash
capture=build/stm32/validation/local
python3 firmware/stm32/wokwi_uart_test.py --short-capture --output "$capture"
# Wokwi Stop düğmesine basıp VCD’nin yazılmasını bekle.
python3 firmware/stm32/wokwi_vcd.py build/stm32/wokwi/smartdrive.vcd --output "$capture"
python3 firmware/stm32/plot_wokwi.py "$capture"
```

`uart.jsonl` komutları, cevapları ve host zaman damgalarını, `status.csv` ise tick, hedef, RPM, PWM ve zamanlama alanlarını içerir. `vcd-uart.csv`, `control-period.csv`, `pwm-period.csv` ve `motor-gpio.csv` simülasyon zaman damgalarını taşır. İki JSON sonuç dosyası koşu bazında PASS/FAIL verir.

Varsayılan UART koşusu trafik fazında yaklaşık sekiz saniye boyunca her 100 ms partide sekiz RPM komutu ve bir `STATUS` gönderir.

```bash
build/stm32/wokwi-cli lint
wokwi-cli . --scenario firmware/stm32/wokwi-smoke.yaml --timeout 3000
```

CLI senaryosu kısa bir pin/UART kontrolüdür ve `WOKWI_CLI_TOKEN` gerektirir. Kapsamlı doğrulama VS Code simülatörü ve PySerial ile yürütüldü.

### Zamanlama arızası nasıl ayrıştırılır?

| `TIMING` alanı | Denetlenen koşul |
| --- | --- |
| `period` | TIM14 girişleri arasındaki süre 9,5–10,5 ms dışında. |
| `budget` | ISR işi 8 ms üstünde. PWM uygulaması öncesi ve sonrası ayrı kontrol edilir. |
| `pending` | ISR çıkış kontrolünde yeni update bayrağı `UIF` görülür. Aynı olay bütçeyi de aşarsa iki sayaç artabilir. |
| `missing` | Ön plan son kesme girişinden itibaren 12 ms’den fazla süre ölçer. Karar öncesi ölçüm kilit altında tekrarlanır. |

`lastFlags` alanında sırasıyla 1, 2, 4 ve 8 bitleri kullanılır. `lastCycles` son hatanın periyot, çalışma süresi veya kesme yaşı ölçümünü CPU çevrimi cinsinden, `lastTick` ilgili tick’i verir. 48 MHz’de 48 çevrim 1 µs eder. Sayaçlar `RESET` sonrasında teşhis için tutulur. `fault=4` robot seviyesinde zamanlama arızasıdır. `fault=3 lf=16 rf=16` iki motorun komut zaman aşımıdır. Her iki durum da EN sinyallerini kapatır ve yeni hedef kabulü için açıkça reset ve enable ister.

Kaydedilen çalışmalar, ölçülen değerler ve fiziksel kartta açık kalan doğrulamalar [PROGRESS.md](../../PROGRESS.md#milestone-2c--stm32-embedded-firmware) içinde yer alır.
