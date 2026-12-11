# Cobalt API — Güncel Durum (2025–2026)

> **Doğrulama tarihi:** 11 Aralık 2026 (canlı `GET`/`POST`/`OPTIONS` testleri bu tarihte yapıldı)
> **Birincil kaynaklar:** [resmi `docs/api.md`](https://github.com/imputnet/cobalt/blob/main/docs/api.md), [API şeması `api/src/processing/schema.js`](https://github.com/imputnet/cobalt/blob/main/api/src/processing/schema.js), [ortam değişkenleri `docs/api-env-variables.md`](https://github.com/imputnet/cobalt/blob/main/docs/api-env-variables.md), [instance koruma rehberi `docs/protect-an-instance.md`](https://github.com/imputnet/cobalt/blob/main/docs/protect-an-instance.md) ve canlı `https://api.cobalt.tools/` yanıtları.
> Web araması (402 hatasıyla) sonuç vermediği için tüm bilgiler yukarıdaki resmi repo + canlı endpoint testleriyle doğrulandı; tahmin içermez.

## ⚠️ Önce kritik uyarı (bu projeyi doğrudan etkiliyor)

1. **Public instance (`api.cobalt.tools`) başka projelerde kullanılmak için tasarlanmamış.** Resmi dokümanda açıkça yazıyor: *"hosted api instances (such as `api.cobalt.tools`) use bot protection and are **not** intended to be used in other projects without explicit permission. if you want to use the cobalt api, you should host your own instance or ask an instance owner for access."*
2. **Public instance Turnstile arkasında:** Kimlik doğrulamasız `POST` canlı testte `400 {"status":"error","error":{"code":"error.api.auth.jwt.missing"}}` döndü (bkz. §2 ve §5).
3. **YouTube public instance'ın destek listesinde YOK:** Canlı `GET https://api.cobalt.tools/` yanıtındaki `services` dizisinde `youtube` yer almıyordu (test anında). Kod tabanında `api/src/processing/services/youtube.js` hâlâ mevcut olduğundan bu, instance bazlı bir ayardır (ör. `DISABLED_SERVICES`). **Sonuç: YouTube indirme sitesi public instance'a dayanırsa, auth çözülse bile YouTube isteği reddedilebilir.** Kendi instance'ınızı kurmanız (veya YouTube'u açık bir instance sahibi bulmanız) gerekir.

---

## 1. Güncel endpoint URL'i

Endpoint yolu tüm instance'larda aynıdır: kök dizin `/`. Ayrı bir `/api` öneki **yoktur**.

| Metot + Yol | Amaç |
|---|---|
| `POST /` | Ana işleme (indirme bağlantısı üretme) endpoint'i |
| `GET /` | Instance bilgisi (sürüm, desteklenen servisler, Turnstile sitekey) |
| `POST /session` | Turnstile çözümü sonrası kısa ömürlü JWT (Bearer) üretme |
| `GET /tunnel` | Dosya akışı (proxy/remux). Frontend bunu doğrudan çağırmaz; dönen `url`'yi açar |

- Public instance: **`https://api.cobalt.tools/`** (kök yol). Canlı `GET /` yanıtı (11 Ara 2026):

```json
{
  "cobalt": {
    "version": "11.7.1",
    "url": "https://sunny.imput.net/",
    "startTime": "1793801807934",
    "turnstileSitekey": "0x4AAAAAAAhUvTuTxLs2HYH4",
    "services": ["bilibili","bluesky","dailymotion","facebook","instagram","loom","ok","pinterest","newgrounds","reddit","rutube","snapchat","soundcloud","streamable","tiktok","tumblr","twitch clips","twitter","vimeo","vk"]
  },
  "git": {"branch": "main", "commit": "a636575b09de1fc55d9b8cd98cac88f5f2f16b42", "remote": "imputnet/cobalt"}
}
```

Dikkat: `cobalt.url` alanı `https://sunny.imput.net/` dönüyor; yani `api.cobalt.tools` bu instance'a işaret ediyor. `services` listesinde **`youtube` yok** (yukarıdaki uyarıya bkz.).

- Kendi instance'ınız: `POST https://<sizin-instance-adresiniz>/` — instance'ın `API_URL` ortam değişkeni bu adrese eşit olmalı, yoksa tunnel bağlantıları çalışmaz (kaynak: `docs/run-an-instance.md` / `api-env-variables.md`).

---

## 2. İstek metodu ve zorunlu header'lar

**Metot:** `POST /`, gövde `application/json`.

