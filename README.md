# LibreOffice Calc eklentileri

Bu depo Calc için eklentiler içerir; kurulum, kullanım ve özellik ayrıntıları
her eklentinin kendi belgesindedir.

## Eklentiler

- [HDF5 İçe Aktarma](./docs/hdf5-import.md) — HDF5 veri kümelerini yeni bir Calc çalışma kitabına aktarır.
- [Calc Takvim](./docs/calc-calendar.md) — Yılın aylarını ayrı Calc sayfalarında hücre takvimi olarak gösterir.

## Derleme

- Linux: `./build.sh --force` tüm Linux eklentilerini `dist/` altında oluşturur.
- Windows 64-bit: LibreOffice Python'u ile iki eklenti oluşturulur; bkz. [derleme talimatları](./docs/hdf5-import.md#derleme).
