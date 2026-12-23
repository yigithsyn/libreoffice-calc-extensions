# LibreOffice Calc eklentileri

Bu depo Calc için eklentiler içerir; kurulum, kullanım ve özellik ayrıntıları
her eklentinin kendi belgesindedir.

## Eklentiler

- [HDF5 İçe Aktarma](./docs/hdf5-import.md) — HDF5 veri kümelerini yeni bir Calc çalışma kitabına aktarır.
- [Calc Takvim](./docs/calc-calendar.md) — Yılın aylarını ayrı Calc sayfalarında hücre takvimi olarak gösterir.
- [Python Calc İşlevleri](./docs/calc-python-functions.md) — Matematik ve NumPy tarzı işlevleri Calc formüllerinde kullanır.

## Derleme

- Linux: `./build.sh --force` tüm eklentileri `dist/` altında oluşturur. Python Calc İşlevleri için LibreOffice SDK'daki `unoidl-write` gerekir.
- Windows 64-bit: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force` komutu eklentileri oluşturur. Python Calc İşlevleri için ayrıca LibreOffice SDK gerekir; ayrıntılar [derleme talimatlarında](./docs/hdf5-import.md#derleme).

Derleme çıktıları `hdf5-import-linux.oxt` (Linux), `hdf5-import-windows-x64.oxt`
(Windows), `calc-calendar.oxt` ve `calc-python-functions.oxt` dosyalarıdır.
