# LibreOffice Calc eklentileri

Bu depo Calc için eklentiler içerir; kurulum, kullanım ve özellik ayrıntıları
her eklentinin kendi belgesindedir.

## Eklentiler

- [AMS .adf Import](./docs/hdf5-import.md) — HDF5 biçimindeki ADF ve HDF5 veri kümelerini yeni bir Calc çalışma kitabına aktarır.
- [Calc Takvim](./docs/calc-calendar.md) — Yılın aylarını ayrı Calc sayfalarında hücre takvimi olarak gösterir.
- [Calc IPython Konsolu](./docs/ipython-console.md) — Calc kenar çubuğuna, aşamalı olarak yerleşik Python ve IPython konsolu için panel ekler.

Önceden kurulmuş Python Calc İşlevleri eklentisi, LibreOffice'te **Araçlar →
Eklentiler** üzerinden ayrıca kaldırılmalıdır.

## Derleme

- Linux: `./build.sh --force` tüm eklentileri `dist/` altında oluşturur.
- Windows 64-bit: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force` komutu eklentileri oluşturur; ayrıntılar [derleme talimatlarında](./docs/hdf5-import.md#derleme).

Derleme çıktıları `ams-adf-import-linux.oxt` (Linux), `ams-adf-import-windows-x64.oxt`
(Windows), `calc-calendar.oxt` ve `calc-ipython-console.oxt` dosyalarıdır.
