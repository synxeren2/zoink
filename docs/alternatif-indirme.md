# Tarayıcıdan Doğrudan İndirme — Cobalt Alternatifi Araştırması

> **Test tarihi:** 11 Aralık 2026 (tüm sonuçlar bu tarihte canlı HTTP testleriyle alındı)
> **Test videosu:** `dQw4w9WgXcQ` (Rick Astley — Never Gonna Give You Up); ek güvenilirlik örnekleri: `aqz-KE-bpKQ`, `9bZkp7q19f0`, `jfKfPfyJRdk`
> **Test yöntemi:** python/urllib ile `Origin: https://example.com` başlığı gönderilerek API + stream URL'lerine GET/HEAD/Range/OPTIONS istekleri; stream dosyalarının MP4 `moov` kutusu ayrıştırılarak trak/handler/codec kanıtı toplandı. (Web araması bu ortamda 402 döndüğü için aday listeleri resmi instance listelerinden çekildi: `api.invidious.io/instances.json` ve TeamPiped `public-instances` dokümanı.)
> **Kapsam notu:** Yerel backend yolu (`backend/server.py`) kullanıcıda çalıştığı için bu görevde **değiştirilmedi**; yalnızca `app.js`'e yeni bir indirme katmanı eklendi.

## Seçilen yöntem (özet)

Sıralama `app.js` içindeki `onDownload()`'ta: **(0)** ayarda açıksa yerel sunucu → **(1) yeni tarayıcıdan-doğrudan katman** → **(2)** ayarda Cobalt instance/anahtar girildiyse o → **(3)** varsayılan Cobalt (son çare). Yeni katmanda birden fazla instance sırayla denenir; biri düşerse diğeri denenir.

| İstek | Seçilen kaynak | Ne döner | Kalite tavanı (bu testte) |
|---|---|---|---|
| Video | **Piped**: `https://pipedapi.ducks.party` → `https://api.piped.private.coffee`, `GET /streams/{videoId}` | Yalnızca **muxed (sesli)** akım: itag 18, `videoOnly=false`, proxy üzerinden | **360p MP4** (ses kanalı dahil) |
| Ses | **Invidious**: `https://yt.chocolatemoo53.com`, `GET /api/v1/videos/{videoId}` → `adaptiveFormats` içinden `audio/*` | Audio-only akım (itag 140 `audio/mp4` / mp4a veya opus/webm) | ~128 kbps M4A (itag 140) — MP3'e çevrilmez, dosya uzantısı gerçek formata göre verilir |

Mekanik: cross-origin stream önce `fetch` + blob + `<a download>` ile indirilir (dosya adı `current.title`'dan temizlenerek); CORS/ağ hatası olursa `window.open(url)` fallback'i devreye girer ve kullanıcıya dürüstçe bildirilir. Hiçbiri olmazsa mevcut Türkçe hata mesajı korunur (sahte başarı yok).

## Sessiz video kök nedeni ve önlem

Kullanıcının bildirdiği **"görüntü var ama ses yok"** hatasının tipik kök nedeni, indirme katmanının **video-only (adaptive) akımı tek başına seçmesi**dir. YouTube/Piped/Invidious ekosisteminde üç riskli dal vardır:

1. **Piped `videoStreams`:** Bazı Piped sürümlerinde bu liste, ses kanalı olmayan adaptive (video-only) akımları da içerir. "En yüksek kaliteli ilk video akımı" gibi naif bir seçim sessiz dosya üretir.
2. **Invidious `adaptiveFormats`:** Buradaki `video/*` kayıtları tek codec'li (ör. yalnızca `avc1`) video-only akımlardır; ses ayrı bir `audio/*` kaydı olarak gelir. Video için buradan seçim yapmak = sessiz video.
3. **Cobalt `downloadMode: "mute"`:** Bilerek sessiz video üreten moddur. Bu projede gönderilmez (aşağıda doğrulandı).

**Bu entegrasyonda alınan önlemler (`app.js`):**

- Piped video dalında `isPipedMuxedVideo()` filtresi: yalnızca `videoOnly === false` **ve** `mimeType` `video/*` ile başlayan **ve** `itag !== -1` **ve** `format !== "HLS"` **ve** kalitesi `LBRY` ile başlamayan akımlar kabul edilir. (LBRY kayıtları Odysee aynasıdır; YouTube muxed garantisi vermez ve bu testte normal video için uygun değildi — bilinçli olarak dışlandılar.)
- Invidious video dalında **yalnızca `formatStreams`** (progressive/muxed) kullanılır ve kayıt `type` içinde hem görüntü hem ses codec'i (`avc1|vp9|av01` + `mp4a|opus`) geçiyorsa kabul edilir. `adaptiveFormats` video indirmesinde **hiç kullanılmaz**; `formatStreams` boşsa (test edilen instance'ta olduğu gibi) katman hata verip sonraki yönteme düşer — sessiz dosyayı "başarı" diye indirmez.
- Ses isteğinde yalnızca `audio/*` akımlar seçilir (Piped `audioStreams` varsa o, yoksa Invidious `adaptiveFormats` audio kayıtları).
- Cobalt dalı yalnızca `downloadMode: "auto"` (video) / `"audio"` (ses) gönderir; `"mute"` değeri kodda yoktur (grep ile doğrulandı, yalnızca açıklayıcı yorumda geçer).

