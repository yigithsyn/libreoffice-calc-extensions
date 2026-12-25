# Calc IPython Konsolu

IPython Konsolu, Calc kenar çubuğuna yerleşik LibreOffice Python ortamını
kullanmaya yönelik bir panel ekler. Eklenti, harici Python süreci veya C++
derleyicisi gerektirmez.

## Yol haritası

- 0.1.0: Calc kenar çubuğunda IPython paneli.
- 0.2.0: Gömülü Python komut satırı.
- 0.3.0: Komutlarda kullanılan hücreleri otomatik değişken olarak okuma.
- 0.4.0: IPython InteractiveShell entegrasyonu.
- 0.5.0: Komut geçmişi ve otomatik tamamlama.
- 0.6.0: Hücrelere yazma ve aralık işlemleri.
- 0.7.0: Çoklu çalışma sayfası desteği.
- 0.8.0: NumPy ve grafik desteği.
- 0.8.1: Konsolda kısa yardım ve kullanıcı belgesi.
- 0.8.2: Çalışma kitabına yeni sayfa oluşturma.
- 0.8.3: Deneysel, oturumluk bağlı hücre hesapları.
- 1.0.0: Kararlı OXT dağıtımı.

## Kurulum ve ilk kullanım

`dist/calc-ipython-console.oxt` dosyasını **Araçlar → Eklentiler** üzerinden
kurup LibreOffice'i yeniden başlatın. Calc'ta **Görünüm → Kenar Çubuğu** açık
olduğunda IPython panelini seçin. Güncellemeden sonra da LibreOffice'i yeniden
başlatın.

Windows'ta LibreOffice ile gelen yorumlayıcıya gerekli paketleri kurun:

```powershell
& "C:\Program Files\LibreOffice\program\python.exe" -m pip install --user IPython numpy scipy matplotlib
```

LibreOffice farklı bir konuma kuruluysa yolu buna göre değiştirin. Linux'ta
dağıtımın LibreOffice Python ortamına IPython, NumPy, SciPy ve Matplotlib
kurun; yol ve paket yöneticisi dağıtıma göre değişir. IPython yoksa eklenti
bunu konsolda açıkça bildirir; normal Python yorumlayıcısına sessizce geri
dönmez. Paket kurulumundan sonra LibreOffice'i yeniden başlatın.

Komut alanına aşağıdakini yazıp **Enter** veya **Çalıştır** ile gönderin:

```ipython
%calc_yardim
```

Bu magic kısa kullanıcı yardımını çıktı alanına yazar. `%calc_yardim`
eklentiye özgüdür; IPython'un `%pwd`, `%time` ve `%lsmagic` gibi magic
komutları kullanılmaya devam eder. Aynı ad önceden kayıtlıysa üzerine
yazılmaz ve başlangıçta çakışma bildirilir. Komutlar tek satırlık alana
girilir; aşağıdaki çok satırlı örneklerde her satırı ayrı çalıştırın.

## Konsol ve hücreler

0.2.0 sürümünde kenar çubuğundaki **Çalıştır** düğmesiyle LibreOffice'in Python
ortamında kod çalıştırılabilir. İfade sonuçları, `print()` çıktısı ve hatalar
konsol alanında gösterilir. Değişkenler konsol açık kaldığı sürece korunur.
**Temizle** yalnızca görünen çıktıyı siler; Python değişkenlerini sıfırlamaz.
Uzun çıktı satırları panel genişliğine göre görsel olarak alt satıra kaydırılır;
çıktı metnine ek satır sonu eklenmez.
Komut çalıştırıldığında çıktı alanı otomatik olarak son satıra kaydırılır.

0.3.0 sürümünde komutta kullanılan Calc hücreleri aktif sayfadan anlık okunur.
Örneğin `math.sqrt(A3)` her çalıştırıldığında A3'ün o andaki değerini alır;
tüm sayfa önceden Python belleğine aktarılmaz. Yalnızca geçerli Calc A1
adresleri (`A1`–`XFD1048576`) otomatik hücre değişkeni sayılır. Bu isimler
Python oturumu için ayrılmıştır; aynı adlı Python değişkeni hücre değeriyle
yenilenir. Formül hatalı hücre okunursa hata konsola yazılır.

