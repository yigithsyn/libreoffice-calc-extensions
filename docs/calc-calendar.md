# Calc Takvim eklentisi

Seçilen yılın aylarını Calc sayfalarında hücre tabanlı bir takvim olarak
gösterir. Her ay ayrı bir sekmededir; sekme adları `Ocak`, `Şubat` gibi yalnızca
ay adlarından oluşur.

## Kurulum ve kullanım

1. `dist/calc-calendar.oxt` dosyasını **Araçlar → Eklentiler** üzerinden kurup
   LibreOffice'i yeniden başlatın.
2. **Takvim → Takvim Oluştur / Güncelle...** menüsünden yılı seçin. Takvim,
   açık çalışma kitabına 12 aylık sayfa ekler veya mevcut takvim sayfalarını
   seçilen yıla göre günceller.
3. Bir etkinlik eklemek, düzenlemek veya silmek için ilgili ay sayfasında gün
   hücresini seçin ve **Takvim** menüsündeki işlemi kullanın.

Ay ve hafta günü başlıkları Calc'ın yerel ayarına göre biçimlenir. Gün hücreleri
etkinliklerin saatini ve başlığını da gösterir. Başlangıç ve bitiş saatleri
`HH:MM` biçiminde olmalı; bitiş başlangıçtan sonra gelmelidir.

## Etkinlik verileri

Etkinlikler aynı çalışma kitabındaki gizli `Calendar Events` sayfasında
`Title`, `Date`, `Start`, `End` ve `Description` sütunlarında saklanır. Görünür
ay sayfaları bu verilerden oluşturulur. Eklentiyi güncellemek veya yeniden
kurmak etkinlikleri silmez; çalışma kitabını kaydettiğinizden ve gizli veri
sayfasını silmediğinizden emin olun.

**Sayfa → Sayfayı Göster** ile `Calendar Events` sayfasını görünür yaparak
etkinlikleri elle de ekleyebilir, düzenleyebilir veya silebilirsiniz. Tarih ve
saatler Calc tarih/saat hücresi ya da sırasıyla `YYYY-MM-DD` ve `HH:MM` metni
olabilir. Başlık, tarih, başlangıç ve bitiş tamamlandığında takvim otomatik
güncellenir; eksik satırlar tamamlanana kadar gösterilmez. Geçersiz değerlerde
satır numarasıyla hata gösterilir. Açıklama isteğe bağlıdır.

Bu eklenti harici takvim eşitlemesi yapmaz. Etkinlikler çalışma kitabına özgüdür;
ayrı bir Calc belgesi ayrı bir etkinlik listesi kullanır. Takvim başka bir yıla
güncellendiğinde 12 ay sayfası o yılı gösterir; etkinlik kayıtları gizli sayfada
korunur.

## Derleme

- Linux: `./build.sh --force` tüm eklentileri oluşturur (Python Calc İşlevleri
  için LibreOffice SDK gereklidir).
- Windows 64-bit: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force`
  eklentileri oluşturur. Python Calc İşlevleri eklentisinin tür kaydı için
  LibreOffice SDK gereklidir. Bağımlılıklar için
  [HDF5 derleme talimatlarına](./hdf5-import.md#derleme) bakın.
