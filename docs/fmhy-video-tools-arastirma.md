# FMHY Video Tools — "Video Download" Aday Araştırması ve Canlı Testler

> **Araştırma tarihi:** 11 Aralık 2026. Tüm HTTP sonuçları bu tarihte, tek tek ve adım adım canlı testlerle alındı.
> **Kaynak sayfa:** <https://fmhy.net/video-tools#video-download> (webfetch ile çekildi, bölüm ayrıştırıldı).
> **Test videosu (her adayda aynı):** `https://www.youtube.com/watch?v=cECD87asNEo` — Justice, "Party Down" (162 sn). Bilinen zor örnek: Piped hostları bunda 500 veriyor, YouTube muxed (itag 18) döndürmüyor.
> **Test yöntemi:** Temp klasöründe Python/curl istekleri; adayların kendi ön-yüz JS'lerindeki gerçek API uçları/payload'ları çözülerek kullanıldı. İndirme testlerinde yalnızca `Range` ile ilk 512 KB–2 MB alındı (telifli dosyanın tamamı tekrar indirilmedi), hız ilk bayt sonrası akıştan ölçüldü. MP4 `moov` kutusundaki `trak`/`hdlr` (vide+soun) ve codec imzalarından muxed kararı verildi.
> **Kapsam:** Bu dosya yalnızca araştırmadır; siteye entegrasyon yapılmadı, mevcut hiçbir dosyaya dokunulmadı.

## Sonuç özeti (cECD87asNEo'da ne oldu?)

