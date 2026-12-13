<p align="center"><img src="assets/logo.svg" alt="zoink logosu" width="96" height="96"></p>

# zoink

> **Linki yapıştır. Zoink'la.**

`zoink-app.vercel.app` artık bir **tanıtım (landing) sitesi**dir: kökteki `index.html` + `style.css`, Android ve Windows uygulamalarını tanıtır. Eski tarayıcı indirme arayüzü (URL formu, sonuç kartı, proxy seçici, format ızgarası, kuyruk/playlist/geçmiş bölümleri ve `app.js` indirme mantığı) kaldırıldı; sayfa artık yalnızca `landing.js` yükler (footer yılı). Backend ile Android (`android/`) ve Windows (`desktop/`) iskeletleri bu dönüşümden etkilenmedi; aşağıdaki eski web/backend bölümleri dondurulmuş başvurular olarak durur.

İndirme butonları GitHub Release **v0.1.0** asset'lerine bağlanır:

- **Android APK:** https://github.com/synxeren2/zoink/releases/download/v0.1.0/zoink-android-v0.1.0-debug.apk
- **Windows kurulumu:** https://github.com/synxeren2/zoink/releases/download/v0.1.0/zoink-windows-v0.1.0-setup.exe (121 MB · Windows 10/11)
- **Sürüm sayfası:** https://github.com/synxeren2/zoink/releases/tag/v0.1.0

> **Dürüst not:** v0.1.0 erken bir sürümdür. Android (Faz A) ve Windows (Faz C) arayüz iskeletleri yayımlandı; indirme motorları (Faz B/C) geliştirme aşamasındadır. Sitedeki özellik kartları bu yüzden "Geliştiriliyor" / "Yakında" rozetleri taşır.

## Sitede neler var

- **Hero:** CSS ile kurulmuş telefon + Windows pencere mockup'ları (PNG yerine HTML div'leriyle; Android `ZoinkApp` ana ekranı ve `desktop/ui` iskeletiyle aynı metin ve düğmeler: Yapıştır / Analiz Et, Video/Ses/Altyazı/Kapak çipleri, Ana/Kuyruk/Geçmiş navigasyonu; Windows'ta maskot, pasif bağlantı alanı, "Araçları kontrol et" ve pinli araç satırları — yt-dlp `2026.12.12`, ffmpeg `N-129927-g09108af8f4`)
- **Özellikler:** Kuyruk & Playlist, Altyazı & Kapak, Sunucusuz çalışır, Açık kaynak kartları (her birinde durum rozeti)
- **Ekranlar:** Ana analiz / Kuyruk boş / Geçmiş boş telefon mockup'ları ve ayrı geniş Windows araç-kontrol kartı
- **İndirme (CTA):** maskot pozu + iki platform butonu + GitHub ve sürüm sayfası bağlantıları
- **Şartlar:** `#terms` details bölümü aynen korundu (telif iletişim adresindeki PLACEHOLDER notu dahil)

Mockup yaklaşımı: gerçek cihaz ekran görüntüsü yerine CSS mockup'ları kullanıldı (kullanıcının telefonu `adb devices` çıktısında görünmedi); ayrıntılar [`assets/screenshots/README.md`](assets/screenshots/README.md) içindedir.

## Yerel önizleme

Landing statik bir sitedir; kök dizinde:

```bash
npx serve .
# veya
python -m http.server 5173
```

Sonra tarayıcıdan http://localhost:5173 adresini açın.

Backend (dondurulmuş referans; landing sayfası kullanmaz):

```bash
pip install yt-dlp
python backend/server.py
```

## Toplu indirme kuyruğu ve playlist (Faz 2)

Kuyruk ve playlist seçim ekranı **yalnızca yerel sunucuyla** (`python backend/server.py`, job sistemi) çalışır; tarayıcıdan doğrudan yöntem yalnızca tekil indirmede kullanılır.

