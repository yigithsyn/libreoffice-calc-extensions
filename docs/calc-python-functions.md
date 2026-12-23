# Python Calc işlevleri

Bu eklenti PyCalc'in dört işlevini Calc'ın işlev sihirbazına ekler:

| Calc işlevi | Açıklama |
| --- | --- |
| `PY_MATH.SQRT(value)` | Negatif olmayan sayının karekökü |
| `PY_MATH.POW(base; exponent)` | Tabanın üs kuvveti |
| `PY_MATH.SIN(value)` | Radyan cinsinden açının sinüsü |
| `PY_NUMPY.LINSPACE(start; stop; num)` | Dikey dizi olarak eşit aralıklı değerler |

`LINSPACE` için `num` pozitif bir tam sayı olmalıdır. Tek değer istendiğinde
başlangıç değeri döndürülür. NumPy, LibreOffice'in Python ortamında varsa
kullanılır; yoksa aynı aralık Python standart kütüphanesiyle hesaplanır.

Örneğin `=PY_NUMPY.LINSPACE(1;5;5)` formülü beş değerlik bir dikey dizi
üretir. Sonuçları tek tek hücrelere dökmek için formülü girerken
**Ctrl+Shift+Enter** tuşlarına basın; dizi alanı boş olmalıdır. Normal Enter
ile yalnızca ilk değer görüntülenir.

## Kurulum ve derleme

`dist/calc-python-functions.oxt` dosyasını **Araçlar → Eklentiler** üzerinden
kurup LibreOffice'i yeniden başlatın. Tüm eklentileri derlemek için
`./build.sh --force` veya Windows'ta `.\build.ps1 -Force` komutunu kullanın.
PyCalc arayüzünün UNO tür kaydını üretmek için LibreOffice SDK'daki
`unoidl-write` gereklidir. SDK otomatik bulunamazsa `LIBREOFFICE_PROGRAM_DIR`
ve `LIBREOFFICE_SDK_BIN` ortam değişkenlerini ayarlayın.
