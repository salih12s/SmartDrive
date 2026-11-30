# Milestone 2B · Embedded C motor kontrol laboratuvarı

Bu laboratuvarda aynı C kontrol çekirdeğini iki sanal motora uygulayabilirsin. Her motor kendi hedefini, hız ölçümünü, PWM çıkışını ve çalışma durumunu tutar. Deneyler PC üzerinde 10 ms'lik adımlarla ilerler. Bir deneyin simülasyon zamanı, programın bilgisayarda çalıştığı gerçek süreden bağımsızdır.

## C dosyalarını okuyarak başla

| Kavram | Kodda nasıl görünüyor? |
| --- | --- |
| `main()` | Komut satırından çıktı dizinini alır, deneyleri sırayla çalıştırır ve CSV dosyalarını yazar. [main.c](../../firmware/host_lab/main.c) |
| `struct` | Birden çok değeri bir arada taşır. `Motor` içinde bir motorun PID belleği, encoder sayacı, hedefi ve PWM çıkışı bulunur. İki `Motor` değişkeni iki bağımsız kontrolcü demektir. [motor_control.h](../../firmware/core/motor_control.h) |
| `.h` ve `.c` | Başlık dosyası hangi fonksiyonları çağırabileceğini ve hangi veri türlerini kullanacağını söyler. `.c` dosyası bu fonksiyonların çalışma biçimini içerir. [encoder.h](../../firmware/core/encoder.h) · [encoder.c](../../firmware/core/encoder.c) |
| Kontrol döngüsü | `motor_step()` encoder'ı örnekler, hata ve timeout durumunu değerlendirir, bir sonraki 10 ms için PWM üretir. Host tarafında model önceki PWM ile ilerletilir ve yeni sayaç örneği dönüşte çekirdeğe verilir. [motor_control.c](../../firmware/core/motor_control.c) |
| Birim testi | Örneğin `test_encoder()`, sayaç 65530'dan 4'e geçtiğinde farkın +10 sayım olduğunu kontrol eder. Bir beklenti bozulursa test kaynak satırını yazıp başarısız olur. [test_motor.c](../../firmware/tests/test_motor.c) |

## Encoder, PWM ve yön

Encoder sayacı mil döndükçe artar veya azalır. İki okuma arasındaki fark, 16 bit sayaç başa sardığında da işaretli olarak hesaplanır. RPM dönüşümü `Δcount × 60 / (counts_per_rev × dt)` formülüyle yapılır. Laboratuvarda bir tur 2048 sayım. 10 ms'de bir sayım yaklaşık **2,93 RPM** olduğu için sürekli model hızıyla encoder ölçümü arasında basamaklar görürsün. 50 sayımı aşan örnek farkı ya da adaptörden gelen geçersiz veri bir hata oluşturur. 16 bit sarma hesabı örnekler arası gerçek farkın yarım sayaç aralığından küçük olmasına dayanır. Duran motor ile sıkışmış encoder'ın sabit sayımı bu yöntemle tek başına ayırt edilemez.

PWM'in büyüklüğü 0 ile 1 arasındaki görev oranıdır. İşareti dönme yönünü gösterir. `+0.4` ileri yönde %40, `-0.4` geri yönde %40 anlamına gelir. Hedef sıfırlandığında PWM sıfırlanır. Model serbestçe yavaşlar ve hızın azalması zaman alır.

Yön isteği değişince PID belleği temizlenir. Önceki PWM ters işaretliyse çıkış bir adım sıfır kalır. Encoder ölçümü yeni yöne ters yönde 3 RPM'den büyükse kontrolcü sıfır PWM ile bekler. Deneyde ilk negatif PWM anında encoder 2,93 RPM, sürekli model 4,71 RPM gösterdi. Bu fark düşük hızda tek örnekli ölçümün çözünürlüğünü gösterir. Sürücünün fiziksel yön değiştirme zamanlaması daha sonra adaptörde ele alınır.

## P, PI, PID ve anti-windup

Hata, hedef RPM eksi ölçülen RPM'dir. `pid_step()` yönü motor kontrol katmanından alır ve o yöndeki pozitif PWM büyüklüğünü hesaplar.