- **Tek videoyu kuyruğa ekleme:** Video analiz edip format seçtikten sonra sonuç kartındaki **+ Kuyruğa ekle** butonu, o anki videoyu ve seçili formatın kopyasını (tür/uzantı/kalite/bitrate) kuyruğa ekler. O anki proxy seçimi de öğeye snapshot'lanır (toplu ve playlist eklemelerinde de); kuyruk başlatılırken yalnızca **Alternatif sağlayıcı** snapshot'lı video/ses öğeleri `forceProvider:true` ile gönderilir.
- **Toplu ekleme:** "Kuyruk" bölümündeki kutuya her satıra bir YouTube linki yapıştırıp **Listeyi ekle**ye basın. Geçersiz satırlar sayılıp bildirilir; aynı video iki kez eklenmez. Başlıklar yerel sunucu varsa `/api/info` ile (paralel) alınır, küçük resimler `i.ytimg.com`'dan gelir.
- **Başlatma:** **Kuyruğu başlat** önce `/api/health` kontrolü yapar. Sunucu yoksa öğeler kaybolmaz; ekranda başlatma komutu (`python backend/server.py`) gösterilir. Sunucu varsa bekleyen öğelerin hepsi `POST /api/jobs` ile sunucuya gönderilir (eşzamanlılık sınırı sunucuda) ve arayüz tek bir zamanlayıcıyla (800 ms) işleri izler: ilerleme çubuğu, hız/ETA, hazır olunca tek kez bildirim + **İndir** butonu.
- **Öğe kontrolleri:** İndir (hazır olunca), İptal (başlamış işte sunucuda DELETE, başlamamışta yerel kaldırma), Kaldır ve hata durumunda **Tekrar dene**.
- **Playlist:** `watch?v=...&list=...` veya `playlist?list=...` linki analiz edildiğinde yerel sunucu `/api/info` ile playlisti listeleirse seçim paneli açılır (varsayılan tümü seçili; "Tümünü seç" / "Hiçbirini seçme" butonları ve kırpma uyarısı). **Seçilenleri kuyruğa ekle**, öğeleri Video/Ses modunuzdaki varsayılan formatla kuyruğa ekler. Sunucu yoksa `v=` içeren linkler eski tekil-video akışına düşer.

## Altyazı, kapak görseli ve çoklu site (Faz 3)