0.4.0 sürümü, komutları IPython `InteractiveShell` üzerinden çalıştırır.
IPython sözdizimi ve magic komutları, hücre değişkenleri, çıktı ve hata
gösterimi aynı oturumda kullanılabilir. İfade sonuçları IPython biçiminde
`Out[n]` önekiyle gösterilir. IPython, LibreOffice ile birlikte dağıtılmadığı
için ayrıca LibreOffice'in Python ortamına kurulmalıdır.

Panelin üstünde kullanılan IPython ve Python sürümleri görünür. Konsol ayrı
bir Jupyter kernel işlemi başlatmaz; IPython, LibreOffice içinde çalışır.
Komutu **Enter** veya **Çalıştır** ile gönderebilirsiniz. Yeni oturumlarda
`math`, `numpy` ve `scipy` adları otomatik içe aktarılır. Eksik ya da
yüklenemeyen bir modül, başlangıçta çıktı alanında hata ayrıntısıyla gösterilir.

## Geçmiş ve tamamlama

0.5.0 sürümünde komut alanındaki **yukarı/aşağı oklar** bu çalışma kitabının
geçmişinde gezinir; aşağı ok sonrasında yazmakta olduğunuz metne dönülebilir.
**Tab**, imleç öncesindeki Python veya IPython ifadesini tamamlar; birden fazla
olasılık varsa ortak kısmı tamamlayıp seçenekleri çıktı alanında gösterir.
**Shift+Tab** ile önceki kontrole geçebilirsiniz.

Çalıştırılan boş olmayan komutlar, hata verseler bile, iki yere kaydedilir:

- Tüm kitapların genel geçmişi kullanıcı ev dizinindeki
  `.calc-ipython/history.jsonl` dosyasına hemen yazılır.
- Kitaba ait geçmiş, kitapta görünür `IPython_Gecmis` sayfasında tutulur.
  Bu ad kullanıcıya ait başka bir sayfada kullanılıyorsa yeni, numaralı bir
  sayfa oluşturulur. Geçmiş sayfasındaki komutlar formül değil metindir.
  Ok tuşları yalnızca açık kitabın geçmişinde gezinir.

Geçmiş sayfası ilk komutta oluşturulur ve kitap değiştirilmiş olarak işaretlenir.
Kitap **otomatik kaydedilmez**; geçmişin kitapta kalıcı olması için kitabı
kaydetmeniz gerekir. Kaydedilmemiş kitaplarda sonradan sayfaları koruyan bir
biçim (örneğin ODS veya XLSX) seçin. Salt okunur kitaplarda ve bilinen tek
sayfalı biçimlerde kitap geçmişi yazılamaz; hata çıktı alanında gösterilir.
Başka bir biçime aktarırken geçmiş sayfasının korunup korunmadığını kontrol edin.
Genel veya kitap geçmişinin yazılması başarısız olsa bile komut çalıştırılır ve
hata bildirilir. Geçmiş dosyası ve sayfası komutları düz metin olarak saklar;
parola veya diğer gizli bilgileri komutlara yazmayın. **Temizle** geçmişi silmez.

## Hücre ve aralık yazma

0.6.0 ile komut satırındaki üst düzey hücre atamaları aktif sayfayı değiştirir:

```python
A1 = 5
B1 = A1 * 2
A1 += 1
write_range("A2:B3", [[1, "metin"], [3, 4]])
read_range("A1:B3")
C1 = "=1+2"                  # metin olarak yazılır
set_formula("C1", "=1+2")    # formül olarak yazılır
```

Bu, önceki sürümlerde yalnızca Python değişkenini değiştiren `A1 = 5`
davranışından farklıdır. Doğrudan hücre ataması komutun üst düzeyinde ve
üst düzey kontrol bloklarında geçerlidir; fonksiyon, sınıf, lambda ve
comprehension içindeki yerel atamalar Python davranışını korur. `exec` ile
üretilen kod için doğrudan hücre ataması desteklenmez. Hücre adı içermeyen
Python değişkenleri eskisi gibi çalışır.

