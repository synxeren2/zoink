# Yol Haritası — Faz Faz Geliştirme Planı

> Karar: Hedef **herkese açık site**. Eklenecekler: ilerleme çubuğu + toplu indirme,
> playlist desteği, altyazı + kapak görseli, çoklu site desteği (YouTube, TikTok,
> Instagram, X, SoundCloud vb. — yt-dlp 1000+ site destekler).
>
> Sıralama notu: Tarayıcıdan-doğrudan indirme alternatifi araştırması ve 360p sessiz
> video düzeltmesi süren ajanlar bitmeden `app.js` / `backend/server.py`'ye dokunulmaz.

## Mimari karar: Job (iş) sistemi

Mevcut senkron akış (`/api/download` isteği indirip dosyayı dönüyor) yerine iş sistemi:

| Endpoint | Açıklama |
|---|---|
| `POST /api/jobs` | İş açar. Gövdede: `url`, `kind` (`video`\|`audio`\|`subtitle`\|`thumbnail`), `format` (`mp4`\|`webm`\|`mp3`), `quality` (`1080`\|`720`\|`480`\|`360`), `audioBitrate` (`320`\|`128`), isteğe bağlı `subtitleLang` |
| `GET /api/jobs/{id}` | Durum: `queued`\|`downloading`\|`processing`\|`ready`\|`error`\|`cancelled`, `progress` (0-100), `speed`, `eta`, `title`, `filename`, `error` |
| `GET /api/jobs/{id}/download` | Hazır dosyayı `Content-Disposition: attachment` ile döner |
| `DELETE /api/jobs/{id}` | İşi iptal eder (çalışan yt-dlp süreci sonlandırılır) |
| `GET /api/info?url=` | Tek video: başlık, kanal, süre, küçük resim, altyazı dilleri. Playlist ise: `{type:"playlist", title, entries:[{id,title,duration,url}]}` |
| `GET /api/health` | Mevcut haliyle kalır: `{"ok": true, ...}` |

Uygulama notları:
- yt-dlp subprocess olarak çalıştırılır (`--progress-template` çıktısı ayrıştırılır),
  böylece gerçek yüzde + hız + iptal (terminate) mümkün olur.
- İndirilen dosyalar temp klasöründe iş bazlı saklanır; TTL (varsayılan 15 dk) sonrası
  temizlik görevi dosyaları ve kayıtları siler.
- Eski `GET /api/download` ucu geriye uyumluluk için bir süre daha kalabilir, ama
  ön yüz yeni iş sistemini kullanır.

## Faz 1 — Backend çekirdeği

- [x] Job yöneticisi: sözlük + kilit, iş başına thread/subprocess, eşzamanlılık sınırı
      (varsayılan en fazla 3 çalışan iş, fazlası `queued`)
- [x] `POST /api/jobs`, `GET /api/jobs/{id}`, `GET /api/jobs/{id}/download`, `DELETE /api/jobs/{id}`
- [x] `GET /api/info?url=` (tek video + playlist genişletme, `--flat-playlist` ile hızlı liste)
- [x] URL doğrulama: sadece `http/https`, playlist ve tek video URL'leri yt-dlp'ye bırakılır
- [x] `--max-filesize` ve süre sınırı ayarları (ortam değişkeni)
- [x] Hata durumunda yt-dlp stderr'inin son anlamlı satırları `error` alanında

## Faz 2 — Ön yüz: toplu indirme kuyruğu + playlist seçimi

- [x] Birden çok link yapıştırma (satır satır) ve tek tek ekleme
- [x] Her öğe için kart: küçük resim, başlık, ilerleme çubuğu (yüzde + hız), iptal butonu
- [x] Playlist analizinde öğe listesi + seçim (tümünü seç / hiçbiri / tek tek)
- [x] Sunucu yoksa mevcut tekil akış (tarayıcıdan yöntem + Cobalt yedeği) korunur

## Faz 3 — Altyazı ve kapak görseli

- [x] `kind: "subtitle"`: `--write-subs --write-auto-subs --sub-langs tr.*,en.* --convert-subs srt`
      (isteğe bağlı `subtitleLang`; ayrıca `--sub-format srt/best` ile doğrudan .srt denenir)
- [x] `kind: "thumbnail"`: `--write-thumbnail --convert-thumbnails jpg`
      (YouTube'da küçük resim URL'i zaten biliniyor; iş yine de sunucuda tek tip akar.
      ffmpeg yoksa dönüştürülemeyen orijinal görsel (örn. .webp) hazır işaretlenir)
- [x] Arayüzde indirme türü seçimi: Video / Ses / Altyazı (.srt) / Kapak
- [x] Çoklu site: YouTube dışı http/https URL'ler backend üzerinden (`/api/info` + job'lar);
      `validate_url` tek noktada, yerel/özel adresler SSRF korumalı reddedilir

## Faz 4 — Herkese açık site sertleştirme

- [x] Ortam değişkenleriyle ayar: `PORT`, `MAX_CONCURRENT`, `MAX_QUEUE`,
      `JOB_TTL_MINUTES`, `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_INFO_PER_MINUTE`,
      `MAX_FILE_MB` (varsayılan 2048; 0 = sınırsız), `MAX_PLAYLIST_ITEMS` (varsayılan 50),
      `MAX_DURATION_SECONDS` (varsayılan 10800; 0 = sınırsız), `TRUST_PROXY` (1 = X-Forwarded-For)
- [x] IP başına hız limiti (iş açma + info sıklığı; 429 Türkçe mesaj), kuyruk uzunluğu sınırı
- [x] Süre/boyut aşımında anlaşılır Türkçe hata mesajları
- [x] Kullanım şartları bloğu (kişisel kullanım, telif uyarısı, DMCA iletişim placeholder'ı) footer'a (`#terms` details)
- [x] README: VPS'te yayınlama adımları (gerekli paketler, ters vekil notu, port ayarı)
- [x] Bant genişliği uyarısı: limitsiz açık sunucu maliyetlidir, limitler bu yüzden var

## Kabul kriterleri (her fazda)

- `node --check app.js` ve `python tests/check_site.py` geçer (yeni uçlar için testler eklenir)
- Backend canlı test: `/api/health`, `/api/info`, tam bir job yaşam döngüsü
  (aç → ilerlemeyi izle → indir → iptal), küçük test videosu ile
- Video işlerinde ses kanalı garantisi: seçilen format muxed veya sesle birleştirilmiş
  (360p sessiz video kök nedeni ayrıca `docs/alternatif-indirme.md` içinde belgelenir)