- **İndirme türleri:** Üstteki mod sekmelerine **Altyazı** ve **Kapak** eklendi. Altyazı kartı `.srt`, kapak kartı `JPG` üretir; ikisi de tekil indirmede ve kuyrukta her zaman yerel sunucu **job** akışıyla iner (`POST /api/jobs` → polling → hazır olunca indirme bağlantısı). Proxy seçici bu türlerde yok sayılır; sunucu yoksa net hata gösterilir.
- **Altyazı dili:** Sabit varsayılan altyazı dili deseni *Türkçe+İngilizce* (`tr.*,en.*`) kullanılır. Eski kayıt varsa `settings.subtitleLang` loadSettings merge'iyle geçerli kalır; kart etiketi ve kuyruk işi (`subtitleLang` alanı) bunu kullanır. Backend tarafında yt-dlp `--write-subs --write-auto-subs --sub-langs <dil> --convert-subs srt` çalıştırır (ek olarak `--sub-format srt/best` ile doğrudan `.srt` denenir). Eşleşen altyazı yoksa iş `error` olur ve mesajda "altyazı bulunamadı" + yt-dlp'nin ilgili satırı yazar.
- **Kapak görseli:** `--write-thumbnail --convert-thumbnails jpg`. Dönüşüm ffmpeg isterse ve ortamda yoksa yt-dlp'nin ürettiği orijinal görsel (örn. `.webp`) hata verilmeden hazır işaretlenir; ffmpeg kuruluysa `.jpg` iner.
- **Çoklu site:** YouTube linki değilse arayüz, yerel sunucudaki `/api/info?url=<ham url>` ile analizi dener (health kontrolü + zaman aşımı). Başarılıysa sonuç kartı başlık/yükleyici/süre/kapak ile aynı şekilde açılır; YouTube dışı içerikte tarayıcıdan-doğrudan ve Cobalt dalları çalışmaz — proxy seçimi ne olursa olsun yalnızca yerel sunucu (job) yolu kullanılır ve bu not ekranda belirtilir. Desteklenen siteler = yt-dlp'nin desteklediği siteler (1000+ site: Vimeo, SoundCloud, TikTok, Instagram, X vb.; bazıları site tarafında bot/giriş duvarına takılabilir, o zaman hata mesajında yt-dlp nedeni görünür). Geçmiş kayıtları artık `thumb` saklar; eski kayıtlar ytimg şablonuyla aynen açılır.
- **SSRF koruması (`validate_url`, tek nokta):** jobs/info/legacy download uçlarının hepsi aynı fonksiyonu kullanır. Herhangi **http/https** URL kabul edilir; şema yok/yanlışsa, hostname yoksa veya adres yerel/özel ise reddedilir (`localhost`, `*.local`, literal `127.0.0.0/8`, `10/8`, `192.168/16`, `172.16–31`, `::1`). Şema artık zorunludur (ön yüz YouTube linklerini zaten `https://` ile normalize eder). YouTube akışları (info, video/ses job'ları, legacy download, sessiz-video koruması) regresyonsuz korundu.

## Herkese açık yayın sertleştirmesi (Faz 4)

Public yayın öncesi backend şu korumalarla gelir (tümü env ile ayarlanır; ayrıntılar [`backend/README_BACKEND.md`](backend/README_BACKEND.md)):

- **IP başına hız limiti:** `POST /api/jobs` için `RATE_LIMIT_PER_MINUTE` (varsayılan 10/dk), `GET /api/info` için `RATE_LIMIT_INFO_PER_MINUTE` (varsayılan 30/dk). Aşımda **429** + “Çok fazla istek gönderdiniz, bir dakika bekleyip tekrar deneyin.” Sayaçlar bellekte tutulur, loglanmaz/kalıcı saklanmaz ve periyodik budanır. İstemci IP'si, `TRUST_PROXY=1` ise `X-Forwarded-For`'un ilk adresinden, değilse soket peer adresinden alınır.
- **Süre sınırı:** `MAX_DURATION_SECONDS` (varsayılan 10800 = 3 saat, 0 = sınırsız) video/audio job'larında `--match-filter "duration <= <sn>"` olarak uygulanır (subtitle/thumbnail'da uygulanmaz). Aşımda iş hatası: “Video süre sınırını aşıyor (en fazla … dakika)”.
- **Boyut sınırı:** `MAX_FILE_MB` varsayılanı **2048 (2 GB — public için önerilen)**; `0` ile sınırsız yapılabilir. `--max-filesize` bağlantısı korunur; aşımda “Dosya boyutu sınırını aşıyor …”.
- **Şartlar bölümü:** Footer'daki Şartlar/Gizlilik/Hakkında bağlantıları artık canlı bir `<details id="terms">` bölümüne gider (kişisel kullanım, telif sorumluluğu, 15 dk TTL ile silinme, kötüye kullanımda kısıtlama, “olduğu gibi” hizmet, DMCA/telif bildirimi ve gizlilik kısa notu). **Önemli:** Bölümdeki `telif@ornek-site.com` adresi açık bir PLACEHOLDER'dır — yayın öncesi gerçek telif bildirim adresinizle değiştirin (gerçek olmayan adres uydurmayın; site sahibi adresi kendisi yazmalıdır).
- **Bant genişliği/maliyet uyarısı:** İndirmeler sunucunuzun bant genişliğini harcar; limitsiz açık sunucu maliyetlidir, limitler bu yüzden vardır ve gevşetilmemelidir. Captcha yoktur; dağıtık saldırı koruması ters vekil/CDN'e kalır.