Aralık adresleri aktif sayfada `A1:B3` biçimindedir. `read_range` satır/sütun
sıralı iç içe demet döndürür; `write_range` aynı boyutta iki boyutlu bir
liste veya dizi ister. Satır ve sütun sayıları ve tüm değerler yazmadan önce
doğrulanır. Değerler metin veya sonlu gerçek sayı olmalıdır; boole değerleri,
boş değer olarak `None` ve tam gösterilemeyen büyük tamsayılar reddedilir.
Sayfa veya hücre korumalıysa ya da kitap salt okunursa yazma hatası gösterilir.
Değişiklikleri saklamak için kitabı kaydedin.

### Deneysel bağlı hücre hesapları

Varsayılan davranış tek seferlik hesaplamadır. Oturum için deneysel modu
etkinleştirince, üst düzey tek hedefli hücre atamalarındaki doğrudan hücre
başvuruları izlenir:

```python
live_cells(True)
A1 = math.sqrt(A3)
B1 = A1 * 2
C1 = sheet("Veriler")["A3"] + A1
```

Her satırı ayrı çalıştırın. A3 veya belirtilen diğer sayfadaki A3 değişince
bağlı hücreler yeniden hesaplanır. Doğrudan `A3` başvurusu, atama yapıldığı
sırada aktif olan sayfayı kullanmaya devam eder; sonradan aktif sayfayı
değiştirmek bağı değiştirmez. Hücre dışı Python değişkenlerinin yeniden
hesaplama anındaki değerleri kullanılır, ancak bu değişkenlerin değişmesi
tek başına hesaplamayı tetiklemez.

`live_cells(False)` bütün bağları kaldırır ve normal tek seferlik davranışa
döner. Bağlar yalnızca konsol oturumunda tutulur; oturum sona erdiğinde geri
yüklenmez. Kitap kaydedilirse hücrelerde yalnızca son değerler kalır; bunlar
Calc formülü değildir. Hedef hücrenin Calc'ta farklı bir değerle veya formülle
değiştirilmesi ya da konsolda yeni bir atama yapılması önceki bağını kaldırır.

Bu ilk deney yalnızca üst düzey `A1 = ifade` atamasını, doğrudan hücre
adlarını ve `sheet("Sayfa")["A1"]` biçimindeki sabit sayfa adı ve adresleri
izler. Aralıklar, dinamik adresler, sayfa nesnesi takma adları, lambda ve
comprehension içeren ifadeler desteklenmez; fonksiyonların içinde gizlenen
hücre okumaları bağımlılık olarak izlenmez. `%time` gibi magic komutlarının
içindeki atamalar, `+=`, çoklu hedef ve kontrol bloklarındaki atamalar canlı
bağ oluşturmaz. Yerleşik `sheet` adını değiştirmeyin. Kaynak hücreler Calc
formülü içeremez; aksi durumda hata gösterilir. Hesaplama hatasında eski değer
korunur, konsolda uyarı gösterilir ve aşağı akış hesapları güncellenmez.
Doğrudan bağlı hücreler arasındaki döngüler reddedilir. Sayfa veya satır/sütun
ekleme, silme ve yeniden adlandırma gibi yapısal değişikliklerden önce modu
kapatın ve sonrasında bağları yeniden oluşturun.

Python ifadeleri her güncellemede tekrar çalışır ve yan etkileri tekrarlayabilir;
dosya yazan, hücre değiştiren veya uzun süren fonksiyonları kullanmayın.
Gerçek Calc formülleri gerektiğinde `set_formula` kullanın.

Örneğin tek boyutlu NumPy dizisini bir sütuna yazarken iki boyutlu hâle
getirin; `N` pozitif bir tamsayı olmalıdır:

```python
N = 10
write_range(f"A4:A{3+N}", numpy.linspace(1, 2, N).reshape(-1, 1))
```

## Sayfalar arası erişim

0.7.0 ile aynı çalışma kitabındaki diğer sayfalara, aktif sayfayı değiştirmeden
erişebilirsiniz:

```python
sheet_names()                             # sayfa adları
veri = sheet("Veriler")
veri["A1"] = 5
veri["A1"]
veri.write_range("A2:B3", [[1, 2], [3, 4]])
veri.read_range("A1:B3")
veri.set_formula("C1", "=A1*2")
```