**Kanıt (MP4 `moov` ayrıştırması, test videosu `dQw4w9WgXcQ`, 11 Ara 2026):**

| Akım | Kaynak | Handler'lar (`hdlr`) | Codec'ler | Trak | Sonuç |
|---|---|---|---|---|---|
| itag 18, 360p | Piped (ducks.party + private.coffee proxy) | `vide`, `soun`, `mdir` | `avc1` + `mp4a` | 2 | **Muxed — ses var** ✅ |
| itag 134, 360p (video-only) | Invidious adaptiveFormats | `vide` | `avc1` | 1 | Sessiz — **video için asla seçilmez** ⛔ |
| itag 140, ses | Invidious adaptiveFormats | `soun`, `mdir` | `mp4a` | 1 | Audio-only ✅ |

İstenen kalitede muxed yoksa **en yüksek muxed kalite** indirilir ve toast ile bildirilir (ör. "1080p sesli format bulunamadığı için en yüksek sesli format (360p) indirildi"). Yani bu katmanda 360p üstü video istense bile kullanıcı **sessiz 1080p yerine sesli 360p** alır ve bunu bilir.

## Aday tablosu (canlı test sonuçları, 11 Ara 2026)

HTTP kodları ve CORS durumu `Origin` başlığıyla ölçüldü. Not: CORS header denetimi büyük/küçük harfe duyarsız yapıldı (ducks.party proxy'si header'ı küçük harfli döndürüyor; ilk denetimde kaçırıldı, düzeltilince `ACAO: *` olduğu doğrulandı).

### Cobalt topluluk instance'ları

| Aday | Test | Sonuç | CORS | Auth | Not |
|---|---|---|---|---|---|
| `https://api.cobalt.tools/` (varsayılan) | GET /, OPTIONS, POST (YouTube) | GET 200 (services içinde **youtube yok**); POST **400** `error.api.auth.jwt.missing` | `ACAO: *` | Turnstile JWT istiyor | Bilinen durum yeniden doğrulandı (bkz. `docs/cobalt-api.md`) |
| `instances.cobalt.tools` | GET / | DNS çözümlenemedi | — | — | Liste servisi ölü |
| `cobalt-api.ayo.tf` | GET / | 530 (Cloudflare origin hatası) | — | — | Çalışmıyor |
| `api.cobalt.blackcat.systems`, `cobalt.wuk.sh` | GET / | DNS hatası | — | — | Çalışmıyor |
| `api.meow.kim` | GET / | 200 HTML (ön yüz sayfası, API değil) | yok | — | API endpoint'i değil |
| Web araması (DuckDuckGo) | html/lite arama | 403 (bot koruması); ortam web araması 402 | — | — | Bu oturumda çalışan açık Cobalt instance'ı **bulunamadı** (evrenin tamamı taranamadı; bulunamayan ≠ hiç yok) |

### Piped API instance'ları (resmi `public-instances` listesindeki 15 host'un tamamı denendi)

