# zoink-backend

Python stdlib (`http.server`) tabanlı, Flask'sız backend. Port **8000**.

## Çalıştırma

```bash
pip install -r requirements.txt   # yt-dlp
python server.py                  # http://localhost:8000/
```

Sunucu, bir üst klasörü (`youtube-indir/`) statik kök olarak sunar: `/` → `index.html`.
`../` path traversal engellenir.

## Ortam değişkenleri (FINAL tablo, Faz 4)

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `PORT` | `8000` | Sunucu portu |
| `MAX_CONCURRENT` | `3` | Aynı anda çalışan job sayısı (fazlası `queued` bekler, FIFO) |
| `MAX_QUEUE` | `50` | Kuyruktaki (`queued`) iş sınırı; doluysa `POST /api/jobs` → 429 |
| `JOB_TTL_MINUTES` | `15` | İş kaydı + dosyalarının yaşayacağı süre; arka plan temizleyici her dakika süresi dolanları siler |
| `MAX_FILE_MB` | `2048` | **Public için önerilen varsayılan: 2048 MB (2 GB).** `>0` ise yt-dlp `--max-filesize <MB>M` bağlanır; aşımda anlaşılır Türkçe hata. `0` = sınırsız (yalnızca güvenilir/kişisel kurulumda) |
| `MAX_PLAYLIST_ITEMS` | `50` | `/api/info` playlist yanıtında dönen azami kayıt sayısı; fazlası kırpılır, `truncated:true` döner |
| `MAX_DURATION_SECONDS` | `10800` | Video/audio job'larında (ve legacy `/api/download`'da) süre sınırı = 3 saat; yt-dlp'ye `--match-filter "duration <= <sn>"` bağlanır. `0` = sınırsız. Subtitle/thumbnail job'larında uygulanmaz. Aşımda iş/yol hatası: “Video süre sınırını aşıyor (en fazla … dakika)” |
| `RATE_LIMIT_PER_MINUTE` | `10` | IP başına `POST /api/jobs` sınırı (kayan 60 sn pencere). `0` = sınırsız. Aşımda **429** + “Çok fazla istek gönderdiniz, bir dakika bekleyip tekrar deneyin.” |
| `RATE_LIMIT_INFO_PER_MINUTE` | `30` | IP başına `GET /api/info` sınırı (daha gevşek). `0` = sınırsız. Aşımda **429** + aynı Türkçe mesaj |
| `TRUST_PROXY` | *(kapalı)* | `1` ise istemci IP'si `X-Forwarded-For` başlığının ilk adresinden alınır (nginx ters vekil gerisinde şart); değilse soket peer adresi. IP'ler yalnızca hız limiti sayacının anahtarıdır: bellekte tutulur, **loglanmaz**, kalıcı saklanmaz, job kayıtlarına yazılmaz |
| `PROVIDER_FALLBACK` | `1` | Alternatif sağlayıcı fallback'i **ve zorla sağlayıcı modu** (`onlyProvider`/`forceProvider`) açık/kapalı. `0` tamamen kapatır (yt-dlp hatası doğrudan iş/yol hatası olur; zorla mod 400 ile reddedilir). Aşağıdaki "Sağlayıcı fallback'i" + "Zorla sağlayıcı modu" bölümlerine bakın |
| `YOINKTOOLS_BASE_URL` | `https://yoink.tools` | Alternatif sağlayıcının temel adresi (tek sabit/env'den gelir; kullanıcı girdisi host'u etkilemez, yalnızca `url` parametresi kullanıcıdandır) |

Hız limiti sayaçları thread-safe sözlükte tutulur; eski kayıtlar her istekte kendi anahtarı için ve TTL temizleyici döngüsünde (`prune_rate_limiters`, her dakika) toplu budanır — bellek sızdırmaz.

## API

Hatalar genel olarak JSON: `{"ok": false, "error": "..."}`. CORS: `Access-Control-Allow-Origin: *` (`GET, POST, DELETE, OPTIONS` desteklenir).

### Sağlık

- `GET /api/health` → `{"ok": true, "service": "zoink-backend"}`

### Bilgi (tek video / playlist)