`sheet` tam sayfa adını ister; olmayan bir sayfa için hata verir. Dönen nesne
sayfayı her işlemde adıyla bulur. Sayfa silinir veya yeniden adlandırılırsa eski
adla erişim hata verir; aynı adla başka bir sayfa oluşturulursa nesne o sayfayı
kullanır. Yeniden adlandırmadan sonra yeni adla `sheet` çağırın. Sayfaya özgü işlemler
`read_range`, `write_range` ve `set_formula` için 0.6 kurallarıyla aynıdır.
Tek başına `A1` ve sayfa belirtilmeyen fonksiyonlar her zaman aktif sayfayı
kullanmaya devam eder. Sayfa silme bu arayüzün kapsamı dışındadır.
Kitaptaki görünür geçmiş sayfası da sayfa listesinde yer alır.

### Yeni sayfa oluşturma

```python
yeni = create_sheet("Sonuçlar")
yeni["A1"] = 42
yeni.write_range("A2:B2", [[1, 2]])
```

`create_sheet`, sayfayı bu konsolun çalışma kitabının sonuna ekler ve `sheet`
ile aynı türde bir sayfa nesnesi döndürür; aktif sayfa değişmez. Ad boş veya
metin değilse, aynı ad zaten mevcutsa ya da kitap salt okunursa hata verir.
LibreOffice geçersiz sayfa adlarını veya izin verilmeyen işlemleri de reddedebilir;
hata konsolda gösterilir. Kitap otomatik kaydedilmez: sayfayı korumak için
kitabı ODS gibi çok sayfalı bir biçimde kaydedin.

## Grafik gösterme ve kaydetme

0.8.0 ile Matplotlib figürünü `show_plot(fig)` komutuyla ayrı, yeniden
boyutlandırılabilir bir LibreOffice penceresinde gösterebilirsiniz:

```python
from matplotlib.figure import Figure
fig = Figure()
ax = fig.subplots()
x = numpy.linspace(0, 10, 100)
ax.plot(x, numpy.sin(x))
show_plot(fig)
```

Komut her çağrıldığında figürün o andaki hâlini ayrı bir pencerede gösterir.
Görüntü statiktir; değişikliklerden sonra yeniden `show_plot(fig)` çağırın.
Matplotlib'in etkileşimli yakınlaştırma/kaydırma araç çubuğu yoktur; grafik
çalışma kitabına eklenmez. `show_plot` Matplotlib figürü bekler ve Matplotlib
kurulu değilse hata bildirir. Eklenti, diğer konsolları etkilememek için
`pyplot` arka ucunu veya `plt.show()` davranışını değiştirmez. İsterseniz
`plt.subplots()` ile oluşturduğunuz figürü de `show_plot(fig)` ile
gösterebilirsiniz; `pyplot` grafik durumu Matplotlib tarafından süreç genelinde
paylaşılır. Örnekteki `Figure()` ise pyplot durumuna bağımlı değildir.

Grafik penceresinde kaydetme düğmesi yoktur. Figür nesnesini, örneğin
kullanıcı ana dizinine PNG olarak kaydedebilirsiniz:

```python
from pathlib import Path
fig.savefig(Path.home() / "grafik.png", dpi=150, backend="agg")
```

PDF veya SVG için uygun dosya uzantısını kullanın ve `backend="agg"`
argümanını kaldırın. `PermissionError` durumunda yolun bir klasör değil,
dosya adı içerdiğini, hedef klasöre yazma izninizi ve aynı dosyanın başka bir
uygulamada kilitli olmadığını kontrol edin. Göreli yollar LibreOffice
işleminin çalışma dizinine bağlı olduğundan mutlak yol tercih edin. Mevcut bir
dosya aynı adla kaydedilirse üzerine yazılabilir.

## Sınırlamalar

Komutlar LibreOffice'in arayüz iş parçacığında eşzamanlı çalışır; uzun süren
hesaplamalar Calc arayüzünü geçici olarak yanıt vermez hâle getirebilir.

## Derleme

- Linux: `./build.sh --force`
- Windows: `.\build.ps1 -Python "C:\Program Files\LibreOffice\program\python.exe" -Force`

OXT paketi oluşturmak için IPython veya ek Python paketleri gerekmez.
