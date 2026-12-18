# LibreOffice Calc HDF5 içe aktarıcı

Calc menüsünden bir HDF5 dosyasındaki veri kümesini seçip yeni bir çalışma
kitabına aktarır. Kaynak dosya değiştirilmez.

## Kurulum (Windows 64-bit)

1. Calc'ta **Araçlar → Eklentiler** üzerinden `hdf5-import-windows-x64.oxt` dosyasını kurun ve
   LibreOffice'i yeniden başlatın.
2. Calc'ta **HDF5 → HDF5 İçe Aktar** menüsünden dosyayı ve veri kümesini seçin.

HDF5 okuyucu ve bağımlılıkları pakete dahildir; ayrıca Python veya h5py kurulumu
gerekmez. LibreOffice'in kendi Python ortamı değiştirilmez. İlk açılışta okuyucunun
geçici klasöre çıkarılması birkaç saniye sürebilir.
Paketlenen bileşenlerin lisansları OXT arşivindeki `LICENSES` klasöründedir.

## Geliştiriciler için derleme

Windows'ta 64-bit Python ortamına `pip install -r requirements-build.txt` ile
derleme bağımlılıklarını kurun. `.\build.ps1 -Python C:\yol\python.exe` ile OXT
oluşturun; mevcut çıktının üzerine yazmak için `-Force` ekleyin. Python yalnızca
derleme için gereklidir. Bu paket Windows x64 içindir; diğer işletim sistemleri
için ayrı derleme ve doğrulama gerekir.

## Aktarım düzeni ve sınırlar

`Data` sayfasında her eleman bir satırdır. Her boyutun sıfırdan başlayan
indeksi, varsa ilk bağlı boyut ölçeğinin değeri ve veri değeri bulunur.
Karmaşık sayılar gerçek/sanal, compound türler alan başına ayrı sütun olur.
Örnek dosyadaki `Radiation Pattern` için dört indeks, dört eksen değeri ve
`re`/`im` sütunları oluşturulur. `Attributes` sayfasında dosyadaki nesnelerin
öznitelikleri nesne yolu, ad ve değer olarak yer alır; diziler JSON metnidir.
Nesne referansları hedef yoluna dönüştürülür; bölge referansları desteklenmez.
Büyük tamsayılar hassasiyeti
korumak için metin olarak aktarılır. Dış/soft bağlantılar taranmaz.

Veri kümesi Calc satır veya sütun sınırını aşarsa ya da desteklenmeyen bir
değer içerirse hata gösterilir; sessizce kırpılmaz. Büyük veri kümeleri
zaman ve bellek gerektirebilir. Mevcut çalışma kitabı değiştirilmez; sonucu
istenen biçimde ayrıca kaydedin.