### Ortam değişkenleri (FINAL tablo)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `PORT` | `8000` | Sunucu portu |
| `MAX_CONCURRENT` | `3` | Aynı anda çalışan job sayısı |
| `MAX_QUEUE` | `50` | Kuyruk sınırı; doluysa `POST /api/jobs` → 429 |
| `JOB_TTL_MINUTES` | `15` | İş kaydı/dosyalarının yaşam süresi (sonra silinir) |
| `MAX_FILE_MB` | `2048` | 2 GB (public önerisi); `0` = sınırsız |
| `MAX_PLAYLIST_ITEMS` | `50` | Playlist yanıtında azami öğe |
| `MAX_DURATION_SECONDS` | `10800` | 3 saat; `0` = sınırsız; video/audio'da `--match-filter` |
| `RATE_LIMIT_PER_MINUTE` | `10` | IP başına dakikada job açma sınırı; aşımda 429 |
| `RATE_LIMIT_INFO_PER_MINUTE` | `30` | IP başına dakikada info sınırı; aşımda 429 |
| `TRUST_PROXY` | *(kapalı)* | `1` = IP'yi `X-Forwarded-For`'dan al (nginx gerisinde şart) |
| `PROVIDER_FALLBACK` | `1` | `0` = alternatif sağlayıcı fallback'ini **ve zorla sağlayıcı modunu** (`onlyProvider`/`forceProvider`) tamamen kapatır |
| `YOINKTOOLS_BASE_URL` | `https://yoink.tools` | Alternatif sağlayıcı temel adresi |