- `GET /api/info?url=<encoded http/https URL>` (Faz 3 çoklu site: YouTube dışı siteler de aynı sözleşme; destek = yt-dlp extractor'ları)
  - Önce `--flat-playlist --dump-single-json --playlist-end 1` ile bakılır; kayıt `_type=playlist` ise playlist yolu, değilse tek video yolu kullanılır.
  - Tek video → `{type:"video", id, title, uploader, channel, duration, thumbnail, webpageUrl, subtitles:[dil kodları], automaticSubtitles:[dil kodları]}` (yalnızca dil kodları döner, ağır format listesi dönmez).
  - Playlist → `{type:"playlist", id, title, entries:[{id,title,duration,url,thumbnail}], truncated}`; `MAX_PLAYLIST_ITEMS` ile kırpılır.
  - Timeout 60 sn. Başarısızlıkta 502 (+ yt-dlp hata özeti), yt-dlp yoksa 503, geçersiz URL'de 400. IP başına `RATE_LIMIT_INFO_PER_MINUTE` aşılırsa **429** + Türkçe hız limiti mesajı (Faz 4).
  - URL doğrulama tek noktadadır (`validate_url`, jobs/info/legacy download hepsi kullanır): şema zorunlu http/https, hostname şart; `localhost`, `*.local` ve literal özel/yerel IP aralıkları (127/8, 10/8, 192.168/16, 172.16/12, 169.254/16, ::1) SSRF korumasıyla reddedilir.

### Job (iş) sistemi — Faz 1

Yaşam döngüsü: `queued → downloading → processing → ready` (hata: `error`, iptal: `cancelled`).
İlerleme, yt-dlp subprocess stdout'undaki `[download]` satırlarından (yüzde/hız/eta) ayrıştırılır;
birleştirme/post-processing satırlarında durum `processing` olur. Final dosya, glob tahminiyle değil
`--print after_move:...%(filepath)s` çıktısıyla yakalanır (ara dosyalar `.f396/.f140` karışmaz).
İptal, çalışan subprocess terminate/kill edilerek yapılır.

- `POST /api/jobs` — JSON gövde: `{url, kind:"video"|"audio"|"subtitle"|"thumbnail", format:"mp4"|"webm"|"mp3", quality:"1080"|"720"|"480"|"360", audioBitrate:"320"|"128", subtitleLang, forceProvider}`
  (`format` varsayılan: video→`mp4`, audio→`mp3`; `quality` varsayılan `720`, `audioBitrate` varsayılan `320`. `subtitleLang` yalnızca subtitle işinde; varsayılan `"tr.*,en.*"`, örn. `"en.*"`. Opsiyonel `forceProvider:true` zorla sağlayıcı modudur — aşağıya bakın.)
  - Yanıt **201**: `{id, status:"queued", progress, speed, eta, title, filename, error, kind, url, createdAt}` (`id` = uuid4 hex).
  - `kind:"subtitle"` (Faz 3): `--skip-download --write-subs --write-auto-subs --sub-langs <subtitleLang> --sub-format srt/best --convert-subs srt`; final `.srt` hazır olur. Altyazı bulunamazsa iş `error` olur, mesaj "altyazı bulunamadı" + ilgili yt-dlp satırını içerir. ffmpeg yoksa ve doğrudan .srt yoksa dahili VTT→SRT yedeği devreye girer.
  - `kind:"thumbnail"` (Faz 3): `--skip-download --write-thumbnail --convert-thumbnails jpg`; dönüşüm ffmpeg ister ve yoksa yt-dlp'nin orijinal görseli (örn. .webp) hazır işaretlenir (sessiz hata yok).
  - Not: `--skip-download` işleri `after_move` çıktısı basmaz (canlı testte doğrulandı); final dosya marker tutmazsa tmpdir adaylarından seçilir (subtitle: dil eşleşmesi + .srt önceliği; thumbnail: jpg>png>webp).
  - Playlist URL'si de tek videoya indirgenir (`--no-playlist`). Kuyruk doluysa **429**, yt-dlp yoksa **503**. IP başına `RATE_LIMIT_PER_MINUTE` aşılırsa da **429** + “Çok fazla istek gönderdiniz, bir dakika bekleyip tekrar deneyin.” (Faz 4; iki 429 sebebi de aynı mesaj alanında döner). Video/audio işlerinde `MAX_DURATION_SECONDS` aşılırsa iş `error` olur: “Video süre sınırını aşıyor (en fazla … dakika)”; `MAX_FILE_MB` aşılırsa “Dosya boyutu sınırını aşıyor (en fazla … MB)”.
- `GET /api/jobs/{id}` → `{id, status, progress (0-100 float|null), speed, eta, title, filename, error, kind, url, createdAt}`; yoksa 404.
- `GET /api/jobs/{id}/download` — `ready` ise dosyayı `Content-Disposition: attachment` (`filename` + UTF-8 `filename*`) ile gönderir, dosyayı **silmez** (TTL siler; aynı iş tekrar indirilebilir). Hazır değilse **409** JSON.
- `DELETE /api/jobs/{id}` — çalışan subprocess'i terminate eder (gerekirse kill), durumu `cancelled` yapar, dosyaları temizler. Çalışmayan işte de kaydı `cancelled` işaretler. Yanıt **200**: `{"ok": true, "id": ..., "status": "cancelled"}`.

Video format zinciri (legacy senkron yolla aynı sessiz-video koruması): ffmpeg varsa
`bestvideo[height<=Q]+bestaudio` birleştirmesi → sesli muxed `best[height<=Q][acodec!=none]`;
ffmpeg yoksa yalnızca `acodec!=none` dalları denenir. Zincirde çıplak `bestvideo` son çare yoktur.
Final filepath yakalanamaz ve birden çok ara dosya kalırsa iş `error` olur — sessiz dosya asla gönderilmez.
Audio (mp3): mevcut `-x --audio-format mp3` çıkarım yolu.
Hata durumunda `error` alanı yt-dlp çıktısının son anlamlı satırlarından temizlenmiş (~500 kr) özet içerir.
Subtitle/thumbnail işlerinde progress anlamsızsa `null` kalabilir; `ready` olunca `100.0` yazılır. Çoklu site job'ları da aynı yaşam döngüsünü izler (`validate_url` tek nokta; bkz. /api/info notu). Bilinen sınır: codec/çözünürlük metaverisi bilinmeyen (unknown) doğrudan medya dosyalarında mevcut video format zinciri (ses garantili) `format is not available` hatası verebilir — sessiz video koruması gevşetilmez.

### Legacy senkron indirme (geriye uyumluluk)

- `GET /api/download?url=<encoded>&format=mp4|mp3|webm&quality=1080|720|480|360&audioBitrate=320|128[&onlyProvider=1]`
  - `format` varsayılan `mp4`, `quality` varsayılan `720`, `audioBitrate` varsayılan `320`.
  - yt-dlp ile geçici dosyaya indirir, `Content-Disposition: attachment` ile gönderir, sonra temp dosyayı siler.
  - Video (mp4/webm) için önce `bestvideo[height<=Q]+bestaudio` birleştirmesi, sonra yalnızca sesli (muxed, `acodec!=none`) tek dosya denenir; zincirde çıplak `bestvideo` son çare olarak yoktur, sessiz video asla gönderilmez.
  - **ffmpeg gerekli:** ffmpeg PATH'te yoksa birleştirme dalları atlanır ve yalnızca muxed tek dosya istenir; muxed format da yoksa sessiz dosya yerine JSON hata (500) döner. Normal güncelleme için: `pip install yt-dlp` + ffmpeg kurulu olmalı.
  - Hatalar JSON: `{"ok": false, "error": "..."}` (400 geçersiz URL/format, 503 yt-dlp yok, 500 indirme hatası).
  - URL doğrulaması Faz 3'te legacy yolda da tek `validate_url`'dir: şema zorunlu http/https (şemasız URL artık 400; Faz 1'deki https ekleme kaldırıldı).
  - Faz 4'te legacy yol da aynı süre/boyut sınırlarını uygular (`--match-filter duration <= …` + `--max-filesize …`); aşımda 500 JSON içinde anlaşılır Türkçe mesaj döner. Legacy yolda IP hız limiti uygulanmaz (limitler job/info uçlarındadır); public yayınınızda ön yüzün job yolunu kullanması önerilir.
  - Opsiyonel `onlyProvider=1`: yt-dlp hiç denenmeden doğrudan alternatif sağlayıcıya gidilir (aşağıda "Zorla sağlayıcı modu").

## Sağlayıcı fallback'i (alternatif sağlayıcı)

Ana yol her zaman yt-dlp'dir. yt-dlp **video/audio** işinde başarısız olursa (job'larda `rc!=0` ya da final dosya doğrulaması hatası; legacy `/api/download`'da yalnızca yt-dlp hata/zaman aşımı), iş başına **bir kez** alternatif sağlayıcı (`GET {YOINKTOOLS_BASE_URL}/api/download`, stdlib `urllib` ile) denenir. Kullanıcıya görünen mesajlarda sağlayıcı adı geçmez ("alternatif sağlayıcı"); sağlayıcı da olmazsa iş hatası özgün yt-dlp hatasını korur ve sonuna `alternatif sağlayıcı da olmadı: <sebep>` eklenir.

- **Ne zaman devreye girmez:** subtitle/thumbnail işlerinde **asla**; YouTube dışı URL'lerde (`youtube.com` / `*.youtube.com` / `youtu.be` dışı hostlarda) asla; süre (`MAX_DURATION_SECONDS`) veya boyut (`MAX_FILE_MB`) sınırı reddinde asla (limitler fallback ile aşılamaz). Legacy'de çok-dosya/sessiz koruması (`rc=0` ama birleştirilemedi) fallback'i **tetiklemez**: sessiz dosya "kurtarılmaz", 500 davranışı aynen kalır. Job'larda ise çok-dosya/final-yok/sessiz-final doğrulama hatası fallback'i tetikler; ancak yine de sessiz ara dosya asla gönderilmez — `ready` olabilecek tek dosya, aşağıdaki doğrulamayı geçmiş alternatif dosyadır.
- **Parametre eşlemesi (canlıda doğrulanmış, 11 Ara 2026):** video `format=video&quality=<1080p|720p|480p|360p>&codec=h264&container=mp4` (bizim `1080`→`1080p` vb.; geçersiz kalite **asla** gönderilmez — sağlayıcı geçersizi "best"e düşürüp dev dosya indirebiliyor); `format=webm` için `codec=vp9&container=webm` (360p'de `video/webm` döndürdüğü görüldü) **yalnızca ffprobe kuruluysa** denenir (aşağıya bakın); ses `format=audio&audioFormat=mp3&audioBitrate=<128|320>`. `filename`, başlıktan sanitize edilerek gönderilir.
- **İndirme korumaları:** durum kodu, `Content-Type` (`video/*`/`audio/*`, biçime göre tam eşleşme) ve `Content-Length`/`Content-Range` denetlenir; `MAX_FILE_MB>0` ise sınır aşımında gövde indirilmeden hata verilir (gövde sırasında aşım da durdurulur). Gövde parçacık parça temp dosyaya inerken job `progress`'i yüzde olarak güncellenir (toplam boyut bilinmiyorsa durum `downloading` kalır). Açılış zaman aşımı ~60 sn (sunucu tarafı birleştirme beklemesi), toplam tavan 900 sn. Boyut uyumsuzluğu (eksik inen gövde) hata sayılır.
- **Moov doğrulaması (kritik):** Dosya `ready` olmadan önce doğrulanır; geçemeyen dosya silinir ve kullanıcıya **asla** gitmez. MP4 video: gerçek MP4 kutu ayrıştırması (`struct` ile, ilk/son bölüm taraması değil; `moov>trak>mdia>hdlr` zinciri offset'le gezilir) sonucunda hem `vide` hem `soun` trak handle'ı ve sağlam (dosyayı tam döşeyen) kutu yapısı şarttır. WebM video: `ffprobe` varsa ses akışı varlığı şarttır; `ffprobe` yoksa webm dalı fallback dışıdır (sessiz riski alınmaz). Ses MP3: ID3 başlığı atlanıp MPEG frame senkronu (ya da ID3'siz doğrudan senkron) şarttır; ses MP4/M4A olsaydı `moov`'da `soun` traki istenirdi.
- **Ayarlar:** `PROVIDER_FALLBACK=0` fallback'i tamamen kapatır; `YOINKTOOLS_BASE_URL` sağlayıcı temel adresidir (varsayılan `https://yoink.tools`). Base adres bu tek env/sabitten gelir; kullanıcı girdisi host'u etkilemez (SSRF: sabit base, kullanıcıdan yalnızca `url` parametresi).
- **Risk:** Uç dokümansız ve tek taraflıdır; yarın kapanabilir/değişebilir, kota/hız garantisi yoktur (canlı testte ilk bayt genelde ~1–13 sn, aktarım ~3 MB/s ölçüldü). Bu yüzden yalnızca fallback katmanıdır, ana yol değildir; sorun çıkarsa `PROVIDER_FALLBACK=0` ile kapatıp yt-dlp yoluna dönülebilir.

## Zorla sağlayıcı modu (`onlyProvider` / `forceProvider`)

Ön yüzdeki "Alternatif sağlayıcı (yedek yol)" proxy seçeneği, otomatik fallback'ten ayrı olarak kullanıcının **elle seçebildiği** yoldur. İki uçta da yt-dlp hiç denenmeden doğrudan aynı sağlayıcı yardımcısına (`download_via_alternative_provider` + `validate_alternative_file` doğrulama kapısı) gidilir; otomatik fallback davranışı (yt-dlp hata → bir kez dene) aynen korunur.

- **Legacy:** `GET /api/download?url=…&format=mp4|mp3|webm&quality=…&audioBitrate=…&onlyProvider=1` — başarılıysa mevcut `Content-Disposition: attachment` akışıyla dosya sunulur; hata olursa JSON `{"ok":false,"error":"Alternatif sağlayıcı ile indirme başarısız oldu: …"}` (sağlayıcı markası kullanıcıya gösterilmez).
- **Job:** `POST /api/jobs` gövdesine `"forceProvider": true` eklenir — yt-dlp subprocess'i atlanır, iş `processing → ready/error` hattını mevcut job helper'ıyla izler (`progress` güncellemeleri sağlayıcı indirmesinden gelir). Örn. `{"url":"https://www.youtube.com/watch?v=cECD87asNEo","kind":"video","format":"mp4","quality":"360","forceProvider":true}`.
- **Kısıtlar (400):** yalnızca `kind` video/audio. `subtitle`/`thumbnail` ile (`kind=subtitle`/`thumbnail` veya job gövdesinde) `onlyProvider`/`forceProvider` gelirse **400**. Yalnızca YouTube host'larında (`is_youtube_url`) çalışır; değilse **400** "alternatif sağlayıcı yalnızca YouTube bağlantılarında çalışır". `PROVIDER_FALLBACK=0` ise zorla mod da kapalıdır: **400** "Alternatif sağlayıcı kapalı (PROVIDER_FALLBACK=0); zorla sağlayıcı modu kullanılamaz."
- **Süre/boyut sınırları:** Boyut sınırı (`MAX_FILE_MB`) zorla modda da geçerlidir (sağlayıcının `Content-Length`/`Content-Range` yanıtı gövde inmeden denetlenir, gövde sırasında aşılırsa durdurulur) ve toplam timeout (açılış ~60 sn, gövde tavanı 900 sn) uygulanır. **Süre sınırı (`MAX_DURATION_SECONDS`) zorla modda denetlenemez:** sağlayıcı süre bilgisi vermez, bu yüzden mevcut süre reddi metin deseni (`duration_limit_message()`: "Video süre sınırını aşıyor…") otomatik yt-dlp yolunda aynen korunurken zorla modda süre koruması boyut+timeout sınırlarıyla sınırlıdır (bilinçli sınır). WebM dalı, ses doğrulaması için `ffprobe` yoksa aynen atlanır.

## curl örnekleri

```bash
# Bilgi: tek video ve playlist
curl "http://localhost:8000/api/info?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DdQw4w9WgXcQ"
curl "http://localhost:8000/api/info?url=https%3A%2F%2Fwww.youtube.com%2Fplaylist%3Flist%3DPLlaN88a7y2_qHDbY9eQbuNTAuEJUSEeuu"

# İş aç (mp3) -> 201 {id, status:"queued", ...}
curl -X POST http://localhost:8000/api/jobs \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ","kind":"audio","format":"mp3","audioBitrate":"128"}'

# Altyazı / kapak işleri (Faz 3)
curl -X POST http://localhost:8000/api/jobs -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ","kind":"subtitle","subtitleLang":"en.*"}'
curl -X POST http://localhost:8000/api/jobs -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ","kind":"thumbnail"}'

# Zorla sağlayıcı modu (yt-dlp atlanır; yalnızca YouTube video/ses)
curl -L -o zorla.mp4 "http://localhost:8000/api/download?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DcECD87asNEo&format=mp4&quality=360&onlyProvider=1"
curl -X POST http://localhost:8000/api/jobs -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=cECD87asNEo","kind":"video","format":"mp4","quality":"360","forceProvider":true}'

# Durumu izle / dosyayı indir / iptal et  (<JOB_ID> = POST yanıtındaki id)
curl http://localhost:8000/api/jobs/<JOB_ID>
curl -L -o indirme.mp3 http://localhost:8000/api/jobs/<JOB_ID>/download
curl -X DELETE http://localhost:8000/api/jobs/<JOB_ID>
```

## Canlı yayın rehberi (VPS, Ubuntu örneği) — Faz 4

> Bu sunucu herkese açık yayın için sertleştirildi (hız limiti, süre/boyut sınırları, kuyruk sınırı, TTL). Yine de **bant genişliği uyarısı:** indirme işleri sunucunuzdan YouTube/CDN trafiğini kullanıcılara taşır; limitsiz/korumasız açık sunucu kısa sürede çok bant genişliği harcar ve pahalıya patlayabilir. Limitleri (`RATE_LIMIT_*`, `MAX_CONCURRENT`, `MAX_QUEUE`, `MAX_DURATION_SECONDS`, `MAX_FILE_MB`) bu yüzden gevşetmeyin; trafik/ maliyetinizi izleyin. Dağıtık saldırıya karşı koruma bu uygulamada yoktur (captcha yok) — o katman ters vekil/CDN sağlayıcınıza kalır (aşağıdaki güvenlik notları).

### 1) Paketler

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv ffmpeg nginx
python3 -m venv /opt/zoink-venv          # (önerilen; sistem pip'i kısıtlı olabilir)
sudo /opt/zoink-venv/bin/pip install -U yt-dlp
ffmpeg -version                            # birleştirme (video+ses) için şart
/opt/zoink-venv/bin/yt-dlp --version
```

`yt-dlp` sık güncellenir; extractor'lar kırılınca güncel sürüm gerekir — düzenli `pip install -U yt-dlp` (ve servis restart'ı) yapın.

### 2) Projeyi koyma

```bash
sudo mkdir -p /opt/zoink
sudo cp -r youtube-indir/. /opt/zoink/    # bu repo klasörünün içeriği
sudo chown -R www-data:www-data /opt/zoink
```

Hızlı deneme (env'lerle):

```bash
cd /opt/zoink/backend
PORT=8000 /opt/zoink-venv/bin/python server.py
```

### 3) systemd servisi

`/etc/systemd/system/zoink.service`:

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
Environment=MAX_CONCURRENT=3
Environment=MAX_QUEUE=50
Environment=JOB_TTL_MINUTES=15
Environment=MAX_FILE_MB=2048
Environment=MAX_PLAYLIST_ITEMS=50
Environment=MAX_DURATION_SECONDS=10800
Environment=RATE_LIMIT_PER_MINUTE=10
Environment=RATE_LIMIT_INFO_PER_MINUTE=30
Environment=TRUST_PROXY=1
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now zoink
sudo systemctl status zoink
curl http://127.0.0.1:8000/api/health
```

### 4) nginx ters vekil

`/etc/nginx/sites-available/zoink` (alan adını ve sertifikayı kendinize göre uyarlayın; HTTPS için certbot önerilir):

```nginx
server {
    listen 80;
    server_name ornek-site.com;

    # Uzun indirmeler: varsayılan proxy zaman aşımı yetmeyebilir.
    proxy_read_timeout 600s;
    proxy_send_timeout 600s;
    client_max_body_size 2m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/zoink /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

**`TRUST_PROXY=1` notu:** nginx arkasındayken mutlaka `1` yapın; yoksa tüm kullanıcılar nginx'in IP'si (127.0.0.1) olarak sayılır ve hız limiti herkes için tek kovaya düşer. Doğrudan (vekilsiz) çalıştırırsanız `TRUST_PROXY`'yi boş/kapalı bırakın — istemci `X-Forwarded-For`'u kendi başına gönderip IP'sini taklit edebilir; vekil başlığı yalnızca vekilin eklediği güvenilir zincire dayanır.

### 5) Güvenlik notları

- **8000 portunu herkese açmayın:** firewall'da (örn. `ufw allow from 127.0.0.1 to any port 8000` veya güvenlik grubu kuralı) yalnızca ters vekilin/yakın çevrenin erişimine açın; dış dünya yalnızca 80/443'ten nginx'e gelsin. Backend doğrudan internete açılırsa hız limiti bypass edilebilir ve vekil güvenlik katmanı atlanır.
- yt-dlp'yi **güncel tutun** (`pip install -U yt-dlp` + `systemctl restart zoink`); eski extractor'lar bot engeline takılır.
- ffmpeg kurulu olmalı; yoksa sessiz video koruması muxed format yoksa işi hataya düşürür (dosya gönderilmez).
- `index.html` içindeki şartlar bölümündeki **telif iletişim adresi bir PLACEHOLDER'dır** (`telif@ornek-site.com`): yayın öncesi gerçek DMCA/telif bildirim adresinizle değiştirin (sahte/gerçek olmayan adres bırakmayın).
- Bilinen sınırlılıklar: captcha/bot doğrulaması yoktur; IP hız limiti tek sunucu belleğinde çalışır (çoklu sunucu/restart'ta sayaç sıfırlanır); dağıtık (çok IP'li) saldırı koruması, TLS ve WAF/CDN kararları ters vekil/CDN katmanına aittir.