- **P** anlık hatayı `kp` ile çarpar. Hata küçüldükçe PWM de küçülür. Yükü yenmek için bir miktar hata kalabilir.
- **PI** zamanla biriken hatayı PWM'e ekler. Böylece model hedef hıza yaklaşır ve yük eklenince yeniden toparlanır.
- **PID** PI'ye ölçülen hızın değişimine tepki ekler. Türev birinci dereceden filtrelenir ve ölçümden alınır. Bu seçim hedef aniden değiştiğinde türev sıçramasını azaltır. Seçilen kazançlarla PID'nin aşımı PI'dan büyük çıktı.

Bir motor zaten %100 PWM alıyorsa daha fazla PWM uygulanamaz. İntegral buna rağmen büyürse hedef azaltıldığında motor uzun süre gereğinden fazla komut alabilir. `pid_step()` integral artışının sınırlanmış çıkışı daha da sınır dışına iteceği adımda integrali tutar. İntegral çıkışı sınırın içine döndürüyorsa güncellemeye izin verir. [pid.c](../../firmware/core/pid.c)

## State machine, timeout ve fault

```mermaid
stateDiagram-v2
    [*] --> Disabled
    Disabled --> Enabled: valid feedback + enable
    Enabled --> Disabled: disable
    Disabled --> Fault: trip
    Enabled --> Fault: trip
    Fault --> Disabled: valid feedback + reset
```

Başlangıçta iki geçerli örnekle hız hesabının hazır olması beklenir. Motor `enabled` durumunda 50 kontrol adımı boyunca yeni hedef almazsa **500 ms** sonunda timeout kilitlenir ve PWM sıfırlanır. Sıfır RPM de geçerli bir hedef komutudur ve timeout sayacını yeniler. Geçersiz hedef, zaman adımı veya encoder örneği de hata üretebilir.

Hata bitsel bayraklarla saklanır. Encoder için bayrak 4, timeout için 16'dır. Ölçüm düzelince motor hâlâ `fault` durumundadır. Önce `motor_reset_fault()` ile `disabled` durumuna geçilir. Ardından `motor_enable()` çağrılır ve PWM sıfır kalır. Yeni hedef geldiğinde hareket başlayabilir. Her motorun durum makinesi ve bayrakları kendisine aittir. [state_machine.c](../../firmware/core/state_machine.c) · [fault_manager.c](../../firmware/core/fault_manager.c)

## Altı deney

Sanal motor, 0,25 s zaman sabitli birinci dereceden bir modeldir. PWM %100 iken yüksüz denge hızı 100 RPM varsayıldı. Yük, PWM büyüklüğüne bağlı denge hızından RPM cinsinden sabit bir miktar düşürür. Hızın modellenen integrali 16 bit encoder sayımına çevrilir. Akım, gerilim, sıcaklık, boşluk ve mekanik fren bu modelde hesaplanmaz. Sayılar fiziksel motorda ölçülmüş değerler içermez. [motor_model.c](../../firmware/host_lab/motor_model.c)

| Deney | Gözlem | Grafik |
| --- | --- | --- |
| 50 RPM adımı ve ani yük | Açık çevrim 0,55 s'de yükseldi. Yük anında değişmeyen %50 PWM, yaklaşık 30 RPM verdi. PI PWM'i artırarak yaklaşık 50 RPM'ye döndü. | [Adım ve yük](figures/embedded-control/step_load.png) |
| P, PI ve PID | P yaklaşık 38,89 RPM'de kaldı. PI ve PID yaklaşık 50 RPM'ye ulaştı. PI 0,17 s yükselme ve 0,31 RPM aşım, PID 0,20 s ve 2,04 RPM aşım gösterdi. | [Kontrol modları](figures/embedded-control/modes.png) |
| İleri ve geri | Sol motor 2,50 s'de ters hedef aldı, 3,09 s'de negatif PWM verdi. Sağ motor yaklaşık −40 RPM'de sürmeye devam etti. | [Yön değişimi](figures/embedded-control/reverse.png) |
| PWM doyumu | Yük altında 80 RPM erişilebilir değildi. PWM toplam 1,55 s boyunca tam sınırdaydı. Yük kaldırılıp hedef 30 RPM yapılınca model 5,49 s'de 29,79 RPM ölçtü. | [Doyum](figures/embedded-control/saturation.png) |
| Encoder hatası ve reset | 2,00 s'de PWM sıfırlandı. Geçersiz encoder ile reset reddedildi. 3,00 s'de reset, 3,40 s'de enable ve ancak 3,70 s'de yeni hedef hareketi başlattı. | [Encoder hatası](figures/embedded-control/encoder_fault.png) |
| Komut kesilmesi | Son komut 1,90 s'de alındı. PWM 2,40 s'de sıfırlandı. Model hızı 0,98 s daha geç 1 RPM altına indi. | [Timeout](figures/embedded-control/timeout.png) |

