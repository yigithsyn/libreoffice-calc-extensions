# HDF5 içe aktarma eklentisi

LibreOffice Calc menüsünden HDF5 dosyası ve veri kümesi seçerek verileri yeni
bir Calc çalışma kitabına aktarır. Kaynak dosya ve açık çalışma kitabı
değiştirilmez.

## Kullanım

Calc'ta **HDF5 → HDF5 İçe Aktar...** menüsünü açın, dosyayı seçin ve aktarmak
istediğiniz veri kümesini belirleyin. Eklenti aktarımı yeni bir Calc belgesinde
oluşturur.

**Radiation Pattern'i Frekansa Göre İçe Aktar...** seçeneği,
`/Radiation Pattern/Radiation Pattern` veri kümesini frekans eksenindeki her
değer için ayrı bir sayfaya aktarır. Sayfa adları GHz cinsinden frekans
değerlerinden üretilir.

## Aktarım düzeni

- `Data` sayfasında her eleman bir satırdır. Boyut indeksleri, varsa bağlı
  koordinat ölçekleri ve veri değerleri sütunlara yazılır.
- Karmaşık sayılar gerçek/sanal, compound türler alan başına ayrı sütun olur.
- Öznitelikler ortak `Attributes` sayfasında nesne yolu, ad ve değer olarak
  saklanır. Diziler JSON metni; nesne referansları hedef yol olarak aktarılır.
- Frekans başına aktarımda frekans sayfa başlığında gösterildiğinden ayrıca
  sütun olarak tekrarlanmaz.

Büyük tamsayıların hassasiyeti metin olarak korunur. Bölge referansları ve
dış/soft bağlantılar desteklenmez. Veri kümesi Calc satır veya sütun sınırını
aşarsa ya da desteklenmeyen bir değer içerirse hata gösterilir; veri sessizce
kırpılmaz. Büyük veri kümeleri daha fazla zaman ve bellek gerektirebilir.

## Kurulum

### Linux

1. LibreOffice'in Python ortamında `h5py` ve NumPy bulunduğundan emin olun.
   Dağıtım paketlerini kullanabilir veya
   `python3 -m pip install --user -r requirements.txt` çalıştırabilirsiniz.
2. `dist/hdf5-import-linux.oxt` dosyasını **Araçlar → Eklentiler** üzerinden
   kurun ve LibreOffice'i yeniden başlatın.

Linux okuyucusu, LibreOffice'in zaten çalıştığı Python ortamına eklenti içinden
yüklenir; ayrı bir Python süreci başlatılmaz.

### Windows 64-bit

1. `dist/hdf5-import-windows-x64.oxt` dosyasını **Araçlar → Eklentiler**
   üzerinden kurun ve LibreOffice'i yeniden başlatın.
2. Windows paketi HDF5 okuyucusunu ve bağımlılıklarını içerir; ayrıca Python
   veya `h5py` kurulması gerekmez.

İlk açılışta okuyucunun geçici klasöre çıkarılması birkaç saniye sürebilir.
Paketlenen bileşenlerin lisansları OXT arşivindeki `LICENSES` klasöründedir.

## Derleme

- Linux: `./build.sh --force` iki Linux eklentisini de oluşturur.
- Windows 64-bit: `.\build.ps1 -Python C:\yol\python.exe -Force`
  `dist/hdf5-import-windows-x64.oxt` paketini oluşturur.