| Header | Durum | Açıklama |
|---|---|---|
| `Accept: application/json` | **Zorunlu** | Canlı test: göndermeyince `400 {"status":"error","error":{"code":"error.api.header.accept"}}` |
| `Content-Type: application/json` | **Zorunlu** | Dokümanda her `POST /` isteğinde ikisinin de doğru olması gerektiği yazıyor |
| `Authorization` | Instance ayara bağlı | Aşağıdaki iki şemadan biri. Auth gerekmeyen instance'da hiç göndermeyebilirsiniz |

### Kimlik doğrulama (auth)

Dokümana göre bir instance auth'u **hiç istemeyebilir, birini veya ikisini birden** isteyebilir. İsterse hata kodu `api.auth.<method>.missing` kalıbındadır; pratikte hangi yöntemin zorunlu olduğunu bu hata söyler.

**a) Api-Key şeması** (instance sahibi anahtarı size verir):

```http
Authorization: Api-Key aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
```

> ⚠️ Yaygın hata: Bağımsız bir `Api-Key: ...` header'ı **değil**, `Authorization` header'ının şemasıdır. Eski blog yazılarındaki `Api-Key` header'lı örneklere güvenmeyin.

Varsayılan davranış (koruma rehberi): API key'ler **ekstra**dır, zorunlu değildir; Turnstile veya IP-hash rate-limit ile birlikte çalışırlar. Instance sahibi `API_AUTH_REQUIRED=1` ayarlarsa *her zaman* auth (key veya Turnstile JWT) zorunlu olur.

**b) Bearer (JWT) şeması** — Cloudflare Turnstile bot korumasından:

1. Önce `POST /session` çağrılır; Turnstile çözüm yanıtı `cf-turnstile-response` header'ıyla gönderilir.
2. Yanıt: `{"token": "...", "exp": 120}` — `exp` saniye cinsinden token ömrüdür (varsayılan `JWT_EXPIRY=120` sn).
3. Sonraki isteklerde: `Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...`

**Public instance'da durum (canlı test, 11 Ara 2026):**

```http
POST https://api.cobalt.tools/
Accept: application/json
Content-Type: application/json

{"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "downloadMode": "auto", "videoQuality": "1080"}
```

yanıtı:

```json
{"status": "error", "error": {"code": "error.api.auth.jwt.missing"}}
```

Yani public instance pratikte **Turnstile → Bearer JWT** akışını bekliyor. `GET /` yanıtındaki `turnstileSitekey` de bunu doğruluyor. Bu anahtar `cobalt.tools` frontend'inin domain'i için tanımlıdır; kendi sitenizde bu sitekey ile Turnstile widget'ı çalıştırmanız beklenmez (izin ve domain kaydı gerekir).

---

## 3. İstek JSON şeması

Kaynak: `docs/api.md` tablosu ile `api/src/processing/schema.js` (Zod) birebir örtüşüyor. **Şema `.strict()`** — tabloda olmayan/yanlış isimli anahtar gönderirseniz istek reddedilir. `url` dışında her şey opsiyonel.

> ⚠️ Eski Cobalt örneklerindeki `downloadMode: "audioDownload"` gibi değerler **güncel değildir**. Güncel enum `auto / audio / mute` (bkz. aşağıdaki tablo ve `schema.js`). Benzer şekilde `audioBitrate`/`videoQuality` sayısal değil, **string** olarak gönderilir (`"1080"`, `"320"`).

### Genel alanlar

| Alan | Tip | Geçerli değerler | Varsayılan |
|---|---|---|---|
| `url` | string | Kaynak URL | **Zorunlu** |
| `downloadMode` | string | `auto` / `audio` / `mute` | `auto` |
| `videoQuality` | string | `max` / `4320` / `2160` / `1440` / `1080` / `720` / `480` / `360` / `240` / `144` | `1080` |
| `audioFormat` | string | `best` / `mp3` / `ogg` / `wav` / `opus` | `mp3` |
| `audioBitrate` | string | `320` / `256` / `128` / `96` / `64` / `8` (kbps) | `128` |
| `filenameStyle` | string | `classic` / `pretty` / `basic` / `nerdy` | `basic` |
| `disableMetadata` | boolean | Başlık/sanatçı vb. meta dosyaya gömülmesin mi | `false` |
| `alwaysProxy` | boolean | Gerekli olmasa da her dosyayı tunnel'dan geçir | `false` |
| `localProcessing` | string | `disabled` / `preferred` / `forced` | `disabled` |
| `subtitleLang` | string | Geçerli ISO 639-1 dil kodu (şemada 2–8 karakter) | — |