Yükselme süresi, sürekli model hızının 50 RPM hedefinin %10'u ile %90'ını ilk geçişleri arasındaki farktır. Aşım, hedef üstündeki en büyük farktır. Kalıcı durum hatası için ilgili bölümün son 0,4 saniyesindeki ortalama kullanılır. Duruş eşiği model hızında 1 RPM'dir. Encoder arızası grafiğinde geçersiz hız örnekleri gösterilmez. CSV'nin `reference_rpm` sütunu deney hedefini, `target_rpm` kontrolcünün o adımda kabul ettiği hedefi, `model_rpm` ise sürekli model hızını gösterir. Komut ve arıza zamanları `event` ve `fault_flags` alanlarından izlenebilir. Üretim komutları [README](../../README.md) içinde.

## NUCLEO-C031C6 ve STM32CubeIDE hazırlığı

NUCLEO-C031C6 için CubeIDE projesinde `firmware/core` dizinindeki C dosyalarını ve başlıkları kullan. Bu aşamada taşıma planı tanımlandı. Cortex-M0+ derlemesi ve kart üzerinde süre ölçümü yapılmadı. [ST kart kılavuzu](https://www.st.com/resource/en/user_manual/um2953-stm32c0-nucleo64-board-mb1717-stmicroelectronics.pdf)

| Daha sonra eklenecek dosya | Görevi |
| --- | --- |
| `Core/Src/main.c` | İki `Motor` örneğini kur, başlangıçta sürücü çıkışını kapalı tut ve adaptörleri çağır. |
| `Core/Src/control_timer.c` | 100 Hz timer ile adımları zamanla. Gecikmiş veya kaçırılmış adımı algıla. Geçerli adımda `MOTOR_DT_S` geçir. |
| `Core/Src/encoder_hal.c` | Timer sayacını ve ölçümün geçerliliğini snapshot olarak ver. Kartın sayaç düzenini çekirdeğin 16 bit sözleşmesine uyarla. |
| `Core/Src/motor_hal.c` | Sürücü enable ve yön GPIO durumlarını, PWM timer compare değerini ve sürücüye özel çıkış geçişini uygula. |
| `Core/Src/command_uart.c` | UART paketlerini doğrula ve hedefleri kontrol bağlamına ilet. UART kesmesinden çekirdek durumunu doğrudan değiştirme. |

Başlıklar CubeIDE projesinde `Core/Inc` altında olabilir. HAL bağımlılıkları adaptör dosyalarında kalır. Çekirdek çağrıları tek bağlamda sıralanır. Timeout, adımlar çalışırken komutun yaşını sayar. Adımlar tamamen durursa ayrı watchdog veya donanım devre dışı bırakma mekanizması gerekir. Timer ve pin seçimi, yürütme süresi ve sürücü çıkış geçişleri kart aşamasında doğrulanır.

## Senin yazacağın üç küçük egzersiz

1. `main.c` içindeki `channel_motor_config()` değerlerinde `ki` için 0,24 yerine 0,12 dene. Yük deneyi grafiğinde hedefe dönüşün ne kadar sürdüğünü ölç. Değişiklikten önce tahminini yaz.
2. `test_motor.c` içinde 65534 → 2 ve 2 → 65534 sayaç örnekleri için iki yeni beklenti ekle. Beklenen RPM'yi elle hesapla. `ctest --test-dir build/embedded-lab -R '^encoder$' --output-on-failure` ile çalıştır.
3. `MOTOR_TIMEOUT_TICKS` değerini 50'den 30'a indir. Önce ilk komutun ve reset sonrası yeni komutun daha erken gerekebileceği noktaları hesapla. `main.c` içindeki enable zamanlarını deney akışına uyarlayıp son komut ile PWM'in sıfırlanması arasındaki süreyi CSV'den bul.