| Instance API | `GET /streams/dQw4w9WgXcQ` | CORS (API) | Muxed kalite | Auth | Not |
|---|---|---|---|---|---|
| `pipedapi.kavin.rocks` | **403** Cloudflare bot sayfası | yok | — | — | Tarayıcıdan da engellenebilir |
| `pipedapi-libre.kavin.rocks` | Bağlantı zaman aşımı | — | — | — | Ulaşılamadı |
| `pipedapi.leptons.xyz` | **502** Bad Gateway | yok | — | — | Origin bozuk |
| `pipedapi.adminforge.de` | **410 Gone** | yok | — | — | Kapatılmış |
| `pipedapi.nosebs.ru`, `pipedapi.owo.si`, `pipedapi.drgns.space`, `pipedapi.darkness.services`, `piped-api.privacy.com.de`, `piped-api.codespace.cz`, `api.piped.yt` | DNS hatası | — | — | — | Liste güncel değil / hostlar ölü |
| `pipedapi.orangenet.cc` | **502** Bad Gateway | yok | — | — | Origin bozuk |
| `pipedapi.reallyaweso.me` | 200 HTML (park edilmiş domain, alakasız metin) | yok | — | — | API değil |
| **`pipedapi.ducks.party`** | **200**, başlık doğru | `ACAO: *` (OPTIONS 200) | **360p muxed itag 18** | Yok | ✅ SEÇİLDİ (1. sıra). Proxy stream: Range **206**, `video/mp4`, HEAD 200, CL=11.829.048, `ACAO: *`. `audioStreams` boş. |
| **`api.piped.private.coffee`** | **200**, başlık doğru | `ACAO: *` (OPTIONS 200) | **360p muxed itag 18** | Yok | ✅ SEÇİLDİ (2. sıra). Proxy stream: Range 206, `video/mp4`; HEAD 200, CL=11.829.048, `ACAO: *`. `audioStreams` boş. |

Piped güvenilirliği (örneklem): ducks.party `dQw4w9WgXcQ` ✅, `aqz-KE-bpKQ` ✅, `9bZkp7q19f0` ❌ 500, `jfKfPfyJRdk` ❌ 500. private.coffee `dQw4w9WgXcQ` ✅, diğer üçü ❌ 500. 500'lerin gövdesi incelendi: `SignInConfirmNotBotException … LOGIN_REQUIRED "Sign in to confirm you're not a bot"` (instance IP'sinin YouTube tarafından bot engeline takılması) ve canlı-yayın kaydı için `UNPLAYABLE`. Yani düşme nedeni instance'ın o anki IP itibarına bağlıdır; bu yüzden iki host sırayla denenir ve ikisi de düşerse Cobalt/yerel katmana geçilir.

### Invidious API instance'ları (`api.invidious.io/instances.json` listesi)

Listedeki tek `api:true` + `cors:true` instance `yt.chocolatemoo53.com`'dur; geri kalanı (nadeko, nerdvpn, tiekoetter) listede `api:false` işaretli ve testte de doğrulandı:

| Instance | `GET /api/v1/videos/dQw4w9WgXcQ` | CORS (API) | formatStreams (muxed) | adaptiveFormats | Auth | Not |
|---|---|---|---|---|---|---|
| **`yt.chocolatemoo53.com`** | **200** | `ACAO: *` (OPTIONS 204) | **0 adet** | 27 (5 ses) | Yok | ✅ SEÇİLDİ (ses için). Video için **kullanılmaz** (sessiz önlemi). Ses stream'i googlevideo'dan: Range 206 `audio/mp4`, ancak stream URL'inde `ACAO` **yok** → JS blob fetch CORS'a takılır, `window.open` fallback'i devreye girer. |
| `yewtu.be` | 403 openresty | yok | — | — | — | Erişim reddi |
| `invidious.nerdvpn.de` | **401** `credentials_required` | yok | — | — | Kimlik istiyor | Liste de `api:false` |
| `inv.nadeko.net` | **403** `Endpoint disabled` | yok | — | — | Kapalı | Liste de `api:false` |
| `invidious.private.coffee` | 502 | yok | — | — | — | Boş yanıt |

### LemnosLife YouTube API

`https://yt.lemnoslife.com/noKey/videos?videoId=dQw4w9WgXcQ` (ve `part=snippet&id=` varyantı, `/videos` varyantı): üçü de bağlantı zaman aşımı (WinError 10060). Servis bu ortamdan ulaşılamadı/ölü; CORS/stream davranışı ölçülemedi.

## Bilinen sınırlılıklar