| Aday | Sonuç |
|---|---|
| **yoink.tools** | ✅ **Muxed çalıştı.** Sunucu tarafında indirip birleştiriyor: video `avc1+mp4a` ve `vp09+mp4a`, 2 trak (moov içinde vide+soun). Ses MP3 de çalıştı (ID3/`Lavf` imzalı ffmpeg çıktısı). Auth/captcha yok; CORS yok (backend yolu gerekir). |
| **OFA Downloader** | ⚠️ Kısmen. Auth'suz `/preview` + `/add` + Socket.IO ilerlemesi çalıştı, iş sunucuda %9–%20'ye ilerledi ama iki denemede de pencere içinde **tamamlanamadı** (proxy retry'ları + takılma). Son indirme linki doğrulanamadı. |
| **AMP4** | ⚠️ Altcha PoW çözülüp iş kuyruğa alındı (200), ancak sonraki denemeler `queues at capacity` (500) verdi; durum yalnızca WebSocket ile alınıyor, indirme doğrulanamadı. Ayrıca captcha'lı (şart dışı). |
| **VideoFK** | ⚠️ Liste çalıştı (CORS `*`), ama yalnızca **adaptive video-only** formatlar (itag 313/401/137…); muxed yok. Linkler üçüncü taraf `twdown.online` üzerinden çözülüyor. |
| **lostnode** | ⚠️ Format listesi (`/formats`) auth'suz çalıştı (adaptive kopyalar + ayrı ses listesi); indirme `POST /download` **428 CAP doğrulaması** istiyor. |
| Diğer canlı denenenler | Cybrox 403 (Turnstile permit), AudioFetcher 403 `verification_required`, vdwn.cloud `get-formats` 400 (sunucu hatası) + indirme 504, Cobalt public instance Turnstile + YouTube servisi kapalı, cobalt.directory instance'ları ön-yüze ait (API değil), 9xbuddy SPA extraction ucu bulunamadı. |

**Bugünün baz ölçümü (bizim yt-dlp, ortamdaki sürüm):** `cECD87asNEo` için format listesinde **itag 18 yok**; yalnızca adaptive video-only (144p itag160 … 2160p itag313/401) ve audio-only (itag140/251…) var. Yani bu videoda sesli dosya ancak **birleştirmeyle** (backend ffmpeg) veya sunucuda birleştiren üçüncü tarafla (yoink gibi) elde edilebilir. Bu, aday puanlamasının merkezindeki sorudur.

## Kategori anahtarı

- **(a)** Web sitesi (sunucu tarafında indirme) · **(b)** API'li servis · **(c)** Tarayıcıda istemci/uzantı · **(d)** Masaüstü uygulaması · **(e)** Self-host/açık kaynak proje · **(f)** Liste/bölüm bağlantısı

## FMHY "Video Download" bölümündeki TÜM adaylar (49 isim)

| İsim | URL | Tür | cECD87asNEo canlı testi | Hız örneği (bu ortam) | Muxed? | Auth / CORS | Bizim sisteme uygunluk |
|---|---|---|---|---|---|---|---|
| YouTube Video Downloaders | https://fmhy.net/social-media-tools#youtube-downloaders | (f) bölüm bağlantısı | — | — | — | — | **Uygun değil** — bu araştırmanın bölümü değil; ayrıca bakılabilir |
| Twitch Video Downloaders | https://fmhy.net/social-media-tools#twitch-downloaders | (f) | — | — | — | — | **Uygun değil** — kapsam dışı |
| Download Managers | https://fmhy.net/file-tools#download-managers | (f) | — | — | — | — | **Uygun değil** — indirme üretmez |
| yt-dlp | https://github.com/yt-dlp/yt-dlp | (e) CLI motoru | ✅ Format listesi alındı (bkz. üstte) | Backend yolu mevcut (hızlı) | ❌ Bu videoda yok; **birleştirme bizde** | Yok / n/a | **Uygun (mevcut)** — zaten asıl yolumuz; aday değil baz |
| YTDL-PATCHED | https://github.com/ytdl-patched/ytdl-patched | (e) yt-dlp fork'u | Test edilmedi (fork) | — | Aynı zincir | Yok | **Kısmen** — yt-dlp ile aynı; ek kazanç belirsiz, bakım riski bizde |
| cobalt | https://cobalt.directory/ , https://cobalt.tools/ | (e) self-host + (a) public instance | ❌ Public: `api.cobalt.tools` POST → 400 `error.api.auth.jwt.missing`, ayrıca `services` içinde **youtube yok**. Directory'deki 15 instance'ın tamamı ön-yüz HTML'i (POST → 405); `api.` alt alanları DNS'siz/404 | — | Self-host'ta evet (sunucuda merge) | Public: Turnstile JWT; CORS `*`. Self-host: ayarlanabilir | **Kısmen (self-host)** — bkz. Öneri 3. Public instance **uygun değil** |
| lostnode | https://dl.lostnode.lol/ | (a) | ⚠️ `GET /formats?u=…` 200 (başlık doğru, adaptive kopyalar + opus/aac ses listesi) fakat `POST /download` → **428 NEEDS_VERIFICATION** (CAP: sha256-pow/instrumentation) | Ölçülemedi | ❌ Listede ayrı; birleştirme doğrulanamadı | CAP doğrulaması var; CORS yok (ACAO yok) | **Uygun değil** — captcha şartı; ayrıca guest limitleri var |
| Cybrox | https://cybrox.pro/ | (a) | ❌ `POST /api/extract` (aynı-origin dahil) → **403 nginx**; frontend `X-Cybrox-Permit` + Turnstile akışı kullanıyor | — | — | Turnstile var; CORS yok | **Uygun değil** — backend'den çağrılamaz (Turnstile) |
| 9xbuddy | https://9xbuddy.com/ , https://9xbuddy.site/ , https://9xbuddy.in/ | (a) | ❌ `GET /process?url=…` yalnızca SPA kabuğu döndürüyor; `POST /process` 404; incelenen JS chunk'larında extraction API ucu bulunamadı | — | — | CORS yok görüldü | **Uygun değil** — doğrulanabilir API yok (dokümansız SPA) |
| Video Download Helper | https://www.downloadhelper.net/ | (c) uzantı | Test edilmedi (uzantı) | — | Uzantı yakalarsa dosyanın kendisi | Uzantı kurulumu gerekir | **Uygun değil** — sunucu/frontend entegrasyonu yok |
| FetchV | https://fetchv.net/ | (c) uzantı | Ana sayfa 200, tarayıcı uzantısı (reklamlı) | — | — | Uzantı gerekir | **Uygun değil** — (c) grubunda kazanç yok |
| MPMux | https://mpmux.com/ | (c) uzantı | Ana sayfa 200, uzantı + AdSense reklamları | — | — | Uzantı gerekir | **Uygun değil** — aynı gerekçe |
| VideoDL | https://github.com/CharlesPikachu/videodl | (e/d) Python kütüphanesi/GUI | Repo incelendi (GitHub API: 3421★, Python, aktif) | — | Kütüphane kendi yolundan | Yok | **Uygun değil** — yt-dlp tabanlı yerel yolun kopyası; backend'e artısı yok |
| VRKA | https://github.com/MaverickRox/VRKA | (d) masaüstü | Repo: 37★, Qt/QML Windows uygulaması | — | Yerel | Yok | **Uygun değil** — masaüstü GUI, sunucuya konamaz |
| NeoDLP | https://neodlp.neosubhamoy.com/ (repo: neosubhamoy/neodlp) | (d) masaüstü | Site yalnızca kurulum paketleri sunuyor; repo 594★ TS, "Seal for Desktop" tabanlı yt-dlp GUI | — | Yerel | Yok | **Uygun değil** — masaüstü; web sunucu yolu değil |
| SCrawler | https://github.com/AAndyProgram/SCrawler | (d) masaüstü | Repo: 2280★ .NET GUI | — | Yerel | Yok | **Uygun değil** — masaüstü GUI |
| you-get | https://you-get.org/ | (e) CLI | Repo: 56841★ Python (eskinin ünlü CLI'ı) | — | Yerel | Yok | **Uygun değil** — yt-dlp'den üstünlüğü yok, YouTube'da zayıf |
| Musvkrobot | https://t.me/musvkrobot | (a) Telegram botu | Test edilmedi | — | — | Telegram oturumu gerekir | **Uygun değil** — bot oturumu programlı çağrılamaz |
| Rip Anything From Anywhere | https://anything.rip/ | (a) | Ana sayfa 200; sayfada Turnstile sitekey (`0x4AAAA…` maskeli) ve yoğun karartılmış JS var; extraction denenmedi (captcha) | — | — | Turnstile var | **Uygun değil** — captcha + dokümansız |
| vdwn.cloud | https://vdwn.cloud/ | (a) | ❌ `POST /api/get-formats` → **400** `"cannot access local variable 'filepath'…"` (kontrol videosu dQw4w9WgXcQ'da da aynı 400). Format tahmini ile doğrudan `POST /api/download` → önce timeout, tekrar 60 sn'de **504** | İlk bayt bile gelmedi (>60 sn) | Doğrulanamadı | CORS `*` (hata yanıtında) ama servis bozuk | **Uygun değil** — çekirdek uç bozuk |
| Parabolic | https://github.com/NickvisionApps/Parabolic | (d) masaüstü GUI | Repo: 7937★ C#, yt-dlp ön-yüzü | — | Yerel | Yok | **Uygun değil** — masaüstü GUI; backend'e artısı yok |
| yoink.tools | https://yoink.tools/ | (a)+(b) | ✅ **Çalıştı.** `GET /api/download?…` 206/200, moov'da 2 trak (vide+soun) | İlk bayt 4,9–13,1 sn (sunucu işlemi+merge), sonrasında ~2,9-3,1 MB/s (1-2 MB parçası) | ✅ **Evet** (avc1+mp4a ve vp09+mp4a) | Auth/captcha **yok**; CORS **yok** (`ACAO: yok`, OPTIONS 405) | **Uygun (backend yolu)** — Öneri 1 |
| AMP4 | https://amp4.cc/ | (a) | ⚠️ Altcha PoW çözüldü (≤420k deneme, 0,2 sn), `POST /convert` 200 ile iş kuyruğa girdi; devam denemeleri 500 `queues at capacity`; durum yalnızca WebSocket, REST status 401/403, `/d/…` 404 (süre dolmuş) | Ölçülemedi | Doğrulanamadı | **Altcha captcha var**; CORS yok | **Uygun değil** — captcha şartı + kapasite sorunu (teknik not Öneri dışı §5) |
| AudioFetcher (MP4) | https://audiofetcher.com/ | (a) | ⚠️ `/api/detect` 200 (video tanıdı), `/api/me` misafir "free" kimliği döndü (günlük MP4 kotası 10, 1080p tavan) ama `POST /api/batches` (mp4 ve mp3) → **403 `verification_required`** | — | İş oluşturulamadı | **Turnstile var**; CORS yok | **Uygun değil** — captcha şartı (ücretli pass duvarı da var) |
| VideoFK | https://www.videofk.com/ | (a) | ⚠️ `GET /search?url=…` 200, başlık doğru, kalite tablosu döndü (2160p…144p video + ayrı ses satırları); linkler `downloader.twdown.online`'a gidiyor, onun `/load_url` ucu (CORS `*`) itag134 googlevideo URL'si çözdü; o URL'e bu ortamdan Range → **403 (IP-bağlı imzalı link)** | Ölçülemedi (403) | ❌ Hayır — adaptive ayrı ayrı | Auth yok; **CORS `*`** (search + twdown) | **Kısmen** — tarayıcıdan liste okunabilir ama muxed yok; yt-dlp'den farkı yok |
| OFA Downloader | https://oneforalldownloader.com/ | (a) | ⚠️ Auth'suz `POST /preview` 200 (format listesi), `POST /add` 200 `items_enqueued:1, remaining_slots:14`, Socket.IO `updated` olaylarıyla ilerleme (%9,1'de takıldı / %20'ye geldi) ama **tamamlanamadı** | Sunucu içi indirme hızı ölçülemedi (bitmedi) | Doğrulanamadı (bitiş dosyası görülmedi) | Auth yok (free tier; supporter imzası opsiyonel); CORS origin'i **yansıtıyor** | **Kısmen** — Öneri 2 (şartlı); paywall'lı tier'lar da var |
| YT-DLP Online | https://ytdlp.online/ | (a) | Gözlem: komut formu + Turnstile script'i + Bearer token'lı hesap sistemi (custom formatlar) | — | Sunucuda yt-dlp çalıştırır (varsayılan komut `bestvideo+bestaudio` gibi) | Turnstile + hesap | **Uygun değil** — captcha/hesap şartı, dokümansız komut ucu |
| ytdlp.wiki | https://ytdlp.wiki/ | (a/f) | Gözlem: sayfa büyük ölçüde yt-dlp sürüm indirme sayfası; komut formu ucu JS'de doğrulanabilir bulunamadı, UI'da tıklama rate-limit'i var | — | — | — | **Uygun değil** — çalışır API kanıtı yok |
| EinzzTools | https://einzzcookie.org/ | (a) TikTok | YouTube kapsamı dışı, test edilmedi | — | — | — | **Uygun değil** — TikTok'a özel |
| tikvib | https://www.tikvib.com/ | (a) TikTok | — | — | — | — | **Uygun değil** — aynı |
| myfaveTT | https://myfavett.com/ | (a) TikTok | — | — | — | — | **Uygun değil** — aynı |
| TokSave | https://toksave.social/ | (a) TikTok | — | — | — | — | **Uygun değil** — aynı |
| SSSTik | https://ssstik.io/ | (a) TikTok | — | — | — | — | **Uygun değil** — aynı |
| TikWM | https://tikwm.com/originalDownloader.html | (a) TikTok | — | — | — | — | **Uygun değil** — aynı |
| tiktok-to-ytdlp | https://github.com/Dinoosauro/tiktok-to-ytdlp | (e) TikTok aracı | Repo: 383★ JS | — | — | — | **Uygun değil** — TikTok'a özel |
| Threads Downloader | https://threadsdownloader.com/ | (a) Threads | — | — | — | — | **Uygun değil** — Threads'e özel |
| Piner | https://piner.io/ | (a) Pinterest | — | — | — | — | **Uygun değil** — Pinterest'e özel |
| ReelSave | https://reelsave.app/ | (a) Instagram | — | — | — | — | **Uygun değil** — Instagram'a özel |
| iTeraPlay | https://iteraplay.com/ | (a) TeraBox | — | — | — | — | **Uygun değil** — TeraBox'a özel |
| Terabox Downloader | https://getindevice.com/terabox-downloader/ | (a) TeraBox | — | — | — | — | **Uygun değil** — aynı |
| TeraBox Gen | https://terabox.hnn.workers.dev/ | (a) TeraBox | — | — | — | — | **Uygun değil** — aynı |
| TeraFetch | https://terafetch.com/ | (a) TeraBox | — | — | — | — | **Uygun değil** — aynı |
| 1024TeraDL | https://1024teradl.com/ | (a) TeraBox | — | — | — | — | **Uygun değil** — aynı |
| hls-downloader | https://github.com/puemos/hls-downloader | (c) HLS uzantısı | Repo: 2783★ | — | HLS segment dosyası | Uzantı gerekir | **Uygun değil** — YouTube dışı; uzantı |
| cat-catch | https://github.com/xifangczy/cat-catch | (c) HLS yakalayıcı | — | — | — | Uzantı gerekir | **Uygun değil** — aynı |
| hls extension | https://webextension.org/listing/hls-downloader.html | (c) HLS uzantısı | — | — | — | Uzantı gerekir | **Uygun değil** — aynı |
| hlsloader | https://www.hlsloader.com/ | (a) HLS | — | — | — | — | **Uygun değil** — HLS'e özel, YouTube muxed yok |
| GetWVKeys | https://getwvkeys.cc/ | (a) Widevine | — | — | — | — | **Uygun değil** — DRM anahtarı; kapsam ve hukuki sınır dışı |
| DRM Bypass Toolkit | https://rentry.co/FMHYB64#dbt | (f) rehber | — | — | — | — | **Uygun değil** — rehber sayfası, servis değil |

## Test edilen adaylara kısa gerekçeler

### yoink.tools — çalışan tek uçtan uca muxed aday
Frontend JS'inden uç çözüldü: indirme doğrudan `GET /api/download?url=…&format=…&filename=…&quality=…&codec=…&container=…&audioFormat=…&audioBitrate=…&progressId=…&clientId=…` (isteğe bağlı `POST /api/connect` → clientId ve SSE `GET /api/progress/{id}` yalnızca ilerleme bildirimi için; indirme bunlara gerek duymadan çalıştı). Formdaki meşru değerler JS'de sabit: `quality ∈ {best,2160p,1440p,1080p,720p,480p,360p}` (varsayılan `1080p`), `codec ∈ {h264,av1,vp9}`, `container ∈ {mp4,webm,mkv}`, ses `audioFormat/audioBitrate (320…)`.

Canlı kanıt (11 Ara 2026):

- Yanlış değerle (`quality=720`) istek: `206`, `Content-Type: video/mp4`, `Content-Range: bytes 0-2097151/222202713`, ilk bayt 4,91 sn, 2 MB 5,63 sn (ilk bayt sonrası ~2857 KB/s). `moov` 32. baytta (faststart), **2 trak, handler'lar vide+soun, codec'ler vp09+mp4a** → muxed. Toplam 222.202.713 bayt, yt-dlp'deki itag313 (2160p vp9, 209,37 MiB) + ses boyutuyla örtüşüyor; yani geçersiz kalite değeri sunucuda "best"e düştü (çıkarım).
- Doğru değerlerle (`quality=720p&codec=h264&container=mp4`): `206`, `Content-Range: …/3532194`, ilk bayt **8,64 sn** (sunucunun YouTube'dan indirip birleştirmesi), 1 MB 8,97 sn → akış ~3091 KB/s, **avc1+mp4a, 2 trak** → muxed ve kalite gerçekten uygulandı.
- Ses (`format=audio&audioFormat=mp3&audioBitrate=320`): `200 audio/mpeg`, başlık `ID3…TSSE Lavf61.7.10` (sunucu ffmpeg ile MP3'e çevirmiş), ilk bayt 0,92 sn, ~1998 KB/s (aynı dosyanın ikinci istekte önbellekten gelmesi olası).
- CORS: yanıt başlıklarında `Access-Control-Allow-Origin` **yok**, OPTIONS 405. Yani tarayıcıdan `fetch`+blob yapılamaz; kendi sitesi de aynı-origin olduğu için gezintiyle indiriyor. Bizim backend'imiz GET'i sunucudan açıp akışı diske/istemciye aktarırsa CORS sorun olmaz.
- Hız yorumu: "76 KB/s" gibi görünen ilk ölçüm yanıltıcıydı; gecikmenin tamamı ilk bayttan önceki sunucu işlemesi. Aktarım başlayınca bu ortamda ~3 MB/s ölçüldü; asıl kullanıcı deneyimi = işlem süresi (~5-13 sn) + aktarım.

### OFA Downloader — auth'suz çalışıyor ama iş tamamlanamadı
- Ana sayfa ve Socket.IO el sıkışması, `Origin: https://example.com` ile `ACAO: https://example.com` yansıttı (izin verilen her origin'i yansıtan CORS). `POST /preview {url}` auth'suz 200: `available_video_formats: ["mp4","webm"]`, başlık ve 144p–2160p çözünürlük listesi. (Frontend'deki `entitledHeaders` yalnızca supporter token'ı/'+cihaz imzası ekliyor; boşsa `{}` dönüyor, free tier'da zorunlu değil.)
- `POST /add {url,quality,format,uuid,preview_info}` → 200 `{"status":"ok","items_enqueued":1,"remaining_slots":14}`. Socket.IO olayları: `preparing → retrying (attempt 2..9, "Retrying with different proxy") → downloading %…`. 720p denemesinde ~140 sn proxy denemelerinden sonra %1,3→%20,1 ilerledi; 360p denemesi %9,1'de takıldı. İki deneme de izleme penceresi içinde `finished`+dosya adına ulaşmadı; dolayısıyla son link (`/download/<filename>`, yapılandırmadan: `URL_PREFIX + PUBLIC_HOST_URL + filename`) ve CORS'u **doğrulanamadı**.
- Ücretli duvar parçalı: free tier'da kilitli çözünürlük/bitrate/formattaki seçimler arayüzde paywall'a gidiyor (`lockedResolution/lockedBitrate/showPaywall`, Patreon/BMC); 360p/720p bu videoda free'de kabul edildi.
- Sunucu yapılandırması socket ile açıkça yayınlanıyor (URL öneki, `PREVIEW_LINK_EXPIRY_MINUTES: 15`, süre tavanları) — dokümanı olmayan, sürümle değişebilen bir yüzey.

### AMP4 — PoW aşıldı, iş girdi; kapasite ve WS duvarı
- Akış: sayfadan CSRF + oturum çerezleri, `GET /captcha?context=POST:/convert` → Altcha challenge (`maxNumber: 420000`), SHA-256 PoW 0,2 sn'de çözüldü, yük base64 JSON. `POST /convert` (multipart: `url,type=video,format=mp4,quality=720p,altcha,altcha_context=POST:/convert,company_website=,_token=…`) → `200 {"ok":true,"data":{"token":"8d8fd25f…(maskeli)","ws_token":"8d8fd25f…(maskeli)","state":"queued","status_url":"https://ampx.cc/api/status?token=…","download_url":"https://ampx.cc/d/…"}}`. Yanlış kalite değeri (`720`) 400 `Invalid quality provided` verdi — değer biçimi `720p`.
- Sonraki iki taze deneme: **500 `upstream_error: queues at capacity`** (site durumu da `media_download: warn/degraded`).
- REST durum ucu kullanılamadı: Bearer'sız 401 `bearer_token_missing`, Bearer token/ws_token ile 403 `invalid_api_key` (ikisi de `ACAO: *`). Frontend durumu `wss://<host>/ws`'+`{jid,token}` aboneliğiyle alıyor; WS ile bitirme aşamasına kapasite hatası yüzünden ulaşılamadı. İşin `/d/<token>` linki daha sonra 404 (süre doldu/temizlendi).
- Karar yine de olumsuz: Altcha bir captcha'dır; görev şartı ("captcha/Turnstile olmaması") bunu eler. PoW'un browser widget'ı tarafından hesaplanması tasarımı gereği otomatiktir ama servisin bot korumasını programlı aşmak, entegrasyonun bel kemiği yapılmamalı.

### VideoFK + twdown.online — CORS'lu ama muxed'siz ve IP-bağlı
- `GET /search?url=…` (auth/çerezsiz de) 200 + `ACAO: *`: başlık doğru, tabloda 2160p(webm)→144p video satırları ve 130kbps(m4a)/opus ses satırları. Hepsinin linki `https://downloader.twdown.online?ref=&title=…#url=<karartılmış googlevideo>`.
- twdown sayfası `GET /load_url?<fragment>` (o da `ACAO: *`) ile düz metin olarak googlevideo URL'sini çözdü (360p satırı: `itag=134`, `mime=video%2Fmp4`, `clen=408583` → **video-only adaptive**). Çözülen imzalı linke bu ortamdan Range isteği **403** döndü (linkteki `ip=` VideoFK sunucu IP'si; imzalı URL IP'ye bağlı).
- Yani zincir teknik olarak tarayıcıdan okunabilir (CORS açık) ama ürün muxed değil; bizim yt-dlp'miz aynı format bilgisini daha doğrudan veriyor. Ayrıca indirme üçüncü taraf bir karartma/çözme servisine bağlı — itibar ve kırılganlık riski ekliyor.

### lostnode, Cybrox, AudioFetcher — güçlü ama captcha'lı (şart dışı)
- **lostnode:** `GET /formats?u=…` (uydurma `x-client-id/x-fp` ile bile) 200: 2160p–144p "copies" (vp9/av1/h.264 video-only) + `audio: [opus 135kbps, aac 130kbps]`, `sounds: []`. İndirme `POST /download {url,format,quality,opts}` → **428 `NEEDS_VERIFICATION`**; frontend bunu CAP doğrulamasına (sha256-pow / instrumentation) yönlendiriyor. ACAO yok. Format listesi tek başına muxed üretmiyor.
- **Cybrox:** uçlar `/api/extract`, `/api/download`, `/api/stream_download`... Frontend istek başında `X-Cybrox-Permit` alıyor (Turnstile). Aynı-origin, çerezli ve referer'lı denemelerde bile 403 nginx. Backend otomasyonu şartı (captcha yok) sağlanmıyor.
- **AudioFetcher:** `/api/detect` 200, `/api/me` 200 ve misafir free durumu döndürüyor (`free_mp4_remaining: 10`, `free_mp4_max_height: 1080`, `retention_minutes: 10`) — yani ücretsiz kota tanımlı. Fakat `POST /api/batches` (mp4 de mp3 de) → **403 `verification_required`**; ACAO yok. Turnstile kapatılmadan çağrılamaz.

### vdwn.cloud — çekirdek uç bozuk
`POST /api/get-formats {url}` her iki videoda da 400: `Failed after 2 attempts: cannot access local variable 'filepath' where it is not associated with a value`. Format uydurup doğrudan `POST /api/download {format_id:"137",download_type:"video"}`: ilk deneme 60 sn timeout, tekrar 504 (ağ geçidi) / 409 "already in progress" (önceki iş hâlâ sunucuda). İş akışı (`/start-download` → `/download-progress/{id}`) kodda var ama formatsız ilerlenemiyor.

### anything.rip, YT-DLP Online, ytdlp.wiki, 9xbuddy — gözlem/elendi
- **anything.rip:** 200, karartılmış tek dosya JS; `window.TS` Turnstile sitekey'i mevcut. Ek deneme yapılmadı (captcha).
- **YT-DLP Online:** komut formu (`bestvideo+bestaudio` preset'leri), Turnstile script'i ve Bearer token'lı hesap (özel formatlar) var; komutu çalıştıran uca captcha'sız erişim kanıtı yok.
- **ytdlp.wiki:** JS'i büyük ölçüde GitHub sürüm indirme linklerini çekiyor; komut gönderme ucu incelenen dosyalarda bulunamadı.
- **9xbuddy:** `/process?url=…` SPA kabuğu (içerikte video adı yok), POST 404. Ana uygulama chunk'larında doğrulanabilir extraction/API ucu bulunamadı; canlı test bu kanıtla sınırlı ("çalışmıyor" değil, "uç bulunamadı").

### Cobalt (FMHY adayı) — public taraf tıkalı, self-host ayrı konu
`api.cobalt.tools` GET 200 (sürüm 11.7.1) ama `services` içinde youtube yok ve POST 400 `error.api.auth.jwt.missing` (önceki `docs/cobalt-api.md` bulgusu bugün de geçerli). `cobalt.directory`'nin listelediği instance adreslerinin tamamı ön-yüz HTML'i verdi (POST 405); `api.<alan>` denemeleri DNS hatası/404/520 ile sonuçlandı (`api.canine.tools` 200 verdi ama cobalt API'si değil, POST 404). Yani directory'den oylanabilir açık instance **bulunamadı** (evrenin tamamı taranamadı; bulunamayan ≠ hiç yok). Self-host değerlendirmesi Öneri 3'te.

### Masaüstü/CLI/uzantılar (canlı YouTube testi yapılmadı, GitHub API özetleriyle sınıflandırıldı)
Bunlar sunucumuzda çalıştırılamaz veya mevcut yt-dlp yolumuzun kopyasıdır:

- **Parabolic** (7937★, C#, MIT) ve **NeoDLP** (594★, TS, Seal tabanlı) yt-dlp GUI'ları; **VideoDL** (3421★, Py) yt-dlp tabanlı kütüphane; **VRKA** (37★, Qt) ve **SCrawler** (2280★, .NET) masaüstü indiriciler; **you-get** (56841★, Py) eski CLI (YouTube'da yt-dlp kadar güncel değil). Hiçbiri web sunucusuna servis olarak konup bize yt-dlp ötesi bir şey vermez.
- **Video Download Helper, FetchV, MPMux** tarayıcı uzantıları; kurulum + tarayıcı içi yakalama gerektirir, herkese açık sitede ziyaretçiye zorlanamaz. FetchV/MPMux sayfalarında AdSense reklamları görüldü.
- **VERT** (FMHY'de Online Processing'de) ve **hls-downloader** (2783★) bu bölümde değil ama aynı mantık büyüklüğüyle not: tamamen istemci tarafı dönüştürücü araç, indirme üretmez.

## İlk 3 öneri ve entegrasyon taslakları

### Öneri 1 — yoink.tools'u backend'imize üçüncü (fallback) yol olarak eklemek ✅ Uygun

Neden: `cECD87asNEo` dahil zor videolarda **sunucuda birleştirilmiş sesli dosyayı** auth/captcha olmadan, tek GET ile veriyor. Bizim yt-dlp yolumuz çalışırken bunun üstüne binmez; yt-dlp'nin takıldığı videolarda (PO token/bot duvarı vb.) ikinci şans olur.

Gerçek istek (testte kullanılan, token yok):

```http
GET https://yoink.tools/api/download?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DcECD87asNEo&format=video&filename=Justice%20-%20Party%20Down&quality=720p&codec=h264&container=mp4
Range: bytes=0-1048575        (bizim sunucu tam akışı da isteyebilir; Range destekleniyor)
```

Gerçek yanıt örnekleri:

```http
206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 0-1048575/3532194
Content-Disposition: attachment; filename="Justice - Party Down.mp4"; filename*=UTF-8''Justice%20-%20Party%20Down.mp4
(moov: ftyp isom, 2 trak, avc1+mp4a — muxed)
```

Ses biçimi: aynı uç, `format=audio&audioFormat=mp3&audioBitrate=320` → `200 audio/mpeg`, ID3'lü MP3.

Maliyet: **backend-only, küçük.** Python işimize yeni bir sağlayıcı dalı: URL'i kur, GET'i aç, gövdeyi temp dosyaya akıt (zaten yaptığımız desen), bitince mevcut indirme akışına ver. Frontend'de değişiklik gerekmez (ziyaretçi bizim sunucumuzdan alır). İlerleme istenirse opsiyonel `progressId` + SSE `/api/progress/{id}` eklenebilir ama şart değil; testte ilk bayt 5-13 sn sürdüğü için iş katmanında "işleniyor" durumu göstermek gerekir. Değerler JS'den doğrulandı: `quality=best|2160p|1440p|1080p|720p|480p|360p`, `codec=h264|av1|vp9`, `container=mp4|webm|mkv`. Geçersiz değer "best"e düşüyor (testte görüldü) — istekte daima listeden gönder.

Riskler: dokümansız, tek taraflı uç; yarın kapanabilir/değişebilir (bu yüzden yalnızca fallback katmanı, ana yol yt-dlp kalmalı). Kota/hız garantisi yok; yoğun kullanımda servis bizi engelleyebilir — istekleri iş başına bir kez yapmak, tekrar denemede önce yt-dlp yoluna dönmek gerekir. Kaliteyi her zaman ilk `moov`'dan doğrulayan kapımız (mevcut `Range` + trak denetimi) burada aynen uygulanmalı: yoink muxed verdi diye varsayma, doğrula. Ayrıca dosya adı başlıktan geliyor; yol temizliğini mevcut düzenimizde yap.

### Öneri 2 — OFA Downloader (şartlı, önce uzun prova) ⚠️ Kısmen uygun

Neden: auth'suz preview/add/socket akışı ve origin-yansıtan CORS ile teknik olarak her iki yola da oturabilir; free tier var. Ama bu testte iki iş de tamamlanmadı — entegrasyona "çalışıyor" diyemeyiz.

Taslak (backend, ölçülen gerçek alanlarla):

```http
POST https://oneforalldownloader.com/preview
{"url":"https://www.youtube.com/watch?v=cECD87asNEo"}
→ 200 {"available_video_formats":["mp4","webm"],"uuid":"…","type":"video","formats":[{"width":640,"height":360},…],…}

POST https://oneforalldownloader.com/add
{"url":"…","quality":"720","format":"any","folder":null,"custom_name_prefix":null,
 "playlist_strict_mode":false,"playlist_item_limit":100,"uuid":"<istemci-uuid>","preview_info":{…preview yanıtı…}}
→ 200 {"status":"ok","items_enqueued":1,"remaining_slots":14}
```

İlerleme Socket.IO üzerinden (`configuration`/`added`/`updated` olayları; `subscribe {uuid}`), bitiş dosyası `GET /download/<filename>` (URL öneki/yol `configuration` olayından). Frontend yolu istersek socket.io-client tarayıcıda çalışır ve CORS origin yansıtma sayesinde engel görünmüyor — ancak son dosya linkinin ACAO'su doğrulanamadığı için o dal şimdilik varsayım.

Maliyet: **backend-orta.** Python tarafına socket.io istemcisi gerekir (ya da yalnızca bitiş için dosya adını kestirmek — kırılgan). Riskler: iş takılması (gözlendi), free/premium tier sınırları (çözünürlük/bitrate paywall'ları), dokümansız protokol, sunucunun tüm kullanıcıların işlerini yayınlaması (gizlilik açısından kendi işlerimizi filtrelemek şart). **Karar şartı:** entegrasyondan önce en az birkaç videoda uçtan uca biten iş + link ömrü (preview 15 dk) provası.

### Öneri 3 — Kendi Cobalt instance'ımız (yalnızca browser-yolu için altyapı) ⚠️ Kısmen uygun

FMHY adayı `cobalt`'ın public tarafı bugün kullanılamıyor (Turnstile + YouTube servisi kapalı; directory instance'ları API değil). Değer, **kendi instance'ımızı kurarsak** ortaya çıkar: CORS `*` ayarlanabilir, auth kapatılabilir, tunnel ömrü kısa (varsayılan 90 sn — linki hemen başlatmak gerekir) ve dosyayı sunucumuz birleştirip verir. Kurulum Docker ile (`imputnet/cobalt`, AGPL-3.0, 47898★; ayrıntılar mevcut `docs/cobalt-api.md`'de).

Maliyet: **altyapı (ayrı sunucu + bakım)**, koddan çok operasyon. Kazanç: ziyaretçinin kendi backend'i olmadığında Piped public proxy'lerinin 30 KB/s sorununu kendi bant genişliğimizle çözmek. Riskler: YouTube bot engeli bizim IP'mize bağlı (Piped hostlarının 500'lerinin sebebi de buydu), kötüye kullanımda instance'ın düşmesi, sürekli güncelleme takibi. Dürüst sınır: kendi yt-dlp backend'imiz zaten aynı işi daha doğrudan yapıyor; Cobalt self-host yalnızca "herkese açık, backend'siz tarayıcı yolu" hedeflenirse anlamlı. MVP olarak önerilmez.

## Elenenlerin kısa gerekçeleri

- **Cybrox** — Turnstile permit istiyor (403); backend otomasyonu yok.
- **AudioFetcher** — Turnstile `verification_required` (403); ayrıca ücretli pass modeli.
- **lostnode** — İndirme 428 CAP doğrulaması; format listesi muxed üretmiyor.
- **anything.rip** — Turnstile + karartılmış JS; uç doğrulanamaz.
- **9xbuddy** — SPA; extraction API ucu bulunamadı, POST 404.
- **vdwn.cloud** — `get-formats` 400 sunucu hatası (iki videoda da); doğrudan indirme 504.
- **AMP4** — Altcha captcha şart dışı; son denemelerde `queues at capacity`.
- **YT-DLP Online** — Turnstile + hesap sistemi; captcha'sız uç kanıtı yok.
- **ytdlp.wiki** — Çalışır komut/indirme ucu doğrulanamadı (sürüm sayfası ağırlıklı).
- **VideoFK** — Muxed yok, adaptive; linkler IP-bağlı imzalı (bu ortamda 403), twdown'a bağımlı.
- **Cobalt public (`api.cobalt.tools`)** — Turnstile JWT + YouTube servisi kapalı.
- **Video Download Helper / FetchV / MPMux** — Tarayıcı uzantısı; sunucu/frontend entegrasyonu yok.
- **VideoDL / VRKA / NeoDLP / SCrawler / Parabolic / you-get** — Yerel/masaüstü yt-dlp türevleri; backend'e artısı yok.
- **Musvkrobot** — Telegram botu; programlı çağrı yok.
- **TikTok grubu (EinzzTools, tikvib, myfaveTT, TokSave, SSSTik, TikWM, tiktok-to-ytdlp), Threads Downloader, Piner, ReelSave, TeraBox grubu (iTeraPlay, Terabox Downloader, TeraBox Gen, TeraFetch, 1024TeraDL), HLS grubu (hls-downloader, cat-catch, hls extension, hlsloader)** — YouTube dışı/kapsam dışı.
- **GetWVKeys, DRM Bypass Toolkit** — DRM anahtar/rehber; kapsam ve sınır dışı.
- **Bölüm bağlantıları (YouTube/Twitch/Download Managers)** — Servis değil, indeks.

## Dürüst sınırlılıklar

- Tüm ölçümler tek ortamdan (bu makine/çıkış IP'si) ve tek zamanda alındı; public servis hızları istemci IP'sine göre değişir (mevcut belgelerdeki Piped ölçümleri de bu yüzden ortamdan ortama farklıydı). Yoink'in "~3 MB/s" değeri bu ortamın, işlem süresi dahil toplam deneyim 5-13 sn + aktarım.
- Dokümansız uçların (yoink, OFA, vdwn, AMP4) davranışı sürüm değişiminde bozulabilir; özellikle yoink'te kalite/codec değerleri frontend JS'inden okundu, API sözleşmesi değil.
- OFA ve AMP4'te iş **bitirilemedi**: OFA iki denemede takıldı, AMP4 ilk denemede kuyruğa girip sonrakilerde kapasite hatası verdi. Bu adaylar için "muxed/speed" sütunları bilinçli olarak boş/belirsiz bırakıldı.
- 9xbuddy'de ana uygulama chunk'ı tespit edilemediği için extraction servisi kesin olarak "yok" denemedi; yalnızca doğrulanabilir bir API bulunamadı.
- Bazı adaylar (TikTok/TeraBox/HLS grupları, masaüstü uygulamalar) YouTube testiyle sınanmadı; elenme gerekçeleri kategori/kapsam temellidir.
- Web araması bu oturumda kullanılamadığı için aday keşfi FMHY sayfasıyla ve adayların kendi sayfa/JS'leriyle sınırlı kaldı; FMHY dışı servisler kapsam dışıydı.

## Doğrulama notu (11 Ara 2026)

- yt-dlp format listesi (`cECD87asNEo`): itag 18 yok; en iyi yollar adaptive ikilileri.
- yoink.tools: video 720p/h264 → 206, 3.532.194 bayt toplam, avc1+mp4a muxed; video best(search) → 222.202.713 bayt, vp09+mp4a muxed; ses MP3 → ID3/Lavf. ACAO yok, auth yok.
- OFA: preview 200, add 200, socket ilerlemesi gözlendi; bitiş doğrulanamadı.
- AMP4: convert 200 (kuyruk) bir kez; sonra 500 kapasite ×2; REST status 401/403, `/d/` 404.
- VideoFK search 200 (ACAO `*`), twdown `/load_url` 200 (ACAO `*`) → itag134; Range 403.
- lostnode `/formats` 200, `/download` 428; Cybrox `/api/extract` 403; AudioFetcher `/api/detect` 200, `/api/batches` 403; vdwn `/api/get-formats` 400 ×2 video, `/api/download` 504/409.
- Cobalt public: GET 200 (youtube yok), POST 400 JWT; directory instance'ları POST 405.
- Test dosyaları temp'te tutuldu ve araştırma sonunda silindi; proje klasörüne yalnızca bu rapor eklendi.

## Entegrasyon durumu (11 Aralık 2026, Öneri 1 uygulandı)

- yoink.tools, backend'e **yalnızca fallback** olarak entegre edildi (ana yol yt-dlp; `backend/server.py`: job'larda video/audio `rc!=0` veya final doğrulama hatasında ve legacy `/api/download`'da yt-dlp hata/zaman aşımında bir kez denenir; subtitle/thumbnail'da, YouTube dışı URL'de, süre/boyut sınırı reddinde ve legacy çok-dosya/sessiz korumasında tetiklenmez). `PROVIDER_FALLBACK=0` kapatır, `YOINKTOOLS_BASE_URL` tek env/sabitten gelir; kullanıcıya görünen hata mesajlarında sağlayıcı adı geçmez ("alternatif sağlayıcı da olmadı: …").
- Parametre eşlemeleri canlıda yeniden doğrulandı: video `format=video&quality=360p&codec=h264&container=mp4` → 200 `video/mp4`, 3.675.552 bayt, moov'da `vide`+`soun` (avc1+mp4a); ses `format=audio&audioFormat=mp3&audioBitrate=128` → `audio/mpeg`, 2.588.204 bayt, ID3 (`Lavf61.7.103`) + frame senkronu. WebM karşılığı `codec=vp9&container=webm` 360p'de `video/webm` döndürüyor; ancak bu test ortamında **ffprobe bulunmadığı için webm dalı fallback dışı bırakıldı** (yalnızca ffprobe'lu ortamda ses akışı doğrulamasıyla denenir).
- Doğrulama: indirilen MP4 gerçek kutu ayrıştırmasıyla (`moov>trak>mdia>hdlr`) hem `vide` hem `soun` traki ve sağlam kutu döşemesi şartına bağlandı; geçemeyen dosya silinir, `ready` olamaz. Entegrasyon testi (sahte yt-dlp shim, port 18097): fallback açıkken video job `ready` + indirilen dosyada moov `vide+soun`; `PROVIDER_FALLBACK=0` ile aynı senaryoda job özgün yt-dlp hatasıyla `error`. Ayrıntılar: `backend/README_BACKEND.md` → "Sağlayıcı fallback'i".
