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
| [control_timer.c](../../firmware/stm32/control_timer.c) | TIM14'te 48 MHz / 480 / 1000 nominal 100 Hz üretir. Update kesmesi örnekleri okur ve iki motoru adımlar. SysTick burada kesme üretmeden geri sayar. İki kesme arasındaki çevrim farkı nominal periyodun ±%5 aralığı dışındaysa sürüş kesilir. Ön plan son kesmeden 12 ms geçtiğini de algılar. |
| [motor_hal.c](../../firmware/stm32/motor_hal.c) | PWM frekansı, sinyalin saniyede kaç kez tekrarlandığıdır. Nominal 20 kHz periyot 50 µs eder. Görev oranı, aynı periyodun ne kadarında çıkışın yüksek kaldığıdır. %25 görev oranı yaklaşık 12,5 µs yüksek seviye demektir. `CCR1` bu oranı, DIR işareti, EN ise çıkış iznini belirler. |
| [command_uart.c](../../firmware/stm32/command_uart.c) | USART kesmesi gelen baytı 128 baytlık halkaya koyar. Ön plandaki ayrıştırıcı kopuk ve bozuk satırları reddeder. Cevap bir bayt yazılabilecek durumdayken gönderilir. Timer kesmesi seri cevabın tamamlanmasını beklemez. |
| [encoder_hal.c](../../firmware/stm32/encoder_hal.c) | Gerçek profilde TIM1/TIM3 `CNT` register'ı okunur. Çekirdek iki 16 bit sayaç değeri arasındaki sarma farkından RPM hesaplar. Wokwi profili PWM'den deterministik bir sanal sayaç türetir. |
| [robot_safety.c](../../firmware/stm32/robot_safety.c) | Son PWM çiftini uygulamadan önce iki çekirdeğin durumu kontrol edilir. Bir hata iki çıktıyı da kilitler ve hedefleri temizler. Reset için geçerli encoder örnekleri, enable için sağlıklı timer gerekir. |

### Watchdog ve duruş türleri

- **Sıfır hedef.** `RPM 0 0` iki PWM çıkışını sıfırlar. Durum armed olarak kalır. Komut zaman aşımı sayacı yenilenir ve sürücü motoru serbest bırakır.
- **Komut kesilmesi.** 50 çalışan kontrol adımı boyunca yeni hedef gelmezse yaklaşık 500 ms sonunda timeout kilitlenir. İki EN kapanır. Yeniden hareket için `RESET`, `ENABLE` ve yeni bir `RPM` komutu gerekir.
- **Timer kesmesinin kaybı.** Ön plan çalışıyorsa gecikmeyi SysTick çevrimlerinden algılar ve EN'leri kapatır. Aşırı aralık veya 8 ms işlem bütçesi aşımı da timing fault üretir. `work_us`, kesme girişinden PWM kararının uygulanmasından hemen önceki noktaya kadar en yüksek süreyi gösterir.
- **Ön plan veya CPU tamamen durursa.** Kart profili IWDG'yi nominal 200 ms için ayarlar. Ön plan, ancak yeni ve zamanında tamamlanmış kontrol adımı gördükçe watchdog'u besler. IWDG resetinden sonra firmware watchdog arızasıyla ve çıkışlar kapalı olarak açılır. LSI frekansı toleranslıdır. Wokwi profili IWDG'yi başlatmaz.

~10 ms yapılandırması bir zamanlama ölçümü değildir. Firmware, SysTick ile gözlenen aralığı `STATUS` cevabında `min_us` ve `max_us` alanlarına koyar. Bu iki sayaç aynı HSI kaynağına dayanır. Gerçek süreyi ölçmek için PA5 kenarlarını bağımsız logic analyzer ile karşılaştır. PA5 her kesmede terslenir. Ardışık kenarlar nominal 10 ms, yükselen kenarlar ise 20 ms aralıklıdır. Bu aşamada fiziksel veya Wokwi çalışma süresi ölçülmedi.

### Hız sınırları ve encoder çözünürlüğü

2048 sayım/tur varsayımında 10 ms'de 1 sayım yaklaşık **2,93 RPM** eder. Düşük hızda birkaç örnek üzerinde pencere ortalaması gürültüyü azaltabilir. Pencere uzadıkça gecikme artar. Çok düşük hızda iki encoder kenarı arasındaki süreyi ölçmek başka bir seçenektir. Arızalı encoder'ın sabit sayacı ile gerçekten duran motor aynı görünebilir. Gelecekte hareket isteği, akım ya da bağımsız geri besleme ile tutarlılık denetlenebilir.

Firmware komutu tekerlek başına **±80 RPM** kabul eder. ROS 2 sürüş kontrolcüsünde **0,5 m/s** ve **1 rad/s** birlikte istenirse, 0,080 m yarıçap ve 0,420 m iz genişliği ile hızlı tekerlek yaklaşık **84,75 RPM**, yavaş tekerlek yaklaşık **34,62 RPM** ister. Gelecekte iki isteği orantılı ölçeklemek dönüş yarıçapını koruyabilir. Bu aşamada iki sistem birbirinden bağımsız çalışır.

