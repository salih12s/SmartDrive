# SmartDrive V2 · İki istasyonlu taşıma doğrulaması

20 Aralık 2026 · Ubuntu 24.04 / WSL2 · ROS 2 Jazzy · Gazebo Harmonic

[Çalıştırma kılavuzu ve deney sınırları](../../v2-manipulation.md)

## Tek koşuda ölçülen değerler

[`tools/v2/run.sh --delivery` sonucu](delivery.json) aynı Gazebo dünyasında A'ya yaklaşmayı, yüklemeyi, yüklü sürüşü ve B'ye bırakmayı kapsar. Küpün kütlesi 80 g, kenar uzunluğu 48 mm. Süreler simülasyon saatinden alınmıştır.

| Ölçüm | Sonuç |
|---|---:|
| A'da işaretten ölçülen son konum hatası | 0,386 mm |
| B'de işaretten ölçülen son konum hatası | 0,515 mm |
| Yüklü sürüş mesafesi | 1.599,826 mm |
| Sürüşte küpün başlangıç düzeyinin üzerindeki en düşük yüksekliği | 111,387 mm |
| Küpün hedef merkezine son uzaklığı | 0,418 mm |
| MoveIt 2 ile denetlenen komut / ölçülen eklem örneği | 19.040 / 952 |
| Ölçülen eklem örneklerinde çarpışma | 0 |
| Toplam süre | 39,34 sn |

[Yanlış işaret deneyi](wrong-tag.json) beklenen 2 koduyla sonlandı. Nav2 hedefe ulaşsa da yanlış istasyon kimliği kavramayı engelledi. Test, tüm kayıtta kolun katlı kaldığını ve kavrama dosyasının oluşmadığını denetledi.

## Mission Control

[Canlı tarayıcı testi](../../../../mission-control/web/tests/delivery_live.mjs) Edge ve Playwright üzerinden `gazebo-v2` profiline bağlandı. Bir görevi sürüş sırasında iptal etti, gönderimin kapandığını kontrol etti ve yeniden etkinleştirdi. Sonra A → B akışını üç ayrı görevle sınadı. Her görev kendi Gazebo dünyasında başladı. Her birinde aynı küp A'dan B'ye kadar fiziksel temasla taşındı. [Tarayıcı ve görev kayıtları](delivery-live.json)

| Görev | Simülasyon süresi | Yüklü mesafe | Son yerleştirme hatası |
|---|---:|---:|---:|
| 1 | 39,34 sn | 1.599,794 mm | 0,386 mm |
| 2 | 39,24 sn | 1.600,115 mm | 0,450 mm |
| 3 | 39,34 sn | 1.599,750 mm | 0,471 mm |

Her görevde API, `load_verified` ve `delivery_verified` olaylarını kaydetti. Operatörden ara onay istenmedi. Önceki tarayıcı denemesinde test, yeni görev oluşturulurken listeden eski görev kimliğini okudu. İki taşıma tamamlansa da o seri tabloya dahil edilmedi. Test artık oluşturma yanıtındaki kimliği kullanıyor.

## Diğer doğrulamalar

- [Pytest kayıtları](tests.json) kavrama ve RGB-D için 9, planlama için 3, yanaşma için 6 ve A → B akışı için 6 başarılı senaryo içerir. Colcon ayrıca dört CTest grubunu sayar. Toplam 24 farklı pytest senaryosu vardır.
- [Beş gateway testi](../../../../mission-control/tests/test_delivery_gateway.py) iptali, yanlış görev eşleşmesini, API kaybını, eksik sonuç kaydını ve zaman aşımını sınar. Süreç kapatma kontrollerinde yerel yardımcı süreç ve taklit API kullanıldı.
- Temiz Release derlemesinde 17 firmware CTest kontrolü geçti. Mission Control API ve web uygulaması Docker ile derlendi. Yerel 3B kaydın genel, yakın ve mobil görünümleri Edge üzerinde açıldı.
- Geliştirme sırasında ilk masa yerleşimi yanal hataya yol açtı. Daha sonraki bir denemede bırakmadan sonra bile kapalı tutucu bekleyen kontrol parkı reddetti. Desteğin konumu ve bırakma geçişi düzeltildikten sonra yukarıdaki ölçümler alındı.

Üç başarılı koşu yalnızca bu yerleşimi kapsar. Kamera kalibrasyonu ve aydınlatma sabittir. Hız, eğim, temas, yük kayması ve son konum kontrolleri simülasyon ölçümlerinden yararlanır. Sonuçlar fiziksel hassasiyet, dayanıklılık veya emniyet sertifikası anlamına gelmez.
