# Sesli Okuma

PDF yükle, kitap gibi sesli dinle. Kişisel kullanım için ücretsiz, kendi bilgisayarında çalışan bir sesli kitap okuyucu.

- **PDF temizleme:** üst/alt bilgi ve sayfa numaraları atılır, satır sonu tirelemeleri (`karşı-` + `sındaki`) birleştirilir, sayfa arasında bölünen paragraflar tek parça okunur.
- **Bölümler:** PDF'in içindekiler tablosu varsa ona göre, yoksa büyük puntolu başlıklara göre, o da yoksa 10'ar sayfalık parçalara bölünür.
- **Taranmış PDF:** bilgisayarda [Tesseract](https://github.com/tesseract-ocr/tesseract) kuruluysa metni olmayan sayfalar otomatik OCR ile okunur (Türkçe + İngilizce).
- **Türkçe + İngilizce:** her cümle grubunun dili ayrı tespit edilir, Türkçe kısımlar Türkçe sesle, İngilizce kısımlar İngilizce sesle okunur.
- **Okuyucu:** okunan yer vurgulanır, metne tıklayarak oradan başlatılır, kaldığın yer hatırlanır, 0.8× ile 2× arası hız seçilir, klavye ve kulaklık tuşlarıyla kontrol edilir.
- **MP3 dışa aktarma:** bir bölüm, tüm kitap tek dosya ya da her bölüm ayrı dosya.
- **Düzeltme:** yanlış okunan bir parçaya çift tıklayıp metnini düzeltebilir ya da boşaltıp atlayabilirsin.

## Ses motorları

| Motor | Türkçe kalite | İnternet | Not |
|---|---|---|---|
| **Edge Neural** (varsayılan) | En doğal: `Emel` (kadın), `Ahmet` (erkek) | Gerekir | Microsoft Edge'in "Sesli oku" seslerini [edge-tts](https://github.com/rany2/edge-tts) ile kullanır. Ücretsiz, API anahtarı gerekmez. Resmi bir API değildir; Microsoft bir gün kapatabilir. |
| **Piper** | İyi, biraz robotik | Gerekmez | [Piper](https://github.com/OHF-Voice/piper1-gpl) tamamen çevrim dışı çalışır ve normal bir CPU'da gerçek zamandan hızlıdır. Türkçe sesler: `dfki`, `fahrettin`, `fettah`. Sayılar ve kısaltmalar okunmadan önce yazıya çevrilir (1923 → "bin dokuz yüz yirmi üç"). |

Ayarlar (⚙) menüsünden motoru ve sesleri değiştirebilirsin. İnternet yokken Piper'a geç.

## Kurulum

Gerekenler: Python 3.10 veya üstü.

**Windows:** `scripts\kur.bat` dosyasına çift tıkla, sonra `baslat.bat` ile başlat.

**Linux / macOS:**
```bash
./scripts/kur.sh
./baslat.sh
```

Tarayıcıda http://127.0.0.1:8765 açılır. Sunucu sadece kendi bilgisayarından erişilebilir (127.0.0.1).

Taranmış PDF'ler için (isteğe bağlı): Tesseract'ı Türkçe dil paketiyle kur.
- Windows: [UB Mannheim kurulumu](https://github.com/UB-Mannheim/tesseract/wiki) (kurarken "Turkish" seç, sonra PATH'e ekle)
- macOS: `brew install tesseract tesseract-lang`
- Ubuntu: `sudo apt install tesseract-ocr tesseract-ocr-tur`

## Komut satırından MP3

```bash
python -m app.cli kitap.pdf -o ciktilar --engine edge --voice-tr tr-TR-AhmetNeural --split
python -m app.cli kitap.pdf --engine piper --voice-tr tr_TR-fahrettin-medium --rate 1.1
```

## Kısayollar

`Boşluk` oynat/duraklat · `←` `→` önceki/sonraki parça · metne tıkla: oradan oku · çift tıkla: metni düzelt

## Klasörler

```
app/pdf_extract.py   PDF → temiz paragraflar ve bölümler (PyMuPDF, OCR)
app/text_norm.py     cümle bölme, dil tespiti, Türkçe sayı/kısaltma okunuşu
app/tts/             ses motorları (edge, piper) + MP3 kodlama
app/library.py       kitaplık, ses önbelleği, dışa aktarma
app/server.py        yerel web sunucusu (FastAPI)
app/static/          arayüz
data/                yüklenen kitaplar, ses önbelleği, MP3'ler (git'e girmez)
voices/              Piper ses modelleri (git'e girmez)
```

Testler: `pip install pytest httpx && python -m pytest tests`

## Araştırma notları (Kasım 2026)

**Türkçe destekleyen açık kaynak TTS modelleri**
- **Piper:** hafif, CPU'da hızlı, kolay kurulur. Bu projede çevrim dışı motor olarak kullanılıyor. `dfki` sesinin model kartı CC BY-NC-SA, yani ticari olmayan kullanım içindir. Kişisel kullanımda sorun yok.
- **Coqui XTTS-v2:** Türkçe destekler ve ses klonlayabilir. Ancak ağırdır, rahat kullanmak için GPU gerekir, lisansı ticari olmayan kullanım içindir (CPML).
- **F5-TTS Türkçe ince ayarları** (Karayakar/F5-Turkish MIT, Orkhon-TTS Apache-2.0): kaliteli olabilir ama GPU ister ve henüz deneysel.
- **Yeni ve küçük modeller:** EMA Lightning, FreyaTTS-small (Apache-2.0, CPU'da çalışabiliyor). İleride Piper'ın yerine denemeye değer.
- **Kokoro:** çok iyi bir İngilizce model ama Türkçe desteği yok.
- **facebook/mms-tts-tur:** çalışır ama kalitesi düşük, lisansı ticari olmayan kullanım içindir.

Sonuç: Türkçe'de en doğal ve anlaşılır ses şu an ücretsiz yollar içinde Edge Neural sesleri. Tamamen çevrim dışı en pratik seçenek Piper. İkisi de projede var.

**Benzer açık kaynak projeler (ilham alındı)**
- [ebook2audiobook](https://github.com/DrewThomasson/ebook2audiobook): çok dilli, XTTS/Piper/Fairseq destekli, ağır bir kurulum.
- abogen ve audiblez: Kokoro tabanlı olduğu için Türkçe'de zayıf.
- [epub_to_audiobook](https://github.com/p0n1/epub_to_audiobook): EPUB için, Edge TTS destekli.

Bu proje bunlardan farklı olarak **PDF'e** odaklanıyor (üst/alt bilgi, tireleme, sayfa arası paragraf birleştirme) ve sadece dosya üretmek yerine okurken dinlemeye yarayan bir arayüz sunuyor.

## Telefon sürümü (kurulum gerektirmez)

Adres: **https://owalkerr.github.io/sesli-okuma/** (GitHub Pages, `docs/index.html`). Kaynak `web/sesli-okuma.html`; değiştirdikten sonra `./scripts/build_pages.sh` çalıştır.

Ses seçenekleri:
- **Gemini sesi (varsayılan, çok doğal, ücretsiz):** Google AI Studio'dan kartsız alınan ücretsiz anahtarla (aistudio.google.com/apikey) Gemini'nin ses modelleri kitabı sesli kitap anlatıcısı gibi okur. Metin birkaç dakikalık parçalar halinde seslendirilir; ücretsiz istek hakkı her gün yenilenir, bir model dolunca uygulama sıradakine geçer. Dinlenen parçalar telefonda MP3 olarak saklanır.
- **Microsoft Edge "Sesli oku" (varsayılan, ücretsiz ve sınırsız):** siteyi telefondaki Microsoft Edge uygulamasında aç, kitabı yükle, ayarlardan "Okuma görünümünü aç"a bas, sonra Edge menüsünden "Sesli oku"yu seç. Kitap kaldığın cümleden sonuna kadar Edge'in Türkçe Emel/Ahmet sesleriyle okunur. Anahtar ve kredi gerekmez.
- **ElevenLabs:** çok doğal sesler, kendi API anahtarınla. Ücretsiz planda ayda 10.000 kredi var (Flash v2.5 ile yaklaşık 20 dakika, Multilingual v2 ile yaklaşık 10 dakika okuma). Uygulama kalan krediyi gösterir; dinlenen parçalar telefonda saklanır ve tekrar kredi harcamaz.
- **Google sesi:** Google Cloud Text-to-Speech'in Türkçe Chirp 3 HD sinir ağı sesleri. Kendi API anahtarın gerekir. Anahtar sadece telefonda saklanır. Google'ın ücretsiz kotası ayda 1.000.000 karakter (Chirp 3 HD, Neural2, Studio) ya da 4.000.000 karakter (WaveNet, Standard). Uygulama kullanımı sayar ve güvenli sınıra gelince durur. Dinlenen parçalar telefonda saklanır ve tekrar sayılmaz. Bölümü MP3 olarak indirmek de bu seste çalışır.
- **Claude sesi:** sadece claude.ai artifakt sürümünde (Android Chrome), saatlik kullanım sınırıyla.
- **Telefonun kendi sesi:** her yerde çalışır, daha robotik.

`web/sesli-okuma.html` tek dosyalık bir web uygulaması. PDF telefonun tarayıcısında (pdf.js) okunur ve telefonun kendi Türkçe sesiyle (Web Speech API) seslendirilir. Hiçbir şey sunucuya gönderilmez, kitaplar telefonun tarayıcısında saklanır. Sınırlar: MP3 dışa aktarma ve taranmış PDF (OCR) bu sürümde yok, ses kalitesi telefona yüklü Türkçe sese bağlı.