- **Video kalite tavanı bu katmanda 360p'dir** (Piped'ın döndürdüğü tek muxed YouTube formatı itag 18). 1080p/720p istenirse sesli 360p indirilir ve toast ile bildirilir. Yüksek kalite için yerel sunucu (yt-dlp) yolu gerekir.
- **Ses MP3 değildir:** Invidious'tan gelen ses orijinal codec ile indirilir (tercihen M4A/aac ~128 kbps; yoksa opus/webm). 320 kbps istense bile bu katmandaki tavan instance'ın döndürdüğü en iyi ses akımıdır; uzantı ve toast bunu dürüstçe söyler.
- **googlevideo CORS'u:** Invidious ses akımlarında `Access-Control-Allow-Origin` yoktur; tarayıcı blob indirmesi CORS'a takılacağından kod `window.open` fallback'ine düşer (tarayıcı sekmeyi oynatabilir; kullanıcı sağ tıklayıp kaydedebilir). Piped proxy akımlarında CORS açıktır, blob yolu çalışır.
- **URL ömrü:** Piped/Invidious stream URL'leri süreli üretilir; hemen indirilmelidir, sonraya saklanmamalıdır.
- **Güvenilirlik / rate:** Halka açık instance'lar zaman zaman düşer veya YouTube bot engeline takılır (500 `SignInConfirmNotBot` gözlendi). İki Piped + bir Invidious host'u zincirlenmiştir; hepsi düşerse uygulama Cobalt katmanına, o da olmazsa dürüst hata mesajına döner. Instance sahiplerinin kullanım şartlarına saygı gösterin; yoğun/otomatik kullanım yapmayın.

## Doğrulama (11 Ara 2026)

- `node --check app.js` → sözdizimi temiz.
- `python tests/check_site.py` → **29/29 PASS** (bu görev kapsamında yeniden koşuldu; bkz. aşağıdaki ek bölüm notu).
- Seçilen yöntemin API + örnek stream URL'sine son canlı istek: Piped ducks.party `/streams/dQw4w9WgXcQ` 200 `ACAO:*`; muxed itag 18 Range **206** `video/mp4` `ACAO:*`, HEAD 200 CL=11.829.048; MP4 moov: `vide+soun`, `avc1+mp4a`, 2 trak (muxed kanıtı). Invidious chocolatemoo53 API 200 `ACAO:*`; audio itag 140 Range 206 `audio/mp4`, MP4 parse yalnız `soun/mp4a` (audio-only kanıtı); `formatStreams=0` olduğu için video dalı sessiz adaptive'e düşmez.

---

# Ek bölüm (11 Ara 2026, ikinci canlı test turu): Hız, "video yerine ses" denetimi ve `cECD87asNEo`

