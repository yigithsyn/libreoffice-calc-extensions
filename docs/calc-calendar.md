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

Bu eklenti harici takvim eşitlemesi yapmaz. Etkinlikler çalışma kitabına özgüdür;
ayrı bir Calc belgesi ayrı bir etkinlik listesi kullanır. Takvim başka bir yıla
güncellendiğinde 12 ay sayfası o yılı gösterir; etkinlik kayıtları gizli sayfada
korunur.

## Derleme

- Yalnız takvim: `./build-calendar.sh --force`
- Linux'taki tüm eklentiler: `./build.sh --force`
