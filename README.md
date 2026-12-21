# LibreOffice Calc eklentileri

Bu depo, LibreOffice Calc için birden fazla eklentiyi ve gelecekte eklenecek
eklenti projelerini barındırır. Şu an sunulan eklenti, Calc menüsünden bir HDF5
dosyasındaki veri kümesini seçip yeni bir çalışma kitabına aktarır. Kaynak dosya
değiştirilmez.

**HDF5 → Radiation Pattern'i Frekansa Göre İçe Aktar** çeşidi,
`/Radiation Pattern/Radiation Pattern` veri kümesini frekans eksenindeki her
değer için ayrı bir sekmeye aktarır. Sekme adları frekans değerlerinden
üretilir ve GHz cinsinden gösterilir. Boyut indeksleri (`[index]`) sekmelere
aktarılmaz; koordinat ölçekleri ve veri değerleri tutulur. Frekans sekme
başlığında gösterildiğinden ayrıca sütun olarak tekrarlanmaz. Öznitelikler ortak
bir `Attributes` sekmesinde tutulur.

## Kurulum (Linux)

1. LibreOffice'in Python ortamında `h5py` ve NumPy bulunduğundan emin olun.
   Dağıtımınızın paket yöneticisiyle
   veya `python3 -m pip install --user -r requirements.txt` komutuyla kurabilirsiniz.
2. Calc'ta **Araçlar → Eklentiler** üzerinden `dist/hdf5-import-linux.oxt` dosyasını
   kurun ve LibreOffice'i yeniden başlatın.
3. Calc'ta **HDF5 → HDF5 İçe Aktar** menüsünden dosyayı ve veri kümesini seçin.

HDF5 okuyucusu, LibreOffice'in zaten çalıştığı Python ortamına eklenti içinden
yüklenir; ayrı bir Python süreci başlatılmaz.

## Kurulum (Windows 64-bit)

1. Calc'ta **Araçlar → Eklentiler** üzerinden
   `dist/hdf5-import-windows-x64.oxt` dosyasını kurun ve
   LibreOffice'i yeniden başlatın.
2. Calc'ta **HDF5 → HDF5 İçe Aktar** menüsünden dosyayı ve veri kümesini seçin.

HDF5 okuyucu ve bağımlılıkları pakete dahildir; ayrıca Python veya h5py kurulumu
gerekmez. LibreOffice'in kendi Python ortamı değiştirilmez. İlk açılışta okuyucunun
geçici klasöre çıkarılması birkaç saniye sürebilir.
Paketlenen bileşenlerin lisansları OXT arşivindeki `LICENSES` klasöründedir.

## Geliştiriciler için derleme

Bu depo birden fazla Calc eklentisini barındıracak şekilde düzenlenmiştir.
Derlenen eklenti paketleri kökteki `dist/` klasöründe tutulur ve Git tarafından
izlenmez. Aşağıdaki betikler şu anki HDF5 eklentisini oluşturur; yeni eklentiler
eklendiğinde onların paketleri de `dist/` altına yerleştirilmelidir.

### Windows'ta OXT oluşturma

Windows'ta 64-bit Python ortamına `pip install -r requirements-build.txt` ile
derleme bağımlılıklarını kurun. `.\build.ps1 -Python C:\yol\python.exe` ile OXT
oluşturun; çıktı `dist/hdf5-import-windows-x64.oxt` olur. Mevcut çıktının
üzerine yazmak için `-Force` ekleyin. Python yalnızca derleme için gereklidir.
Bu paket Windows x64 içindir; diğer işletim sistemleri için ayrı derleme ve
doğrulama gerekir.

### Linux'ta OXT oluşturma

Linux'ta `./build.sh` komutunu çalıştırın. OXT dosyası
`dist/hdf5-import-linux.oxt` olarak oluşturulur; mevcut çıktının üzerine yazmak
için `./build.sh --force` kullanın. Okuyucu, OXT içindeki Python modülü olarak
Calc çalışırken içe aktarılır.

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