## Uygulama 1 · Derle ve CubeIDE'de incele

1. Windows STM32CubeIDE içindeki `arm-none-eabi-gcc.exe` dosyasını ve `STM32Cube_FW_C0_V1.4.1` paket klasörünü bul. README'deki komutta bu iki yolu ver. İki profil için ayrı ELF dosyası oluşur. `board` gerçek timer encoder ve IWDG kodunu, `wokwi` sentetik encoder kodunu içerir.
2. CubeIDE'de **File → Open File** ile workspace'teki `firmware/stm32/main.c` dosyasını aç. Sonra `control_timer.c` ve `motor_hal.c` dosyalarına bak. WSL dosyalarına Windows Gezgini üzerinden `\\wsl.localhost\Ubuntu-24.04\home\<kullanıcı>\smartdrive_ws` yoluyla erişebilirsin.
3. `build/stm32/board/smartdrive.map` içinde `.isr_vector`, `.text`, `.data` ve `.bss` bölümlerini bul. Flash kullanımında program ve RAM'e kopyalanacak ilk değerler yer alır. RAM tablosuna 2 KiB stack rezervini ayrıca ekle. Gerçek en yüksek stack kullanımı bu statik ölçüme dahil değildir.
4. Daha sonra kart bağlandığında ayrı bir CubeIDE debug projesinde **Debug Configurations → STM32 C/C++ Application → Main → C/C++ Application** alanına `build/stm32/board/smartdrive.elf` ver. Bu seçenek bağlı kartı programlayabilir. Bu aşamada ELF'i incelemek için debug başlatman gerekmez. [CubeIDE 2.3.0 debug kılavuzu](https://dev.st.com/stm32cube-docs/stm32cubeide/2.3.0/en/docs/markup/QuickStart_Guide/QuickStart_Debugging.html)
5. CubeMX'te **Board Selector** ile NUCLEO-C031C6 seçip tabloyu pinout ekranıyla karşılaştır. Bu proje için kaynak üretimi gerekmiyor. Register ayarları adaptör dosyalarında bulunuyor.

## Uygulama 2 · Wokwi'ye ELF yükle ve ölç

Wokwi C031C6 için CPU, GPIO, USART, SysTick ve TIM1/3/14/16/17 timer modelini listeliyor. RCC desteği kısmi. Tablo, quadrature encoder modunun çalıştığını ayrı olarak doğrulamıyor. IWDG ve DMA desteklenmiyor. Bu nedenle seçili ELF, donanımsal encoder ve IWDG yerine açıkça etiketlenen sanal geri besleme profiliyle derlendi. [Wokwi C031C6 destek tablosu](https://docs.wokwi.com/parts/board-st-nucleo-c031c6)

1. README'deki `--profile wokwi` derlemesini çalıştır. VS Code'da `smartdrive_ws` kökünü aç ve `wokwi.toml` dosyasındaki ELF yolunu kontrol et. `diagram.json`, seri monitörü USART2'ye ve analizörü gözlem pinlerine bağlar.
2. Wokwi eklentisi üzerinden **Wokwi: Start Simulator** komutunu çalıştır. Seri monitörde `SMARTDRIVE synthetic-encoder iwdg-off` başlığı beklenir. `STATUS` ile `armed`, fault bitleri, tick, zamanlama, onda bir RPM ve binde bir PWM alanlarını gör.
3. `ENABLE` ve hemen ardından `RPM 25 -25` gönder. Komutu 500 ms'den kısa aralıklarla tekrar edersen sürüş devam eder. `RPM 81 0` sınır dışı örnektir ve reddedilir. Komut akışını kes, `STATUS` ile timeout ve her iki PWM'in sıfıra indiğini kontrol et. `RESET`, `ENABLE` ve yeni hedefi sırayla dene. `DISABLE` iki çıkışı kapatır.
4. Simülasyonu durdur. `build/stm32/wokwi/smartdrive.vcd` dosyasını bir VCD görüntüleyicide aç. D0 tick, D1/D2 PWM, D3/D4 EN, D5/D6 DIR, D7 UART TX. PWM'in doymadığı bölümde yükselen kenarlar arasında yaklaşık 50 µs ve farklı duty oranları beklenir. D3 ve D4'ün timeout'ta birlikte düştüğünü incele. [Wokwi logic analyzer kılavuzu](https://docs.wokwi.com/guides/logic-analyzer)

Wokwi CLI ve yetkili bir CI token ile aynı başlangıç ve timeout denemesini senaryo dosyasıyla çalıştırabilirsin. Durum ve pin değerleri senaryoda doğrulanır. VCD aralık ölçümü ayrı bir adımdır.

```bash
wokwi-cli . --scenario firmware/stm32/wokwi-smoke.yaml --timeout 3000
```