### VPS'te yayınlama (Ubuntu özeti)

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-venv ffmpeg nginx
python3 -m venv /opt/zoink-venv
sudo /opt/zoink-venv/bin/pip install -U yt-dlp
sudo mkdir -p /opt/zoink && sudo cp -r . /opt/zoink/   # proje kökü
sudo chown -R www-data:www-data /opt/zoink
```

systemd (`/etc/systemd/system/zoink.service`):

```ini
[Unit]
Description=zoink backend
After=network.target
[Service]
Type=simple
WorkingDirectory=/opt/zoink/backend
ExecStart=/opt/zoink-venv/bin/python /opt/zoink/backend/server.py
Restart=on-failure
RestartSec=3
Environment=PORT=8000
Environment=TRUST_PROXY=1
Environment=RATE_LIMIT_PER_MINUTE=10
Environment=RATE_LIMIT_INFO_PER_MINUTE=30
Environment=MAX_FILE_MB=2048
Environment=MAX_DURATION_SECONDS=10800
User=www-data
[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now zoink
```

nginx ters vekil (`proxy_read_timeout` uzun indirmeler için; `X-Forwarded-For` ile gerçek IP backend'e ulaşır, `TRUST_PROXY=1` bu yüzden gerekir):

```nginx
server {
    listen 80;
    server_name ornek-site.com;
    proxy_read_timeout 600s;
    proxy_send_timeout 600s;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Güvenlik notları: **8000 portunu firewall'da yalnızca vekile/yerel erişime açın** (dışarıya yalnızca 80/443); yt-dlp'yi güncel tutun; ffmpeg kurulu olsun. Tam adımlar ve tüm env açıklamaları: [`backend/README_BACKEND.md`](backend/README_BACKEND.md) → “Canlı yayın rehberi (VPS, Ubuntu örneği)”.

## Backend API sözleşmesi

| Metot | Yol | Açıklama |
|---|---|---|
| `GET` | `/api/health` | Backend durum kontrolü |
| `GET` | `/api/download?url=&format=&quality=&audioBitrate=[&onlyProvider=1]` | Videoyu/sesi indirir (legacy). `url`: http/https herkese açık link (YouTube dahil), `format`: `mp4`/`mp3` vb., `quality`: çözünürlük, `audioBitrate`: MP3 bitrate'i; `onlyProvider=1` yt-dlp'yi atlayıp alternatif sağlayıcıyı zorlar |
| `GET` | `/api/info?url=` | Tek video bilgisi veya playlist öğe listesi (`type:"playlist"`); YouTube dışı sitelerde de aynı sözleşme |
| `POST` | `/api/jobs` | İş açar: `{url, kind:"video"\|"audio"\|"subtitle"\|"thumbnail", format:"mp4"\|"webm"\|"mp3", quality, audioBitrate, subtitleLang, forceProvider}` → 201 iş kaydı (`subtitleLang` yalnızca subtitle işinde; `forceProvider:true` yalnızca YouTube video/ses'te yt-dlp'yi atlar) |
| `GET` | `/api/jobs/{id}` | İş durumu: `queued\|downloading\|processing\|ready\|error\|cancelled`, ilerleme/hız/ETA |
| `GET` | `/api/jobs/{id}/download` | Hazır dosyayı indirir (tekrar indirilebilir) |
| `DELETE` | `/api/jobs/{id}` | İşi iptal eder |

## Dosya yapısı

```
youtube-indir/
├── index.html          # landing (tanıtım sitesi)
├── style.css
├── landing.js          # yalnızca footer yılı (eski app.js kaldırıldı)
├── backend/
│   └── server.py       # dondurulmuş referans
├── assets/
│   ├── favicon.svg
│   ├── logo.svg
│   ├── mascot.svg
│   └── screenshots/    # CSS mockup notu (gerçek screencap yoksa bkz. README.md)
└── docs/
```

## Sorun giderme

- **`yt-dlp` bulunamadı:** `pip install yt-dlp` çalıştırın, gerekirse terminali yeniden başlatın.
- **Port dolu (8000):** Portu kullanan uygulamayı kapatın veya `server.py` içindeki portu değiştirin.
- **CORS / API key hatası:** Tarayıcıdan doğrudan API çağrısı yapmayın; `python backend/server.py` ile yerel backend'i kullanın.
- **Altyazı bulunamadı:** Videoda istenen dilde altyazı yoksa iş hata verir (mesajda yt-dlp satırı görünür). Varsayılan dil deseni Türkçe+İngilizcedir.
- **Kapak .webp indi:** Ortamda ffmpeg yoksa kapak JPG'ye çevrilemez; orijinal görsel (örn. .webp) aynen indirilir. JPG için ffmpeg kurun.
- **YouTube dışı link açılmıyor:** Çoklu site yalnızca yerel sunucuyla çalışır; `python backend/server.py` çalışmıyorsa başlatın. Bazı siteler bot/giriş duvarı verebilir (hata mesajındaki yt-dlp satırına bakın).

## Android uygulaması (Faz A iskeleti)

`android/` altında Kotlin + Jetpack Compose (Material 3) iskeleti bulunur; ayrıntılar ve pinli sürüm seti [`android/README.md`](android/README.md) içindedir. Bu fazda gerçek indirme motoru yoktur (Faz B). Debug APK, GitHub Actions (`android.yml`) koşusunda **`zoink-android-debug`** artifact'ı olarak üretilir; yerelden derlemek için JDK 17 + Android SDK ile `./gradlew :app:assembleDebug` çalıştırılır.

## Yasal not

Sahibi olmadığınız içerikleri indirmek telif hakkı ihlali olabilir. Bu aracı yalnızca kendi içeriğiniz veya indirme izniniz olan videolar için, kişisel kullanım amacıyla kullanın. Sitedeki şartlar bölümündeki telif iletişim adresi (`telif@ornek-site.com`) bir **PLACEHOLDER**'dır; yayın öncesi gerçek adresinizle değiştirin (bkz. Faz 4 bölümü).