### YouTube'a özel alanlar

| Alan | Tip | Geçerli değerler | Varsayılan |
|---|---|---|---|
| `youtubeVideoCodec` | string | `h264` / `av1` / `vp9` | `h264` |
| `youtubeVideoContainer` | string | `auto` / `mp4` / `webm` / `mkv` | `auto` |
| `youtubeDubLang` | string | ISO 639-1 dil kodu | — |
| `youtubeBetterAudio` | boolean | Mümkünse daha kaliteli YouTube sesi tercih et | `false` |
| `youtubeHLS` | boolean | YouTube'da HLS formatları kullan (instance'da `ENABLE_DEPRECATED_YOUTUBE_HLS` kapalıysa yok sayılır) | `false` |

### Diğer servislere özel alanlar

| Alan | Tip | Açıklama | Varsayılan |
|---|---|---|---|
| `convertGif` | boolean | Twitter GIF'lerini gerçek GIF formatına çevir | `true` |
| `allowH265` | boolean | TikTok H265/HEVC videolarına izin ver | `false` |
| `tiktokFullAudio` | boolean | Videonun orijinal sesini indir | `false` |

### Örnek istek gövdeleri

Video (varsayılan kalite yeterliyse sadece `url` göndermek yeterli):

```json
{
  "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "downloadMode": "auto",
  "videoQuality": "1080",
  "youtubeVideoCodec": "h264",
  "youtubeVideoContainer": "auto",
  "filenameStyle": "basic"
}
```

Sadece ses (MP3, 320 kbps):

```json
{
  "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "downloadMode": "audio",
  "audioFormat": "mp3",
  "audioBitrate": "320"
}
```

Notlar:

- `localProcessing`'i `preferred`/`forced` yapmayın: `forced` olursa yanıt `local-processing` olur ve dosyayı tarayıcıda birleştirmeniz gerekir (ffmpeg.wasm vb.). Basit bir indirme sitesi için `disabled` (varsayılan) bırakın (bkz. §4).
- `youtubeHLS` deprecated kabul ediliyor: instance tarafında `ENABLE_DEPRECATED_YOUTUBE_HLS` ayarı `never` (varsayılan) ise alan yok sayılır, `key` ise sadece API-key'li istemcilere açılır (kaynak: `api-env-variables.md`).

---

## 4. Yanıt formatı

Yanıt gövdesi her zaman `status` içeren bir JSON nesnesidir. `status` değerleri:

- **`tunnel`** — Cobalt dosyayı sizin için proxy'liyor/remux/transcode ediyor; `url`'yi açmanız yeterli.
- **`redirect`** — Cobalt doğrudan servis URL'ine yönlendiriyor; `url` dış bağlantıdır.
- **`picker`** — Birden çok öğe var (ör. carousel); kullanıcıya seçim gösterilmeli.
- **`local-processing`** — Dosyalar proxy'leniyor ama remux/transcode'u **sizin tarafınızda** (tarayıcıda) yapmanız gerekiyor.
- **`error`** — Bir şeyler ters gitti; `error.code` makinada okunabilir hata kodudur.

### tunnel / redirect yanıtı

| Alan | Tip | Açıklama |
|---|---|---|
| `status` | string | `tunnel` veya `redirect` |
| `url` | string | Tunnel URL'i ya da harici bağlantı |
| `filename` | string | Cobalt'un ürettiği dosya adı |

Şemaya uygun örnek (auth nedeniyle canlıda tunnel alınamadığı için temsili):

```json
{
  "status": "tunnel",
  "url": "https://your-instance.example/tunnel?id=...&exp=...&sig=...",
  "filename": "Rick Astley - Never Gonna Give You Up.mp4"
}
```

### picker yanıtı

| Alan | Tip | Açıklama |
|---|---|---|
| `status` | string | `picker` |
| `audio` | string | (opsiyonel) Slayt gösterisinin genel arka plan sesi |
| `audioFilename` | string | (opsiyonel) `audio` varsa dosya adı |
| `picker` | array | Öğeler: `{type, url, thumb?}` — `type`: `photo` / `video` / `gif`, `thumb` opsiyonel |

```json
{
  "status": "picker",
  "picker": [
    {"type": "photo", "url": "https://...", "thumb": "https://..."},
    {"type": "video", "url": "https://...", "thumb": "https://..."}
  ]
}
```

YouTube tek video için normalde `picker` dönmez; yine de frontend'de dal olarak bulundurmakta fayda var (playlist/album gibi çoklu içeriklerde gerekebilir).

