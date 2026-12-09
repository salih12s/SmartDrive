# Milestone 6 — Mission Control doğrulama raporu

Tarih: 9 Aralık 2026. Dal: `feature/mission-control`; taban: `b66e5b7`. Kabul raporları her koşunun ham JSON çıktısını içerir. `passed=false` olan denemeler aşağıda ayrıca korunmuştur. Fiziksel STM32 kartı kullanılmadı.

| Sınıf | Sonuç | Kanıt |
|---|---:|---|
| ASP.NET Core derleme | PASS, 0 hata / 0 uyarı | `dotnet.exe build ... --no-restore -v:q`; son Docker API imajı yeniden oluşturuldu |
| API + gerçek PostgreSQL + **emüle gateway** | PASS, 21/21 | [API akışı](api-flow.json); diagnostik arıza kilitleme dahil |
| SignalR + API + PostgreSQL | PASS, 3/3 | [SignalR](signalr-flow.json) |
| Edge tarayıcı, canlı ROS verili panel | PASS, 4/4 | [Tarayıcı](dashboard-browser.json), [masaüstü](../../figures/mission-control/dashboard-desktop.png), [mobil](../../figures/mission-control/dashboard-mobile.png) |
| API yeniden başlatma sonrası PostgreSQL kalıcılığı | PASS, 5/5 | [Kalıcılık](persistence.json) |
| **Gerçek Gazebo Harmonic + RevF1 + ROS 2 Jazzy/Nav2**, taşıma | PASS, 3/3 | [Özet ve görev kayıtları](gazebo-transport-verified/summary.json) |
| Gerçek Gazebo/Nav2 iptal, ulaşılamayan hedef, ölçülen duruş | PASS, 5/5 | [Güvenlik senaryoları](gazebo-safety.json) |
| Gerçek Gazebo + API bağlantı kesintisi/yeniden başlatma | PASS, 5/5 | [Bağlantı kesintisi](gazebo-disconnect.json) |
| Mevcut navigasyon yapılandırma regresyonu | PASS, 6/6 | `build/mission-control/navigation-regression.log` (yerel çalışma çıktısı) |
| STM32 firmware host regresyonu | PASS, 16/16 | `build/mission-control/firmware-host.log` (yerel çalışma çıktısı) |
| STM32 sanitizer regresyonu | PASS, 16/16 yükseltilmiş ortamda | `build/mission-control/firmware-san-escalated.log`; sandbox içindeki ilk 16 test LeakSanitizer `ptrace` kısıtı yüzünden başarısızdı, PASS sayılmadı |
| Isaac Sim üzerinde Mission Control uçtan uca | ÇALIŞTIRILMADI | Ayrı Isaac backend kodu hazır; bu raporda Isaac görev başarısı iddiası yok |
| Fiziksel STM32 + gerçek robot | ÇALIŞTIRILMADI | Emülatör ve simülasyon testleri fiziksel donanım sonucu değildir |

## Gerçek Gazebo taşıma ölçümleri

Yükleme ve boşaltma her görevde operatör API onayıyla simüle edildi. Batı–doğu istasyonları arasındaki AMCL konum farkı yaklaşık 5,4–5,5 m'dir; bu, gerçek tekerlek yolu uzunluğu veya fiziksel depo ölçümü değildir. Süreler duvar saatidir; simülasyon saati süreleri bu testte ayrıca ölçülmedi.

| Görev | Yön | Toplam duvar süresi | Teslimat AMCL hedef hatası | Sonuç |
|---|---|---:|---:|---|
| [1](gazebo-transport-verified/mission-01.json) | batı → doğu | 39,87 sn | 0,182 m | `COMPLETED` |
| [2](gazebo-transport-verified/mission-02.json) | doğu → batı | 33,50 sn | 0,193 m | `COMPLETED` |
| [3](gazebo-transport-verified/mission-03.json) | batı → doğu | 35,60 sn | 0,198 m | `COMPLETED` |

İptal testinde robotun `/odometry/filtered` hızı hareket sırasında ölçüldü; iptalden 3,09 duvar saniyesi sonra doğrusal hız −0,00141 m/sn oldu. Ulaşılamayan `(20,20)` hedefi gerçek Nav2 `ABORTED: 204` sonucu ile `FAILED` oldu; test istasyonu sonrasında veritabanından silindi. API kapatma testinde başlangıç hızı 0,301 m/sn, yeniden başlatma sonrası −0,0000141 m/sn ölçüldü; görev `FAILED`, robot devre dışı ve yeni oturum yeniden etkinleştirme bekliyor. Bunlar yazılım duruş ölçümleridir; sertifikalı acil durdurma veya fiziksel donanım doğrulaması değildir.

## Başarısız ve kesilen denemeler

İlk Gazebo kurulumlarında `controller_manager`, Python `filelock` ve `GZ_SIM_SYSTEM_PLUGIN_PATH` eksiklikleri başlatmayı engelledi. Yerel bağımlılık yolları düzeltildi; sistem paketleri veya güvenlik duvarı değiştirilmedi. Sonraki taşıma denemeleri önceden kalmış kuyruk, gateway feedback birikmesi ve elle kesinti nedeniyle üç görevlik kabul koşulunu karşılamadı. Feedback sonucuna öncelik verildi ve temiz kuyrukla [son koşu](gazebo-transport-verified/summary.json) 3/3 geçti. Önceki başarısız çıktılar [ilk kesinti](failed-attempts/gazebo-transport-first-aborted.json), [eski kuyruk](failed-attempts/gazebo-transport-preexisting-queue-aborted.json), [feedback birikmesi](failed-attempts/gazebo-transport-feedback-backlog.json) ve [son ara deneme](failed-attempts/gazebo-transport-final-summary.json) olarak saklandı.

## Önceki açık mühendislik konuları

[Milestone 5B raporundaki](../isaac/5b/report.md) Motion BVH hareketli engel zinciri 5/5 başarılıdır. Buna rağmen uzun görev serisi başarısızdır (ilk on bir denemenin biri zaman aşımı); ön destek tekerinin PhysX temas sürekliliği doğrulanmamıştır; aralıklı Gazebo yeniden planlama hatası kesin çözülmemiştir. Bu Milestone 6 testleri bu konuları kapatmaz. Fiziksel STM32 ve robot testleri hâlâ açıktır.