Kullanıcı bildirimleri: **(1) ~30 KB/s hız**, **(2) "video beklerken ses dosyası indi"**. İkisi de canlı testlerle incelendi; bulgular ve düzeltmeler aşağıdadır. (`app.js`'e hız kapısı/probe akışı eklendi; doğrulama en altta.)

## `cECD87asNEo` (Justice — Party Down, ana örnek) zinciri

İkişer tekrarla (11 Ara 2026):

| Host | HTTP | Muxed var mı? | Seçilen format (video isteği) | Hız probu | Nihai kullanıcı sonucu |
|---|---|---|---|---|---|
| `pipedapi.ducks.party` `/streams/cECD87asNEo` | **500** `SignInConfirmNotBotException … LOGIN_REQUIRED` (2/2 denemede) | API yanıt vermiyor | — (host elenir) | Ölçülemedi (API ölümü) | Sıradaki hosta geçilir |
| `api.piped.private.coffee` `/streams/cECD87asNEo` | **500** aynı bot engeli (2/2) | API yanıt vermiyor | — (host elenir) | Ölçülemedi | Sıradaki hosta geçilir |
| `yt.chocolatemoo53.com` `/api/v1/videos/cECD87asNEo` | **200** `ACAO:*` | **Hayır**: `formatStreams` = **0 adet** (tam sayı), `adaptiveFormats` = 27 (5 ses + 22 video-only; itag 140 ses, itag 134 360p **video-only**, itag 137 1080p video-only vb.) | ❌ Yok — `adaptiveFormats` video kayıtları video-only olduğu için **kullanılmaz** | googlevideo doğrudan: itag140 ≈ **469 KB/s**, itag134 ≈ **503 KB/s** (bu ortamda; bkz. B4 notu) | Video isteği bu zincirden **dosya almaz**; Cobalt katmanına düşülür, o da olmazsa dürüst Türkçe hata (yerel sunucu önerisi) gösterilir. **Ses dosyası başarı diye sunulmaz.** |

Sonuç: Bu videoda muxed format **yok** (kanıt: Piped 500/500, Invidious `formatStreams=0`). Garanti: video isteği hiçbir dalda audio-only seçemez; muxed bulunamazsa hata verilir ve kullanıcı yerel sunucu (yt-dlp) yoluna yönlendirilir. Ses isteğinde ise aynı zincir itag 140 (audio/mp4, ~130 kbps) seçer.

## "Video yerine ses" denetimi (5 video, seçim mantığı simülasyonu)

`app.js` seçim kuralları (filtreler + kind eşlemesi) canlı JSON'lara birebir uygulandı. Video isteği = MP4 360p, ses isteği = 320 kbps.

| Video | Piped ducks.party | Piped private.coffee | Invidious video (formatStreams) | Invidious ses | Video isteği sonucu |
|---|---|---|---|---|---|
| `dQw4w9WgXcQ` | 200 → **360p itag18 muxed** (`video/mp4`, `videoOnly=false`) | 200 → **360p itag18 muxed** | 0 muxed → yok | itag140 ~131 kbps `.m4a` | ✅ Sesli 360p MP4 |
| `aqz-KE-bpKQ` | 200 → **360p itag18 muxed** | 500 | 0 muxed → yok | itag140 ~131 kbps `.m4a` | ✅ Sesli 360p MP4 |
| `9bZkp7q19f0` | 500 bot engeli | 500 bot engeli | 0 muxed → yok | itag140 ~130 kbps `.m4a` | ❌ Dosya yok → hata/Cobalt (ses inmez) |
| `jfKfPfyJRdk` | 500 | 500 | 500 | 500 | ❌ Dosya yok → hata |
| `cECD87asNEo` | 500 bot engeli (2/2) | 500 bot engeli (2/2) | 0 muxed → yok | itag140 ~130 kbps `.m4a` | ❌ Dosya yok → hata (ses başarı sayılmaz) |

**Denetim bulguları:**

- Kod yolunda video `kind`'ında audio-only seçilebilecek deterministik bir dal **bulunmadı**: her iki dal da `f.kind === "audio"` ile ayrılıyor; video dalı Piped'da `isPipedMuxedVideo()` (yalnız `videoOnly=false` + `video/*`), Invidious'ta yalnız `formatStreams` + çift codec şartı istiyor; hostlar arası geçişte `f` nesnesi değişmiyor (indirirken kart/mode değişse bile `onDownload`'taki `f` anlık görüntüdür).
- Bulunan iki gizli risk kapatıldı: **(a)** eski `saveStreamViaBlobOrOpen`'da `blob.type` boşsa MIME kapısı atlanıyordu → yeni `saveStreamViaBlob`, `Content-Type` başlığını esas alır; tip doğrulanamıyor veya tür uyuşmuyorsa host hata sayılır, dosya kaydedilmez. Ayrıca seçim sonrası `assertKindMatches()` ile aday MIME'ı bir kez daha denetlenir. **(b)** `pickClosestBitrate` bps/kbps birimini karıştıyordu (örn. 320 ile 130677'yi karşılaştırıp en düşük sesi seçiyordu) → `bitrateKbps()` normalizasyonu eklendi.
- Kullanıcının ses almış olmasının en olası yolu: **Otomatik modda yanlış kart** — aynı gridde video kartlarının altında `SES` rozetli ses kartları da bulunur; ses kartı seçiliyse buton "İNDİR (SES) — MP3 … ses" olur ve ses iner. Karışıklığı azaltmak için seçili format artık tür önekiyle gösteriliyor (`VİDEO · MP4 · …` / `SES · MP3 · …`, butonda da `İNDİR (SES)`).

## Hız (30 KB/s) kök nedeni ve çözüm

**Kök neden:** Halka açık Piped proxy'leri **paylaşımlı** sunuculardır; hızları garanti edilemez, istemci IP'sine göre yavaşlatılabilir (kullanıcının ~30 KB/s gözlemi) ve eski kod `fetch().blob()` ile sessizce bekliyor, yavaş hostta takılı kalıyordu; üstelik fetch hata verince `window.open` ile o hosta kilitleniyordu. Bu ortamdan ölçülen değerler (Range 512 KB probu, 11 Ara 2026) kullanıcının yolundan farklıdır ve 30 KB/s **burada tekrar üretilemedi** — hız istemci↔proxy yoluna bağlıdır:

| Uç (dQw4w9WgXcQ, itag 18 muxed) | Probe (512 KB Range) | ACAO (stream) | Not |
|---|---|---|---|
| `piped-proxy.ducks.party` (Piped ducks.party) | 764 KB/s; tekrarlarda 1071 / 1014 KB/s | `*` | Tam indirme denemesi: 11.829.048 bayt, 2,1 sn, ort. **5527 KB/s** (önbellek ısındıktan sonra) |
| `proxy.piped.private.coffee` | 392 / 604 KB/s | `*` | Probe 206 `video/mp4` |
| googlevideo **doğrudan** itag140 (Invidious) | 930 / 558 KB/s | **yok** | B4: hızlı ama tarayıcı blob'u CORS yüzünden çekemez; yalnızca sekme fallback'i |
| googlevideo **doğrudan** itag134 (video-only, hız araştırması amaçlı) | 636 KB/s | **yok** | Video indirmesinde kullanılmaz (sessiz) |

**B4 (doğrudan googlevideo?):** Piped API'leri yalnızca **proxy** URL'i döndürür (`.../videoplayback?bui=…`, opaque parametre; googlevideo URL'i ondan çıkarılamaz). Doğrudan googlevideo linki yalnızca Invidious `adaptiveFormats`'ta vardır ve hızı bu ortamda yeterli olsa bile `Access-Control-Allow-Origin` **bulunmadığı** için tarayıcıdan blob ile çekilemez (Origin'li testte ACAO yok). Bu yüzden proxy'de kalındı; doğrudan link yalnızca en sondaki tek seferlik sekme fallback'inde kullanılır.

**Yeni akış (`app.js`): probe → en hızlı host → hız kapısı → sonraki host**

1. Her hostun API'sinden kind'a uygun aday seçilir (katı tür denetimiyle) ve `ctx.lastUrl`'e yazılır.
2. **Probe:** adayın stream URL'ine `Range: bytes=0-512KB` isteği, 8 sn timeout (`DIRECT_PROBE_BYTES`, `DIRECT_PROBE_TIMEOUT_MS`); ölçülemeyen host elenir, canlılar hızca sıralanır.
3. **Hız kapılı indirme:** `saveStreamViaBlob` gövdeyi `reader` ile parça parça okur; ilerleme (`%`, MB, KB/s, host) `downloadNote`'a yazılır. 512 KB sonrası 1,5 sn pencerelerde hız ölçülür (`SPEED_MIN_KBPS=150`); altına düşerse abort edilir, **yarım blob kaydedilmez**, sıradaki host denenir.
4. `window.open` fallback'i yalnızca tüm hostlar/methodlar tükendiğinde, en son aday URL ile **tek seferlik** yapılır (video isteğinde bu URL'in muxed olduğu seçim anında garantilenmiştir; ses isteğinde audio URL'idir).

**Dürüst not:** Asıl hızlı ve yüksek kaliteli yol **kendi sunucunuzdur** (yerel yt-dlp; YouTube CDN'den doğrudan, ffmpeg birleştirmeli). Tarayıcı yöntemi paylaşımlı proxy'lere dayanır; yavaş olabilir, video tavanı 360p'dir.

## Bu turda doğrulama

- `node --check app.js` → temiz. `python tests/check_site.py` → **38/38 PASS** (paralel işin eklediği kontroller dahil; bu görevin id sözleşmesi bozulmadı).
- Canlı hız kapısı denemesi: `dQw4w9WgXcQ` için probe sırası ducks.party (764 KB/s) → tam indirme 11.829.048 bayt / 2,1 sn (kapı aşılmadı, abort gerekmedi). Eşik altı senaryosu bu ortamda üretilemedi (proxy'ler burada hızlıydı); kapı mantığı yukarıdaki 30 KB/s senaryosuna göre kodda doğrulandı.