### error yanıtı

| Alan | Tip | Açıklama |
|---|---|---|
| `status` | string | `error` |
| `error.code` | string | Makinada okunabilir kod |
| `error.context` | object | (opsiyonel) `service` (kaynak servis), `limit` (süre veya rate-limit penceresi) |

Canlıda doğrulanmış örnekler:

```json
{"status": "error", "error": {"code": "error.api.auth.jwt.missing"}}
{"status": "error", "error": {"code": "error.api.header.accept"}}
```

Hata yanıtları HTTP olarak genelde `400` döner (canlı testte auth/header hataları `400` idi). Genel hata kod kataloğu için dokümanın "error response" bölümü ve repo içindeki error tanımları esas alınmalıdır; koda göre kullanıcıya anlamlı mesaj üretin, ham kodu olduğu gibi göstermeyin.

### local-processing yanıtı (özet)

| Alan | Tip | Açıklama |
|---|---|---|
| `status` | string | `local-processing` |
| `type` | string | `merge` / `mute` / `audio` / `gif` / `remux` |
| `service` | string | Kaynak servis (`youtube` vb.) |
| `tunnel` | string[] | Tunnel URL'leri |
| `output` | object | Çıktı detayları: `output.type` (MIME), `output.filename`, `output.metadata?`, `output.subtitles` |
| `audio` | object | (opsiyonel) `copy`, `format`, `bitrate`, `cover?`, `cropCover?` |
| `isHLS` | boolean | (opsiyonel) Çıktı HLS mi |

Bu dal ancak siz `localProcessing: "preferred"|"forced"` isterseniz **ya da** instance `FORCE_LOCAL_PROCESSING` ile buna zorlarsa gelir. Basit sitede bu dala düşmemek için `localProcessing`'i göndermeyin (varsayılan `disabled`).

### GET /tunnel (dosya akışı) notları

- Başlıklar: `Content-Length` (biliniyorsa), değilse `Estimated-Content-Length` (kaba tahmindir; kesin doğrulama için kullanmayın, ilerleme çubuğu için uygundur).
- Olası HTTP kodları: `200`, `401`, `403`, `404`, `429` (rate limit), `500`.
- Tunnel bilgisi RAM'de sınırlı süre tutulur (`TUNNEL_LIFESPAN`, varsayılan **90 sn**): bağlantıyı uzun süre saklayıp sonra kullanmaya kalkmayın, hemen indirtin.

---

## 5. Tarayıcıdan (CORS) doğrudan çağrılabilir mi? Kısıtlar

### CORS — teknik olarak evet (public instance'da canlı test)

`OPTIONS https://api.cobalt.tools/` isteği (11 Ara 2026) **204** ile şu başlıkları döndürdü:

```http
access-control-allow-origin: *
access-control-allow-methods: GET,POST
access-control-allow-headers: content-type,accept,authorization
access-control-expose-headers: Ratelimit-Limit,Ratelimit-Policy,Ratelimit-Remaining,Ratelimit-Reset
```

Yani `Access-Control-Allow-Origin: *` açık; tarayıcı `fetch` engeline takılmaz. Instance tarafında bu, `CORS_WILDCARD=1` (varsayılan) ayarıdır; `0` olursa `CORS_URL` tek kaynağa izin verir (kaynak: `api-env-variables.md`, "security" bölümü).

**Ama CORS açık olması kullanılabilir olduğu anlamına gelmez:**

1. Auth engeli: Public instance Turnstile JWT istiyor (`error.api.auth.jwt.missing`). JWT'nin ömrü kısa (`JWT_EXPIRY` varsayılan 120 sn) ve widget'ı `cobalt.tools` domain'i için kayıtlı — kendi domain'inizde bu sitekey işe yaramaz.
2. İzin şartı: Doküman, hosted instance'ların başka projelerde izinsiz kullanılmasını istemiyor.
3. YouTube: Public instance'ın `services` listesinden çıkarılmış durumda (test anı itibarıyla).

### Rate limit

- `GET /` hariç tüm endpoint'ler rate-limit'lidir; limit durumu `RateLimit-*` header'larıyla döner (canlıda `Ratelimit-Limit/Policy/Remaining/Reset` olarak expose ediliyor). Frontend `429`'da bu header'lara bakıp kullanıcıya bekleme süresi göstermelidir.
- Kod varsayılanları (`api-env-variables.md`): `RATELIMIT_WINDOW=60` sn içinde `RATELIMIT_MAX=20` istek (ana API), `SESSION_RATELIMIT_*` = 60 sn / 10, `TUNNEL_RATELIMIT_*` = 60 sn / 40. Bunlar **instance'da değiştirilebilir**; gerçek limitler header'lardan okunmalıdır.
- API key'li istemciler key bazlı limite sahiptir; key dosyasında `limit` tanımlı değilse `RATELIMIT_MAX` kullanılır, `"unlimited"` ise limit atlanır (kaynak: `protect-an-instance.md`).
- Medya süre limiti: `DURATION_LIMIT` varsayılan **10800 sn (3 saat)**.

### Pratik sonuç bu proje için

- Frontend'den doğrudan public instance'a YouTube indirme **güvenilir değildir** (auth + servis dışı bırakma + izin şartı).
- Doğru mimari: **Kendi Cobalt instance'ınızı kurun** (Docker; `docs/run-an-instance.md`) ve adresi frontend/backend yapılandırmasından verin. İsterseniz instance'a kendi API key'inizi tanımlayıp key'i **sadece backend'de** (veya kendiniz yönetiyorsanız şifreli şekilde) saklayın; key'i herkese açık JS dosyasına gömmeyin.
- Instance auth istemiyorsa (Turnstile yok, `API_AUTH_REQUIRED` kapalı) §6'daki örnekler aynen çalışır.

---

## 6. Örnekler

### curl (kendi instance'ınızda, auth'suz örnek)

```bash
curl -i -X POST https://your-instance.example/ \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=dQw4w9WgXcQ","downloadMode":"auto","videoQuality":"1080"}'
```

Public/instance-key'li kullanımda ekleyin:

```bash
-H "Authorization: Api-Key <SIZIN_KEYINIZ>"
# veya Turnstile sonrası:
# -H "Authorization: Bearer <JWT>"
```

### JavaScript fetch (tarayıcı)

```js
const API_BASE = "https://your-instance.example/"; // kendi instance adresiniz

async function cobaltDownload(url, { mode = "auto", quality = "1080" } = {}) {
  const res = await fetch(API_BASE, {
    method: "POST",
    headers: {
      "Accept": "application/json",
      "Content-Type": "application/json",
      // Gerekirse: "Authorization": "Api-Key " + KEY  // key'i public JS'e gömmeyin!
    },
    body: JSON.stringify({
      url,
      downloadMode: mode,       // "auto" | "audio" | "mute"
      videoQuality: quality,    // string: "1080", "720", "max" ...
      filenameStyle: "basic",
    }),
  });

  const data = await res.json();

  if (data.status === "tunnel" || data.status === "redirect") {
    // data.url doğrudan indirme/yönlendirme bağlantısıdır; data.filename önerilen addır.
    // Cross-origin <a download> tarayıcıda yok sayılır; sayfayı yönlendirin/açın:
    window.open(data.url, "_blank");
  } else if (data.status === "picker") {
    // data.picker: [{type: "photo"|"video"|"gif", url, thumb?}] -> seçim UI'ı gösterin
    console.log(data.picker);
  } else if (data.status === "local-processing") {
    // Basit sitede beklenmez (localProcessing göndermeyin). Gelirse tarayıcıda
    // remux/merge gerekir; şimdilik kullanıcıya hata bildirimi gösterin.
    throw new Error("local-processing desteklenmiyor");
  } else {
    // data.status === "error" -> data.error.code (ör. error.api.auth.jwt.missing,
    // error.api.header.accept)
    throw new Error("Cobalt hatası: " + (data.error?.code ?? "bilinmiyor"));
  }
}
```

Ses için: `cobaltDownload(url, { mode: "audio" })` ve gövdeye isterseniz `"audioFormat": "mp3", "audioBitrate": "320"` ekleyin.

---

## Kaynaklar

- Cobalt API dokümantasyonu: https://github.com/imputnet/cobalt/blob/main/docs/api.md
- API şeması (kod): https://github.com/imputnet/cobalt/blob/main/api/src/processing/schema.js
- Ortam değişkenleri (rate limit, CORS, auth): https://github.com/imputnet/cobalt/blob/main/docs/api-env-variables.md
- Instance koruma rehberi (Api-Key/Turnstile varsayılanları): https://github.com/imputnet/cobalt/blob/main/docs/protect-an-instance.md
- Instance kurulumu: https://github.com/imputnet/cobalt/blob/main/docs/run-an-instance.md
- Canlı testler: `GET/POST/OPTIONS https://api.cobalt.tools/` (11 Ara 2026; sürüm 11.7.1, commit `a636575b09de1fc55d9b8cd98cac88f5f2f16b42`)
