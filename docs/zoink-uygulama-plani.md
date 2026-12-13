# Zoink — Uygulama Planı: Android + Windows Masaüstü + Tanıtım Sitesi

> **Durum:** Planlama dokümanıdır. Bu görev kapsamında kod yazılmadı, site değiştirilmedi,
> repo yapısı kurulmadı. Buradaki kararlar Faz A–F'in başlangıç varsayımlarıdır; kanıt
> kapısı (özellikle Faz B) başarısız olursa ilgili karar yeniden açılır.
>
> **Tarih:** 13 Aralık 2026 · **Dil:** Türkçe · **Ölçek:** Tek geliştirici (solo) varsayımı.
>
> **Kesin kullanıcı kararları (bu planın girdisi, tekrar tartışılmadı):**
> Android = Kotlin + Jetpack Compose + Material 3. Windows = Tauri, mevcut web arayüzü/stili
> yeniden kullanılır, yt-dlp + ffmpeg gömülü/sidecar. Web sitesi tamamen tanıtım (landing)
> sitesine dönüşür; ekran görüntüleri Android + Windows uygulamalarındandır; APK ve Windows
> indirme butonları olur. İndirme sitesi işine şimdilik ara verilmiştir; web sürümü bu planda
> dondurulmuş bir geçiş ürünü olarak konumlanır (bkz. §2.4).

---

## 0. Yönetici özeti (tek sayfalık cevap)

**Birincil Android motoru önerisi: NewPipeExtractor + Android `MediaExtractor`/`MediaMuxer`
kopyalama-birleştirmesi. Plan B (kanıt kapısı başarısızsa): Seal'ın yolu — `youtubedl-android`
ile gömülü yt-dlp + ffmpeg.**

Gerekçe tek cümlede: NewPipe yolu saf JVM/Kotlin'dir, APK'yı küçük tutar (hedef: arm64'te
25 MB altı, Faz B'de ölçülecek — kanıt değil, kabul hedefi), F-Droid/GitHub dağıtımına
uygundur ve tarayıcı prototipindeki Mediabunny kopyalama-remux kanıtının birebir Android
karşılığıdır; buna karşılık bakım yükü (kendi indirici + muxer'ımızı yazmak) ve YouTube
kırılganlığı daha yüksektir, bu yüzden Faz B'nin başında 2–3 günlük zaman-kutulu bir kanıt
prototipi ve net bir "çıpa" (pivot) kriteri koyduk (§3.3, §7 Faz B).

**Windows motoru:** Tauri v2 + yt-dlp/ffmpeg `externalBin` sidecar'ları; frontend statik
dosyalar (mevcut `index.html`/`style.css` kalıbı) + Rust komut köprüsü (iş yaşam döngüsü
Rust'ta, olaylarla frontend'e ilerleme). Doğrudan JS `Command.sidecar` ile spawn önerilmez
(gerekçe §3.5).

**Web sitesi:** Vercel'deki statik site landing'e dönüşür; indirme arayüzü kaldırılır,
yerine kahraman bölümü + gerçek uygulama ekran görüntüleri + GitHub Releases'e bağlı
"Android APK indir" / "Windows indir" butonları gelir. Mevcut Python backend ve tarayıcı-içi
yollar bu dönüşümde **ürün olarak yaşamaya devam etmez**; referans/karar kaydı olarak repo'da
kalır (§2.4).

### En büyük üç risk

1. **YouTube extractor kırılganlığı (iki platformda da):** YouTube istemci/SABR/PoToken
   değişiklikleri analizi ve akış URL'lerini günler içinde kırabilir. NewPipeExtractor
   2026'da aylık tempoda (bazen hotfix'li) sürüm çıkardı; yine de her düzeltme yeni APK
   gerektirir. Windows'ta yt-dlp'nin kendinden-güncellemesi bu riski büyük ölçüde söndürür.
2. **MediaMuxer birleştirme sınırları:** `MediaMuxer` yalnızca uyumlu codec çiftlerini
   kabul eder (ör. avc1+mp4a → MP4). VP9/Opus ve AV1 her cihazda/Android sürümünde
   aynı davranmaz; A/V zaman damgası kayması riski vardır. Bu yüzden Faz B kanıt kapıdır.
3. **Lisans kilidi:** Hem NewPipeExtractor hem `youtubedl-android` hem Seal **GPL-3.0**'dır.
   Zoink'u bu motorlardan biriyle dağıtmak, uygulamanın (tümüyle olmasa da türev bütünün)
   GPL-3.0 ile kaynak açık yayımlanmasını gerektirir. Bu, ürün lisansı seçimi demektir ve
   ilk halka açık sürümden **önce** netleşmelidir (§8.2). Karar henüz yok — açık karar olarak işaretlendi.

---

## 1. Vizyon ve kapsam

### 1.1 Vizyon

"Linki yapıştır. Zoink'la." — kullanıcının kendi cihazında, sunucusuz ve hesapsız, linkten
dosyaya giden en kısa yol. Web sürümü bu fikri sunucu/egress maliyetleri ve tarayıcı CORS
duvarı (bkz. §2.3) nedeniyle tam gerçekleştiremedi; uygulama sürümleri indirmeyi cihazın
kendisine taşıyarak hem hız hem kalite tavanını (360p) kaldırır. Site, ürünü satan vitrin
olur; indirme işi uygulamalarda yapılır.

### 1.2 MVP kapsamı (v1)

**Android (Kotlin + Compose + Material 3)**

- Paylaş-intent ile link alma (`ACTION_SEND` text/plain) + ana ekranda yapıştırma/alan.
- Analiz: başlık, kanal, süre, küçük resim; format listesi (video-only/ses-only/muxed
  ayrımı dürüstçe etiketli — web sürümündeki "sessiz video" dersiyle aynı disiplin).
- Format seçimi: Video (boyutulı kalite basamakları), Ses (orijinal ses akımı; dönüştürme yok).
- Ön plan servisiyle indirme + bildirim (ilerleme %, hız/ETA benzeri metin, iptal aksiyonu).
- Kuyruk: tekli sıralı (MVP'de eşzamanlılık 1), iptal/tekrardene, Expozed hata mesajı.
- Geçmiş: indirilenler listesi (küçük resim, başlık, dosya, aç/paylaş).
- Ayarlar (minimal): varsayılan kalite, klasör bilgisi, uygulama hakkında/şartlar, sürüm bilgisi.

**Windows (Tauri v2)**

- Tek pencere ana görünüm: mevcut web arayüzünün görsel dilinde link alanı, mod sekmeleri,
  sonuç kartı, format ızgarası.
- Sürükle-bırak ile link metni bırakma (dosya sürükleme kapsam dışı; metin/URL bırakma).
- Kuyruk görünümü (mevcut web kuyruğu kalıbıyla aynı kartlar), ilerleme çubuğu + hız/ETA.
- yt-dlp otomatik güncelleme (arka planda, doğrulamalı; bkz. §3.5) + ffmpeg gömülü ilk sürümle.
- İndirme klasörü seçimi (sistem iletişim kutusu), tamamlanınca klasörü aç / dosyayı göster.
- Geçmiş ve şartlar/gizlilik metni (web'deki metnin aynısı, uygulama içine taşınmış).

### 1.3 v2 adayları (MVP'ye girmez)

| Aday | Not |
|---|---|
| Altyazı (.srt) ve kapak indirme | Windows'ta yt-dlp ile kolay; Android'de NewPipe yolu altyazı akımlarını ayrıca indirmeyi gerektirir — v2. |
| MP3'e dönüştürme / ses gömme (metadata) | Android NewPipe yolunda MediaMuxer dönüştürme yapmaz; Windows'ta ffmpeg ile zaten mümkün. Platform farkı dürüstçe yazılmalı. |
| Playlist toplu indirme | Web Faz 2'de vardı; uygulamalarda v2. Android'de NewPipe playlist ayrıştırması var ama MVP kapsamını şişirir. |
| Tema seçenekleri (light tema, dinamik renk) | MVP dark-first (§4). Light tema v2 adayıdır, sistemi ona göre kurarız ama MVP'de sunmayız. |
| Çoklu dil (i18n) | MVP tek dil (Türkçe) + İngilizce arayüz metinleri için altyapı (string resources) — çeviri v2. |
| Uygulama içi oynatma | **Kapsam dışı, net.** Zoink bir indiricidir; oynatıcı, akış, abonelik vb. eklenmez. |
| Hesap / bulut senkron | Kapsam dışı. Geçmiş/kuyruk cihazda kalır. |
| YouTube dışı sitelerin Android'de tam paritesi | NewPipe yalnızca 5 site destekler (§3.3). TikTok/Instagram/X/Vimeo vb. Android'de ancak Plan B (yt-dlp) motoruyla v2'de gelir. Windows'ta yt-dlp üzerinden desde MVP'de gelir. |

### 1.4 Bu planın yapmayacakları

- Yeni bir sunucu/backend kurmak, Vercel fonksiyonu yazmak, egress bütçesi üstlenmek.
- Tarayıcı-içi indirme yolunu (Piped/Invidious/Cobalt/Mediabunny) ürüne entegre etmek
  (kanıtları §2'de yalnızca tasarım girdisi olarak kullanılır).
- Play Store'a ilk sürümle çıkmak (§8.3).
- Repo yapısını bu görevde kurmak (yalnızca öneri §3.1).

---

## 2. Mevcut durum ve bu plana girdisi

### 2.1 Mevcut web sürümü ne yapıyor (incelenen dosyalar)

- `index.html` + `style.css` + `app.js`: koyu temalı, maskotlu tek sayfa indirme arayüzü.
  Hero'da hap URL kutusu, mod sekmeleri (Otomatik/Video/Ses (MP3)/Altyazı/Kapak), sonuç kartı
  ve format ızgarası, playlist seçim paneli, toplu kuyruk, geçmiş bölümü ve şartlar bloğu.
- `backend/server.py`: stdlib-only Python sunucu (port 8000). İş (job) sistemi
  (`queued → downloading → processing → ready/error/cancelled`), yt-dlp subprocess +
  ffmpeg birleştirmesi (`bestvideo[height<=Q]+bestaudio`, sessiz video koruması:
  çıplak `bestvideo` asla son çare değil), `/api/info`, hız limitleri, süre/boyut sınırları.
- Tarayıcıdan doğrudan yol: Piped (muxed 360p tavan) → Invidious (ses) → Cobalt zinciri.
- `docs/yol-haritasi.md`: Faz 1–4 tamamlanmış; hedef "herkese açık site" olarak yazılmış.
- `docs/kartsiz-kalici-ucretsiz-backend.md` ve `docs/alternatif-indirme.md`: tarayıcı-içi
  indirme araştırması ve canlı ölçümler (aşağıda özet).

### 2.2 Backend/Vercel durumu bu planda nasıl konumlanıyor (net cevap)

| Bileşen | Bu plandaki yeri | Karar |
|---|---|---|
| Vercel'de statik site (`index.html` kökü) | **Landing sitesi olur.** Domain ve Vercel projesi aynı kalır; içerik Faz E'de değişir. | Yaşar, rolü değişir. |
| `app.js`'teki indirme mantığı (proxy zinciri, kuyruk UI, geçmiş) | Landing'den kaldırılır. Kuyruk/geçmiş kart kalıpları ve "dürüst hata" dili Windows arayüzüne ve Android ekranlarına tasarım girdisi olur. Kod olduğu gibi taşınmaz; yeni bağlamda yeniden yazılır. | Dondurulur → Faz C/D'de referans. |
| `backend/` (Python sunucu) | Uygulamalara **gömülmez** ve herkese açık yayınlanmaz (egress maliyeti gerekçesi `docs/kartsiz-kalici-ucretsiz-backend.md` §3.3'te zaten yazılı). Format zinciri, sessiz-video kapısı ve job durum modeli, her iki uygulamanın da davranış şartnamesidir. Repo'da arşiv/referans olarak kalır; Faz E sonrası "arşiv" etiketi konuşulur (bu planın kararı değil). | Dondurulur, referans doküman. |
| Tarayıcı-içi yollar (Piped/Invidious/Cobalt) | Üründe yaşamaz. CORS bulguları (§2.3) yalnızca "neden native uygulama" sorusunun cevabıdır. | Emekliye ayrılır. |
| `docs/` altındaki araştırma raporları | Karar geçmişi olarak kalır. Bu plan onların üstüne yazılır, onları silmez. | Kalır. |
| `tests/check_site.py` | Landing dönüşümünde (Faz E) id sözleşmesi değişeceği için testler o fazda güncellenir; bu plan test yazmaz. | Faz E kalemi. |

### 2.3 Tarayıcı-içi bulgulardan uygulamaya taşınan dersler

`docs/kartsiz-kalici-ucretsiz-backend.md` (11 Ara 2026 ölçümleri) + `docs/alternatif-indirme.md`
özeti; planın geri kalanı bunlara dayanır:

1. **CORS duvarı:** `googlevideo` medya uçları ve Innertube player ucu yabancı origin'lere
   `Access-Control-Allow-Origin` vermez (ölçüldü). Tarayıcıda doğrudan fetch/blob yolu
   kapalıdır; `<a download>` yalnızca navigasyondur ve adaptive (video-only) akımlar
   sessiz dosya üretir. **Uygulamada bu duvar yoktur** — native istemci CORS'a tabi değildir.
   Uygulama fikrinin en güçlü teknik gerekçesi budur.
2. **Mediabunny remux prototipi (§1.3, Node kanıtı):** itag136 (720p avc1, video-only) +
   itag140 (m4a aac) → paket-kopyalama ile tek MP4, iki track doğrulandı, remux 0,14 sn.
   Çıktı 3.478.009 bayt, süreler V 161,72 sn / A 161,77 sn. Ders: **encode etmeden,
   paket kopyalayarak birleştirme ucuz ve kanıtlıdır** — Android karşılığı
   `MediaExtractor`+`MediaMuxer` kopyalamasıdır (§3.4). Prototip Node'da koşuldu,
   siteye entegre edilmedi; planda "kanıt" olarak anılır, "entegre edildi" denmez.
3. **Zor video `cECD87asNEo`:** Piped instance'ları 500 bot engeli, Invidious'ta muxed yok
   (`formatStreams=0`). Bu video, web yolunun "sessiz ses dosyasını başarı diye sunmama"
   kapısının testidir. Aynı video, Faz B ve Faz C kabul kriterlerinin merkezindedir.
4. **youtubei.js kırılganlığı:** WEB/ANDROID istemcilerinde `decipher` URL üretemedi,
   iOS `getInfo` parser'da düştü. Innertube tabanlı yol tek başına güvenilir değildir —
   Android motoru seçiminde bu, "hangi extractor kütüphanesi" sorusunu kritik yapar (§3.3).
5. **Public Cobalt instance'ı kullanılamaz** (Turnstile + YouTube servis listesinden çıkarılmış).
   Kendi instance'ı şartı, sunucusuz vaatle çelişir; uygulamalar bu bağımlılığı kaldırır.

### 2.4 "Web sürümü" olarak konumlandırma (tek paragraf)

Web sürümü bu planla *kapatılmaz*, *dondurulur*: Faz E'ye kadar Vercel'deki hâliyle
durur (kullanıcının kararı: indirme sitesi işine ara verildi). Uygulamalar çıkıp landing
yayına girdiğinde web indirme arayüzü kaldırılır ve site yalnızca vitrin olur. Bu, geriye
dönük bir itiraf değil, sıralama kararıdır: önce ürün (uygulamalar), sonra vitrin (site).
Faz E bu yüzden Faz A–D'den sonra gelir; ekran görüntüleri gerçek uygulamalardan alınır.

---

## 3. Mimari

### 3.1 Repo yapısı önerisi (kurulmadı — yalnızca öneri)

Tek repo (`synxeren2/zoink`), üç ürün. Kökteki mevcut dosyalar landing'e dönüşene kadar
olduğu gibi yaşar; yeni klasörler yanlarına eklenir, mevcutlar taşınmaz (bu görevde de taşınmadı).

```
youtube-indir/                 # repo kökü (web sürümü kökte yaşamaya devam eder)
├── index.html  style.css  app.js     # web sürümü → Faz E'de landing'e dönüşür
├── backend/                          # dondurulmuş referans (ürün değil)
├── assets/                           # marka tek kaynağı: logo.svg, mascot.svg, favicon.svg
├── docs/                             # bu plan + araştırma raporları
├── tests/
│
├── android/                          # YENİ (Faz A): Gradle kökü
│   ├── settings.gradle.kts  build.gradle.kts
│   └── app/                          # Kotlin + Compose tek modül (MVP için yeterli)
│       └── src/main/
│           ├── java/.../zoink/       # ui/ domain/ data/ service/
│           └── res/                  # ikonlar, temalar, mipmap (assets/'ten türetilir)
│
├── desktop/                          # YENİ (Faz C): Tauri uygulaması
│   ├── ui/                           # statik frontend (index.html kalıbı, style.css türevi)
│   └── src-tauri/                    # Rust: komutlar, sidecar yönetimi, tauri.conf.json
│       └── binaries/                 # yt-dlp-<target>.exe, ffmpeg-<target>.exe (CI'da indirilir, repo'ya girmez)
│
└── .github/workflows/                # Faz F: release.yml (tag → APK + Windows kurulumu)
```

**Ortak çekirdek var mı? Dürüst cevap: hayır, kod paylaşımı yoktur.**

- Android = Kotlin/JVM. Windows = Rust + HTML/CSS/JS. İkisi arasında paylaşılabilir bir
  indirme çekirdeği yoktur; paylaşılan şeyler şunlardır ve yalnızca şunlardır:
  1. **Marka varlıkları:** `assets/logo.svg`, `assets/mascot.svg` tek kaynaktır; Android
     ikonları/vector drawable'ları ve Windows ikonları bunlardan türetilir (§4.4).
  2. **Davranış şartnamesi:** job durum makinesi (`queued/downloading/processing/ready/
     error/cancelled`), format seçim zinciri kuralı, **sessiz-video kapısı** (video isteğinde
     ses track'i olmayan çıktı asla başarılı sayılmaz — web `docs/alternatif-indirme.md`
     ve backend moov/ffprobe doğrulamasındaki kuralın uygulama karşılığı), hata dili.
  3. **Veri şeması taslağı:** kuyruk/geçmiş kayıt alanları (aşağıda §3.2) iki platformda
     aynı isimlerle tutulur; bu bir "ortak kütüphane" değil, kopyalanan bir sözleşmedir.
  4. **Test fikstürü linkleri:** `cECD87asNEo`, `dQw4w9WgXcQ` vb. kabul videoları (§7).
- Marka varlıklarının tek kaynak olması, türetme adımlarının (SVG → PNG/ICO/dip) her
  platformda elle yapılması demektir; otomasyon Faz F bonusudur, MVP şartı değildir.

### 3.2 Ortak davranış sözleşmesi (iki platformda da aynı)

- **Durumlar:** `queued → analyzing → downloading → processing(mux/merge) → ready | error | cancelled`.
  Web backend'deki durumların aynısı + bir `analyzing` ara durumu (uygulamalarda analiz
  ayrı adım olduğu için).
- **Sessiz-video kapısı:** Video çıktısı, mux/merge sonrası **hem video hem ses track'i**
  doğrulamadan `ready` olmaz. Android'de `MediaExtractor` ile track sayımı, Windows'ta
  yt-dlp çıktısının ffprobe ile doğrulanması (veya yt-dlp'nin kendi birleştirme başarısı +
  dosya kontrolü). Kapıyı geçemeyen çıktı silinir, hata kullanıcıya dürüstçe söylenir.
- **Kayıt alanları (kuyruk/geçmiş):** `id, url, title, uploader, durationSec, thumbUrl,
  kind(video|audio), formatLabel, qualityLabel, localPath/uri, status, errorText, createdAt`.
- **Hata dili:** Kısa, Türkçe, neyin neden olmadığı + sonraki adım ("İnternet bağlantın
  kesildi", "YouTube bu videoda izin vermedi; güncellemeyi bekle" gibi). Ham extractor
  çıktısı kullanıcıya gösterilmez; ayrıntılı log yalnızca "Ayarlar → Tanılama" altında
  (varsa) tutulur.

### 3.3 Android indirme motoru kararı — kanıt karşılaştırması ve birincil öneri

İki yol da 13 Aralık 2026'da GitHub'dan canlı kontrol edildi (sürümler, lisanslar,
aktivite). Aşağıdaki sayılar ölçüm gününün fotoğrafıdır; Faz A/B başlangıcında yeniden
doğrulanmalıdır.

#### Yol 1 — NewPipeExtractor + MediaMuxer (birincil öneri)

- **Ne:** TeamNewPipe'ın Java kütüphanesi (`com.github.teamnewpipe:NewPipeExtractor`,
  JitPack; ayrıca Maven Central snapshot). Akış URL'lerini ve meta veriyi verir;
  indirme ve birleştirmeyi uygulama yazar.
- **Güncel durum (13 Ara 2026):** En son sürüm **v0.27.1 (10 Kas 2026)**; repo'ya son push
  11 Ara 2026. 2026 sürüm temposu: v0.25.1 (28 Oca, hotfix) → v0.25.2 (5 Şub) → v0.26.0
  (22 Şub) → v0.26.1 (10 Nis) → v0.26.2 (23 May) → v0.26.3 (9 Haz) → v0.26.4 (20 Tem) →
  v0.26.5 (15 Ağu, hotfix) → v0.27.0 (7 Kas) → v0.27.1 (10 Kas). Yani kabaca **aylık**
  tempo, kimi zaman sürüm içi hotfix.
- **Kırılma/güncelleme modeli:** YouTube değişiklikleri (SABR zorlaması, istemci kaldırma,
  PoToken üretilemezliği — v0.27.0 notlarında Android/iOS PoToken metotları kaldırıldı)
  düzeltmeyi kütüphane sürümüne bağlar. **Her düzeltme yeni APK demektir.** Snapshot'lar
  (commit hash, 90 gün geçerli) acil yamayı CI'da hızlandırabilir ama kullanıcı yine APK
  güncellemek zorundadır. Maliyet: bakım kadansı ≈ ayda bir sürüm takibi + gerektiğinde
  hotfix APK. Bunu CI otomatikleştirir (§6), insan yalnızca sürüm numarasını artırır.
- **Birleştirme uygunluğu:** Adaptive'ler (video-only + audio-only) `MediaExtractor`
  demux + `MediaMuxer` mux ile **paket kopyalanarak** birleştirilir — Mediabunny
  prototipinin Android karşılığı. Sınırlar (§3.4): yalnızca uyumlu çiftler
  (avc1+mp4a → MP4; vp9+opus → WebM denemesi gerekir), A/V başlangıç zamanı hizalama riski.
- **Desteklenen siteler (README):** YouTube, SoundCloud, media.ccc.de, PeerTube, Bandcamp.
  **Yalnızca 5 site.** TikTok/Instagram/X/Vimeo vb. yoktur. MVP kapsamı "YouTube ağırlıklı"
  olarak tanımlanırsa kabul edilebilir; çoklu-site paritesi istenirse bu yol yetmez.
- **Lisans: GPL-3.0.** Uygulama, kütüphaneyle birlikte dağıtıldığında tamamı GPL olmalı
  (kaynak açık). Bu bir engel değilse sorun yok; ileride kapalı lisans düşünülüyorsa
  bu yol en baştan kapanır — açık karar (§8.2).
- **APK boyutu:** Python/native yük yok; kütüphane + bağımlılıkları (Rhino JS, jsoup,
  okhttp, protobuf-lite, gson) birkaç MB mertebesindedir. Kesin sayı **Faz B'de ölçülecek**
  kabul hedefi: arm64 APK < 25 MB. Kanıtlanmış sayı olarak yazılamaz.
- **F-Droid/GitHub uygunluğu:** Mükemmel. Saf JVM, tekrar üretilebilir derleme,
  ağ-bağımlı binary indirme yok. NewPipe'ın kendisi de bu kanalla dağıtılır (bilinen örüntü).

#### Yol 2 — Seal'ın yolu: `youtubedl-android` (yt-dlp + Python + ffmpeg gömülü)

- **Ne:** Seal (31,6k yıldız) bu kütüphaneyi kullanır: Python 3.11 runtime'ı + yt-dlp
  + ffmpeg native kütüphaneleri APK içinde; Kotlin tarafı yalnızca ince bir sarmalayıcı.
  Seal'ın kendisi GPL-3.0, Material 3 + Compose arayüzüyle bu planın Android arayüzüne
  en yakın yaşayan örnektir (referans olarak incelenebilir, kodu kopyalamak lisans
  gerektirir).
- **Güncel durum (13 Ara 2026):** `youtubedl-android` en son **0.18.1 (16 Kas 2025,
  ön-sürüm etiketiyle)**; 0.18.0 (27 Eyl 2025, 16 KB sayfa desteği), 0.17.4 (25 Nis 2025).
  Seal'ın son kararlı sürümü **1.13.1 (16 Eki 2024)**, son ön-sürüm 2.0.0-alpha.5
  (29 Kas 2024) — ancak Seal reposu 25 Kas 2026'da push almış. Yani: **kütüphane ve
  uygulama canlı ama sürüm temposu NewPipe'ın gerisinde.** (Chaquopy alternatifi ayrıca
  incelendi: Python SDK'sı aktif — 17.2.0, 26 Eki 2026 — fakat sıfırdan Python gömme +
  yt-dlp paketleme işi `youtubedl-android`'inkinden büyüktür; kendi başına karar gerekçesi olmaz.)
- **Kırılma/güncelleme modeli: bu yolun en güçlü yanı.** Kütüphanenin `updateYoutubeDL`
  API'si yt-dlp'yi uygulama içinden (stable/nightly kanal) günceller. yt-dlp haftalık
  (bazen daha sık) sürüm çıkarır (en güncel: 2026.12.12, 13 Ara 2026) ve YouTube
  düzeltmeleri APK beklemez. Kullanıcı tarafında görünmez, bakım tarafında devrimdir.
  Bedeli: F-Droid bunu Seal'da **"Non-Free Network Services" anti-feature**'ı olarak
  işaretler ("Relies on GitHub API to check and download yt-dlp updates") — kabul edilmiş
  ama not edilmiş bir ödünleşme.
- **Birleştirme:** ffmpeg her çifti birleştirir/dönüştürür (MP3 çıkarımı, altyazı gömme,
  kapak). Sessiz-video riski yt-dlp'nin kendi zinciriyle yönetilir. Kapsam en genişidir:
  yt-dlp'nin desteklediği 1000+ site.
- **APK boyutu (ölçüldü):** Seal 1.13.1 arm64-v8a APK **43.069.442 bayt (~41 MiB)**,
  armeabi-v7a 40,6 MB, **universal 144.991.600 bayt (~145 MB)**.. ABI-split olmadan
  dağıtılamaz; ilk izlenimde "43 MB indirici" algısı oluşur. Python başlatma maliyeti
  (ilk init'te runtime çıkarımı) ve RAM/pil yükü de bu yolun görünür maliyetidir.
- **Lisans:** Kütüphane ve Seal **GPL-3.0**. yt-dlp'nin kendisinin lisansı Unlicense'dır
  ama gömülü kütüphane GPL olduğu için pratik sonuç Yol 1 ile aynıdır.
- **Scoped storage pürüzü:** Kütüphane README'si Android 10+'da yalnızca `Download/` ve
  `Documents/` altına yazabildiğini belgeler. `MediaStore` tabanlı çıktı stratejisi
  (Yol 1) bunu doğal çözer; Yol 2'de ayrıca uğraşılır.

#### Karşılaştırma ve karar

| Kriter | Yol 1: NewPipe + MediaMuxer | Yol 2: youtubedl-android (Seal yolu) |
|---|---|---|
| Bakım yükü | Yazılacak indirici+muxer (tek seferlik büyük) + aylık kütüphane sürüm takibi, APK başına hotfix | Sarmalayıcı ince; asıl yük, kütüphanenin tempo/stabilitesini izlemek |
| YouTube kırılganlığına yanıt | NewPipe sürümü + yeni APK (günler) | Uygulama-içi yt-dlp güncellemesi (saatler, APK'sız) |
| APK boyutu | Küçük (hedef <25 MB arm64; ölçülecek) | 41–43 MB (arm64, ölçüldü); universal ~145 MB |
| Site kapsamı | 5 site | 1000+ site (mevcut web vaadiyle tam parite) |
| Dönüştürme (MP3 vb.) | Yok (yalnızca kopyalama) | Var (ffmpeg) |
| F-Droid/GitHub | Tertemiz, anti-feature yok | F-Droid'ta NonFreeNet anti-feature etiketi var; GitHub'da sorunsuz |
| Lisans | GPL-3.0 | GPL-3.0 (aynı sonuç) |
| Kod yaşam döngüsü (Ara 2026 fotoğrafı) | Aylık sürüm, aktif push (11 Ara 2026) | Kütüphane 2025 sonbaharından beri sürümsüz; uygulama reposu aktif ama sürümsüz |
| En büyük bilinmeyen | MediaMuxer çift uyumu + A/V senkronu (Faz B kanıtı çözer) | Python init/başlatma süresi, scoped-storage, kullanıcının 43 MB algısı |

**Karar: Birincil = Yol 1 (NewPipeExtractor + MediaMuxer).** Gerekçe: MVP kapsamı
"özellikle YouTube" olarak dürüstçe daraltılabilir (§1.2); Zoink'un Android'de ilk izlenimi
küçük, hızlı, native bir APK olmalıdır; Windows tarafı zaten yt-dlp ile tam çoklu-site
kapsamını taşıyacaktır, Android'de aynı kapsamı zorlamak 43 MB+Python maliyetini getirir;
ve MediaMuxer kopyalama-birleştirmesi Mediabunny prototipiyle aynı ilkeden kanıtlıdır.

**Çıpa (pivot) kriteri — açık ve önceden yazıldı:** Faz B kanıt prototipi aşağıdaki
koşullardan birini üretirse birincil karar Yol 2'ye döner ve arayüz katmanı
(`Extractor` arayüzünün arkasında) değişmeden motor değişir:

1. `cECD87asNEo` 720p (avc1+mp4a) MediaMuxer ile iki-track MP4 üretilemezse, veya
2. `dQw4w9WgXcQ` istenen kalitede sesli çıktı üretilemezse (SABR/PoToken/istemci engeli), veya
3. Kanıt prototipi 3 günlük zaman kutusunu aşarsa ve hâlâ uçtan uca çıktı yoksa.

O durumda Faz B, Yol 2 ile yeniden yazılır; APK boyutu kabul kriteri ABI-split ile
"arm64 < 50 MB" olarak güncellenir ve F-Droid NonFreeNet etiketi göze alınır.
**İki motor aynı anda yazılmaz** — bu, kapsam patlamasını önlemek için kesin kuraldır.

> **Durum notu (13 Ara 2026, Faz B motor turu):** Yol 1 motoru entegre edildi —
> NewPipeExtractor v0.27.1 (JitPack, build `ok`, commit `6ce85c1…`) + `OkHttpDownloader`
> ile analiz; saf domain seçim mantığı (`FormatSelector`: extractor'daki **tüm**
> yükseklikler/bitrate kombinasyonları, her satırda kesin/yaklaşık/bilinmiyor boyut);
> foreground service (`dataSync`) ile OkHttp akış indirme, `MediaExtractor`/`MediaMuxer`
> kopyalama-remux (çıktı video+ses track probe'u ile doğrulanır, sessiz video kapısı),
> `MediaStore` çıktısı (`Downloads/Zoink` / `Music/Zoink`), bildirimden/ekrandan iptal ve
> Türkçe hata çevirisi. Birim testler (URL ayrıştırma, seçim/boyut kuralları, hata çevirisi)
> CI'da koşar: ilk koşulardaki Maven Central `429` rate-limit'i, Google Maven aynası +
> 3 denemeli tekrar ile aşıldı. **CI kanıtı:**
> [49121350016](https://github.com/synxeren2/zoink/actions/runs/49121350016) (yeşil:
> `testDebugUnitTest` + `assembleDebug`). Debug APK boyutu **11.818.512 bayt (~11,3 MB)**;
> release/arm64 ölçümü release turundadır. **Lisans:** köke GPL-3.0 `LICENSE` eklendi —
> NewPipeExtractor GPL-3.0 olduğundan repo GPL-3.0 ile yayımlanır (§8.2'deki açık karar
> bu turda "GPL ile devam" yönünde uygulandı; kullanıcı aksini isterse motor kararı
> yeniden açılır). **Cihaz testi BEKLİYOR (bu turda yapılamadı):** `adb devices` boş
> döndü (telefon bağlı değil); `cECD87asNEo` 720p çift + kısa video 360p kanıtı, cihaz
> bağlandığında yapılacak turda kapanacak — Faz B'nin kanıt kapısı o tura kadar açık
> sayılır, çıpa kriteri (§3.3) o kanıta bağlıdır. Kuyruk/Geçmiş dolması, küçük resim
> (Coil) ve URL tazeleme Faz D kalemleridir.

> Not: MVP'de çoklu-site paritesi (TikTok vb.) şart koşulursa karar otomatik olarak
> Yol 2'ye döner. Bu, kullanıcının vereceği açık bir karardır (§9).

### 3.4 Android indirme ve birleştirme tasarımı

```
Paylaş-intent / yapıştır
    → Analiz (NewPipe: stream info; aynı URL oturumunda taze akış URL'leri)
    → Format seçimi (kullanıcı)
    → Ön-plan servisi: kuyruktan sıradaki iş
        ├─ tek akım (ses-only veya muxed): dosyayı MediaStore'a akıtarak indir
        └─ ayrı video+ses: iki dosyayı indir → MediaMuxer kopyalama-birleştirme → MP4/WebM
    → Çıktı doğrulama (track kontrolü) → geçmişe yaz → bildirim "hazır"
```

Tasarım noktaları:

- **Akış URL'leri süreli ve kimi zaman IP'ye bağlıdır** (web bulgularıyla aynı ders).
  Analizden inmeye kadar geçen süre kısa tutulur; süresi dolmuş URL ile 403 alınırsa
  iş, sessizce **bir kez yeniden analiz** edilip taze URL ile baştan denenir. Yarım
  kalan indirme, aynı URL oturumu içinde Range ile sürdürülebilir; URL yenilenirse
  baştan başlanır (kullanıcıya "bağlantı yenilendi, baştan başlıyor" notu).
- **MediaMuxer ikili kuralı:** Yalnızca uyumlu çiftler birleştirilir:
  - MP4 hedefi: `avc1` video + `mp4a/aac` ses (itag 137/136 + 140 ailesi).
  - WebM hedefi: `vp9` + `opus` (cihaz/Android sürümüne göre deneme; tutmazsa MP4 çiftine düşülür).
  - AV1 (`av01`) MVP'de birleştirme adayı değildir; listede "önerilen kalite" dışına
    dürüstçe işaretlenir veya yalnızca muxed tek akım varsa sunulur.
  - Hiçbir uyumlu çift yoksa **muxed tek akım** (varsa) sunulur; o da yoksa hata —
    sessiz video asla "video" diye indirilecek şekilde listelenmez (mevcut ürün kuralı).
- **A/V senkronu:** İki akımın paketleri `MediaExtractor`'dan kendi zaman damgalarıyla
  okunur; başlangıç ofseti düzenlenmezse ilk saniyelerde kayma/takılma görülebilir.
  Kanıt prototipi, çıktıyı `MediaExtractor` ile yeniden açıp her iki track'in süresini
  ve ilk paket zamanlarını karşılaştırır (Mediabunny prototipindeki probe'un karşılığı).
- **Çıktı:** `MediaStore` (`Downloads/Zoink` koleksiyonu, `IS_PENDING` bayrağıyla),
  `MANAGE_EXTERNAL_STORAGE` izni **istenmez** (F-Droid/Play incelemesinde sorun çıkarır;
  Faz A ivme hedefi: izin listesi ağ + bildirim + ön-plan servisi + medya okuma ile sınırlı).
- **Servis:** Foreground Service (Android 14+ için tip bildirimi gerekir —
  indirme işi için uygun tip/justification Faz B'de cihazda doğrulanacak açık
  teknik karardır; Seal'ın F-Droid kaydı `specialUse` örneğini gösterir, inceleme
  yükü not edilir). Kuyruk servis içinde tek iş yürütür (MVP paralellik = 1;
  pill/bant genişliği ve muxer CPU'su gerekçesi).
- **Ses isteği:** Orijinal ses akımı olduğu gibi kaydedilir (örn. `.m4a`, uzantısı gerçek
  formatından gelir). "MP3" etiketi **kullanılmaz**; web sürümünün dürüstlük disiplini aynen geçerli.

### 3.5 Windows (Tauri) tasarımı

**Frontend kalıbı kararı:** Statik dosyalar + **Rust komut köprüsü** (birincil).
Yani `desktop/ui/` altında mevcut `index.html`/`style.css` diliyle yazılmış statik bir
arayüz; veri katmanı `fetch('/api/...')` yerine Tauri `invoke()` komutlarına ve
`listen()` olaylarına bağlanır.

Alternatif — yt-dlp'yi tamamen JS `Command.sidecar` ile doğrudan çağırmak — **önerilmez**:

1. Tauri v2 shell eklentisinin yetenek (capability) sistemi, sidecar argümanlarını
   kesin liste/`validator` regex'i ile kısıtlar. yt-dlp argümanları (URL, format, şablon)
   serbest biçimli olduğu için JS tarafında ya çok gevşek bir yetenek (güvenlik yüzeyi
   büyür) ya da kırılgan desenler gerekir. Rust komutunun içinde argümanlar tip güvenli
   kurulur; JS'e yalnızca alanlar (url, kalite enum'ı) geçer.
2. İş yaşam döngüsü (sıralama, iptal/kill, stdout ayrıştırma, hız/ETA üretimi) tek
   bir yerde (Rust) durmalıdır — backend'deki job yöneticisinin karşılığıdır.
3. `spawn` olayları (stdout satırları) Rust'tan `emit` ile frontend'e gider; frontend
   yalnızca DOM/Zoom'u boyar. Yarım kalan iş, pencere yenilense bile Rust tarafında
   izlenebilir kalır.

Faz C iskeleti, kanıt üretmek için ilk günlerde JS sidecar ile hızlı bir deneme yapabilir;
ürün kalıbı Rust köprüsüdür, deneme kalıbı ürüne taşınmaz.

**Sidecar mekanizması (Tauri v2 resmî dokümanıyla doğrulandı, 13 Ara 2026):**

- `tauri.conf.json` → `bundle.externalBin: ["binaries/yt-dlp", "binaries/ffmpeg"]`.
  Her binary, dosya adının sonuna hedef üçlüsünü (target triple) alarak paketlenir:
  örn. Windows x64 için `yt-dlp-x86_64-pc-windows-msvc.exe`,
  `ffmpeg-x86_64-pc-windows-msvc.exe`. ARM64 Windows istenirse
  `aarch64-pc-windows-msvc` üçlüsüyle ikinci takım gerekir (yt-dlp'nin resmi
  `yt-dlp_arm64.exe` sürümü mevcut, 22,9 MB; 13 Ara 2026 sürümü 2026.12.12).
  **İlk sürüm yalnızca x64 hedefler**; ARM64 "v2 adayı" olarak işaretlenir.
- Çalıştırma: `tauri_plugin_shell::ShellExt::sidecar(...)` (Rust) veya
  `@tauri-apps/plugin-shell` `Command.sidecar` (JS); ikisinde de `shell:allow-spawn`
  yeteneği gerekir. Bu planda çağrı Rust'tan yapılır (§ üstü gerekçe).
- Binary'ler repo'ya **girilmez** (`desktop/src-tauri/binaries/` gitignore'da);
  CI (ve yerel geliştirmede bir indir-indirici script) sürümü sabitlenmiş
  yt-dlp + ffmpeg'i indirip hedef üçlüsüyle adlandırır (§6).
- **Boyut fotoğrafı:** yt-dlp.exe (resmi PyInstaller) ~23,7 MB; ffmpeg resmi/genel
  build'leri platforma göre değişir (çoğu dağıtımda 70–120 MB aralığında exe seti).
  Toplam kurulum boyutu Faz C'de ölçülecek kalemdir; "küçük kurulum" iddiası yapılamaz.
  ffmpeg build'inin lisans bayrakları kurulumdan önce doğrulanmalıdır (§8.2).

**yt-dlp otomatik güncelleme stratejisi (öneri):**

1. Kurulum, **pinned** (sürümü sabit) bir yt-dlp.exe ile gelir — internet olmadan da çalışır.
2. Açılışta (günde en fazla bir kez) arka planda yeni sürüm kontrolü: GitHub Releases API
   (`yt-dlp/yt-dlp` latest) → yeni sürüm varsa, `yt-dlp.exe`nin kendi `-U` (self-update)
   yeteneği **kullanılmaz**; bunun yerine binary, uygulama veri klasörüne
   (`%LOCALAPPDATA%\zoink\bin\`) indirilir, resmi `SHA2-256SUMS` ile hash'i doğrulanır,
   ancak ondan sonra canlıya alınır. (Self-update, kurulum klasörünün yazılabilirliğini
   ve imzasız binary değişimini AV/SmartScreen'e bırakır; kontrollü yol daha güvenlidir.)
3. Çalıştırma önceliği: veri klasöründeki doğrulanmış yeni binary > paketlenmiş pinned.
   Güncelleme başarısız olursa paketlenmiş sürümle devam edilir, kullanıcıya çökmüş bir
   durum gösterilmez; "Ayarlar → yt-dlp sürümü: X (güncel)" bilgisi görünür kalır.
4. ffmpeg güncellenmez (uygulama sürümüyle gelir); ffmpeg'de sessiz ikame riski yoktur.
5. Bu akış, F-Droid'taki NonFreeNet tartışmasının Windows karşılığıdır ama masaüstünde
   dağıtım kanalı zaten GitHub'dur; yine de indirme kaynağı ve hash doğrulaması
   "Hakkında" bölümünde açıkça yazılır.

**İş akışı (Rust tarafında):** `analyze(url)` → komut; indirme işleri Rust'ta bir
job yöneticisinde tutulur (en fazla 2 eşzamanlı — web backend varsayılanı 3 idi,
masaüstünde kullanıcı makinesi olduğu için sorun değil; sayı ayarı Faz C kabulünde netleşir).
yt-dlp stdout'u `--progress-template` ile ayrıştırılır (backend'deki desenin aynısı),
olay olarak frontend'e `%`, hız, ETA yansır. İptal, child process'i sonlandırır.
İndirme klasörü seçimi Tauri dialog eklentisiyle; tamamlanınca sistem dosya
yöneticisinde gösterme (opener eklentisi) kullanılır.

### 3.6 Hata ve yeniden deneme akışları (iki platform)

| Durum | Davranış |
|---|---|
| Analiz/hızlı indirme hatası (ağ, 403, bot engeli) | İş kısa bir "yeniden analiz + bir kez daha dene" ile kendi kendini iyileştirir; ikinci hata kullanıcıya tek cümlelik Türkçe mesaj + **Tekrar dene** butonu. |
| Akış URL'si süresi dolmuş (403) | Sessizce yeniden analiz, iş en baştan (ilerleme sıfırlanır, not düşülür). |
| Birleştirme/mux hatası (uyumsuz çift, senkron) | Dosya `ready` işaretlenmez, ara dosyalar silinir, kullanıcıya "bu kalite bu cihazda birleştirilemedi; daha düşük kalite önerilir" + tek tıkla önerilen kalite. |
| extractor kırık (yaygın hata) | Uygulama çökmez; hata metni "YouTube son değişikliği nedeniyle bir süre çalışmayabilir; güncelleme geldiğinde haber verilecek" tonunda dürüsttür. Başlangıçta sürüm kontrolü (GitHub latest) yapılır, yeni sürüm varsa üstte nazik bir güncelleme çubuğu (bkz. §8.1). |
| İptal | Servis/child sonlandırılır, yarım dosyalar temizlenir, kuyruk sıradaki işe geçer. |
| Depolama dolu / yazma izni yok | İş zatrzymaz; "alan yetersiz" Türkçe hatası, kuyruk duraklatılmaz (sıradaki işe geçilir). |
| Uygulama kapatılırken indirme sürüyor | Android: servis yaşar (bildirimden iptal edilebilir). Windows: pencere kapanırsa çalışan yt-dlp **onay sorulmadan öldürülmez** — ya uyarı dialogu ya da "arka planda sürdür" v2'ye bırakılır; MVP'de kapanışta iptal sorulur (açık UX kararı, §9). |

---

## 4. Tasarım sistemi — Zoink kimliğinden Material 3'e

### 4.1 Mevcut kimlik (kaynak dosyalar)

- Logo/maskot SVG'lerinde kesin palet: zemin koyu lacivert `#0B101E`, vurgu lime
  `#BFFF2E`, beyaz çizgi (`assets/logo.svg`, `assets/mascot.svg`).
- Web CSS (`style.css`) aynı ailenin yakın türevlerini kullanır: bg `#05070d`,
  lime `#a3e635`/`#bef264`, yardımcı mavi `#60a5fa`, hata `#fb7185`.
  **Kaynak gerçek budur:** koyu lacivert + lime. CSS değerleri, logo paletinin web türevidir.

### 4.2 Material 3 renk eşlemesi (dark-first)

| M3 rolü | Dark (MVP, tek tema) | Kaynak/not |
|---|---|---|
| `primary` | `#BFFF2E` | Logo lime'ı — birincil butonlar, seçili durum, ilerleme |
| `onPrimary` | `#0B101E` | Lime üstü koyu metin (logo `fill`'i) |
| `background` / `surface` | `#0B101E` | Logo zemini |
| `surfaceVariant` / kart zemini | `#131B2E` civarı (türetilir) | `#1E293B` logo çerçeve çizgisinden açılan yüzey |
| `outline` | `#1E293B` → açık tonu | Logo çerçevesi |
| `secondary` / `tertiary` | `#60a5fa` (web mavisinden) | Yalnızca rozet/ikincil vurgu; ana eylemler lime kalır |
| `error` | `#fb7185` (web) | Hata metni/kenarlığı |
| `onSurface` / `onSurfaceVariant` | `#F2F5F0` / `#9AA3B2` (web) | Metin merdiveni |

**Light tema kapsamı:** MVP'de sunulmaz (ürün dark-first'tür; logo da koyu zeminde doğmuştur).
Sistem kurulurken light şema *tanımlanabilir* ama arayüzde seçilemez;
v2'de light gelirse lime'ın aynısı beyaz üzerinde kontrastı tutturamaz — onPrimary/primary
koyulaştırılmış türev gerekir. Bu, bilinçli ertelenmiş bir iştir, unutulmuş bir iş değildir.

### 4.3 Tipografi

- Web'de kullanılan ikili: **Space Grotesk** (başlık/logo) + **Inter** (gövde).
- Android'de her ikisi de OFL lisanslı font olarak gömülür; M3 tip ölçeğine oturtulur:
  `display/headline` → Space Grotesk, `title/body/label` → Inter.
  Özel durum: hız/ETA/süre gibi sayısal metinlerde tabular rakam hissi için Inter'in
  varsayılanı yeterlidir; monospace font gömmek MVP'ye girmez.
- Windows tarafında aynı ikili web'den taşınır (`ui/` statik dosyalarında mevcut
  Google Fonts kalıbı — çevrimdışı kullanım için Faz C'de fontlar gömülür; açık karar değil, iş kalemidir).

### 4.4 Maskot ve ikonografi

- **Uygulama ikonu:** `logo.svg`'nin kedi başı (beyaz çizgi, `#0B101E` zemin, lime
  indirme oku) Android adaptive icon olarak: arka plan `#0B101E`, ön plan kedi başı,
  maske uyumlu güvenli alan içinde. Monokrom katman (themed icon) v2'de.
- **Boş durumlar:** Kuyruk boş / geçmiş boş ekranlarında küçük maskot + tek cümle
  (web'deki "Kuyruk boş." notunun görselli hâli). Maskot burada dekor değil,
  yönlendirmedir.
- **İndirme tamamlandı:** MVP'de lottie kütüphanesi **eklenmez**. Compose'ta basit
  bir `AnimatedVisibility`/spring ölçeğiyle maskotun "patisini lime butona koyması"
  jesti taklit edilir + kısa haptik tik. Faz D cilasıdır; Faz A/B'de yoktur.
- Windows'ta maskot hero'da ve tamamlandı durumunda aynı jestle kullanılır (CSS transform,
  JS kütüphanesiz). İki platformda da vektör kaynak aynı SVG'dir.

### 4.5 Bileşen eşlemeleri

| Web (mevcut) | Android (Compose M3) | Windows (Tauri UI) |
|---|---|---|
| Hap URL kutusu + Yapıştır + Analiz Et | `OutlinedTextField` (yuvarlak) + trailing yapıştır ikonu + birincil `Button` | Aynı düzen, mevcut CSS |
| Mod sekmeleri (Otomatik/Video/Ses/…) | `SingleChoiceSegmentedButtonRow` (Video/Ses) | Mevcut sekme kalıbı |
| Sonuç kartı + format ızgarası | `Card` + seçilebilir format `Card`'ları (radio davranışı) | Mevcut `.result` / `.format-card` |
| Kuyruk kartı + ilerleme çubuğu | `ListItem`/kart + `LinearProgressIndicator` + %/hız metni | Mevcut `.queue-card` + `.queue-bar` |
| İNDİR butonu (tam genişlik lime) | Tam genişlik birincil `Button` | Mevcut `.download-btn` |
| Toast | `Snackbar` (+ Tekrar dene aksiyonu) | Mevcut toast kalıbı |
| Üst menü | `TopAppBar` + `NavigationBar` (Ana/Kuyruk/Geçmiş) | Mevcut `.topbar` |

**FAB kararı:** MVP'de **yoktur**. Birincil eylem bağlama bağlıdır (sonuç kartında İNDİR,
kuyrukta başlat); küresel bir FAB, "yeni link" gibi ikincil bir eylemi öne çıkarır ve
paylaş-intent akışıyla çakışır. Ekran görüntülerinde de temiz kalır. İleride gerekirse
genişletilmiş FAB yalnızca Kuyruk ekranına eklenebilir — Faz D'de yeniden bakılır.

### 4.6 Maskot her yerde

Kullanıcı kararı: **maskot uygulamaların hepsinde yer alır.** Bu bölüm, maskotun her
platformda nerede, hangi türetme dosyalarıyla ve hangi fazda üretileceğini sabitler.
Yeni maskot **çizilmez**; bütün varyantlar aşağıdaki üç mevcut asset'ten türetilir.
Yeni çizim gereken tek aday, hata/üzüntü pozu varyantıdır — o da Faz D'nin işidir (§4.6.3).

#### 4.6.1 Kaynak assetler (tek gerçek)

| Dosya | Nedir | Kullanım çekirdeği |
|---|---|---|
| `assets/logo.svg` (64×64 viewBox) | Tam gövde oturan kedi, koyu lacivert zemin, lime indirme oku detayı | Uygulama ikonu ana kaynağı: Android adaptive foreground ve Windows `.ico` buradan türetilir |
| `assets/favicon.svg` (32×32) | Sadeleştirilmiş kafa (azaltılmış detay, kalın göreli çizgi) | Küçük boyut türetmelerinin şablonu: bildirim silüeti, 16–24 px ikonlar, monochrome katman |
| `assets/mascot.svg` (320×240) | Pati lime indirme butonunun üstünde poz (landing hero pozu) | Landing hero, boş durum ve kutlama illüstrasyonları, About görseli |

#### 4.6.2 Platform tablosu

| Yüzey | Biçim ve kaynak | Not |
|---|---|---|
| **Android launcher ikonu** | Adaptive icon: `background` = düz `#0B101E`; `foreground` = kedi başı (logo'dan, lime ok korunarak). Tam gövde adaptive'de **önerilmez**: 108dp tuvalde güvenli alan ortada ~66dp çapında dairedir; tam gövde bu alana sığarken baş/ayak kırpılır (squircle mask değişkenliği). Baş güvenli alana rahat sığar, tam gövde splash/boş durumlarda yaşar. Bu seçim Faz A kabulünde launcher önizlemesiyle doğrulanır. | Kritik detay (göz, bıyık, lime ok) güvenli alan içinde kalır; kırpılma testi yuvarlak + squircle maske ile yapılır |
| **Android monochrome (themed icon)** | Tek renk silüet katmanı (`<monochrome>`): favicon sadeleştirmesinden türetilen, çizgisiz **dolu kafa silüeti** (yalnızca alfa kanalı anlamlıdır, renk sistemden gelir) | Android 13+ themed icon; detay (bıyık/çizgi) bu katmanda yoktur, silüet okunabilirliği esastır |
| **Android legacy launcher** | API 26 altı için PNG yoğunlukları (mdpi…xxxhdpi), 512px master'dan üretilir | Vector adaptive her şeyi çözmez; eski başlatıcılar PNG ister. Üretim Faz A |
| **Android splash / karşılama** | Android 12+ splash: ikon (kafa) + `#0B101E` zemin rengi. Onboarding olursa (MVP'de yok; Faz D'de cilalanırsa) tek ekranlık karşılamada `mascot.svg` pozu | Splash'e tam gövde konabilir (kırpılma yok); hareketli splash MVP dışı |
| **Android boş durumlar** | Kuyruk boş / Geçmiş boş: `mascot.svg` pozu küçük boyutta veya kabul edilemezse kafa varyantı + tek cümle yönlendirme | §4.4'teki kararla aynı; maskot dekor değil yönlendirmedir |
| **Android indirme tamamlandı** | Pati-buton pozu (`mascot.svg`) + §4.4'teki basit spring/haptik jesti; lottie yok | Kutlama pozu = mevcut hero pozunun uygulama içi karşılığı |
| **Android hata durumları** | Kedi görseli **gerekir mi?** Öneri: evet, ama aynı pozun "üzgün" hâli (gözler aşağı, bıyıklar düşük) Faz D'de **yeni çizim işi** olarak üretilir ve gözden geçirilir; onaylanmazsa hata durumları ikonsuz metin+Snackbar ile geçer (maskotsuz hata, kabul edilebilir yedek) | Bu planda çizilmez; Faz D kapsamına açık kalem olarak girer |
| **Android bildirim ikonu** | Zorunlu tek renk küçük ikon: sistemin renklendirdiği **dolu kafa silüeti** (favicon'un dolu hâli; çizgi/bıyık/lime detay yok — statü çubuğunda okunmaz). Vector drawable olarak üretilir; bildirimde görüntülenemeyen cihazlarda PNG yoğunluk yedeği Faz B'de cihaz testiyle kararlaştırılır (açık karar, §9) | İndirme bildirimi (Faz B) bu ikonu kullanır; önce Faz B'de üretilir, Faz A'da gerek yoktur |
| **Windows görev çubuğu / pencere ikonu** | `.ico` çok boyutlu paket: 16/20/24/32/40/48/64/128/256. 256 master `logo.svg`'den rasterleştirilir, küçük boyutlar favicon sadeleştirmesine yaklaştırılır (detay azaltma kuralı §4.6.4) | Tauri `bundle.icon` bunu bekler; üretim adımı Faz C |
| **Windows pencere içi** | Üst barda küçük logo (favicon türevi, ~28px), ana görünümde hero pozu **kullanılmaz** (öneri): pencere ancak ~720px odaklıdır, büyük maskot link alanından yer çalar; landing'deki hero pozu yalnızca **About/Hakkında** görünümünde ve indirme-tamamlandı kutlamasında kullanılır | Karar önerisi budur; Faz C ekran görüntüsüyle son kez gözden geçirilir (açık karar değil, öneri) |
| **Windows About / sistem bildirimi** | About'ta orta boy maskot pozu + lisanslar; Windows toast bildiriminde küçük ikon olarak `.ico`'nun 32px basamağı (uygulama bildirimi varsa) | Sistem bildirimi MVP'de "indirme hazır" için kullanılır; ikonu aynı pakettendir |
| **Landing sitesi** | Hero pozu zaten `mascot.svg`; favicon aynı dosya; indirme kartlarında Android/Windows'un **gerçek launcher ikonları** (adaptive önizlemesi ve `.ico`'dan 64/128px PNG) mockup'ların yanında gösterilir | Faz E küçük rötuşu: ikonlar uygulamalardakinin birebir aynısıdır, landing'e özel yeni çizim yok |

#### 4.6.3 Üretim gereksinimleri ve faz eşlemesi

Yeni faz **açılmaz**; işler mevcut fazlara gömülüdür:

| Varyant dosyası | Kaynaktan türetme | Faz |
|---|---|---|
| Android adaptive `foreground` (vector drawable, 108dp tuval, güvenli alan) + `background` (`#0B101E`) XML | `logo.svg` başı → vector path; kritik alan ~66dp içinde | **A** |
| Android `monochrome` katmanı (dolu silüet vector) | `favicon.svg` sadeleştirmesi → dolu kafa yolu | **A** |
| Android legacy PNG mipmap seti (mdpi→xxxhdpi) + 512 master PNG | `logo.svg` raster → boyut basamakları | **A** |
| Android splash ikon + zemin rengi (tema) | adaptive foreground'un aynısı | **A** |
| Android boş durum illüstrasyonu (kuyruk/geçmiş) | `mascot.svg` (gerekirse kafa kırpımı) → vector/drawable | **A** (yer tutucu boyut), **D** (cilalı boyut) |
| Android bildirim silüet ikonu (vector drawable; gerekirse PNG yedeği) | `favicon.svg` → dolu tek renk kafa silüeti | **B** (bildirimle birlikte) |
| Hata/üzüntü pozu (**yeni çizim**, tek istisna) | `mascot.svg` pozunun varyantı; üzgün göz/bıyık | **D** (çizim + onay; olmazsa metin yedeği) |
| İndirme tamamlandı kutlaması (poz + jest) | `mascot.svg` pozu, Compose/CSS animasyonu | **D** |
| Windows `.ico` paketi (16…256) | 256 master `logo.svg`'den; küçük basamaklar favicon'a yaklaştırılır. Üretim: Tauri CLI `icon` komutu veya eşdeğer rasterleştirme script'i; dosyalar `desktop/src-tauri/icons/` altına Faz C'de girer | **C** |
| Windows üst-bar küçük logo + About maskot pozu | `favicon.svg` / `mascot.svg` dosyalarının UI'a kopyası | **C** |
| Landing ikon kırpımları (Android adaptive önizleme PNG, Windows 64/128 PNG) + favicon teyidi | Üretilmiş launcher asset'lerinden | **E** |
| CI asset kontrolü: Android ikon XML'leri ve Windows `.ico` yoksa derleme **kırmızı** | — | **F** |

**Vector/mipmap kararı:** Android'de birincil yol vector drawable'dır (boyut bağımsız,
APK'ya maliyeti sıfır); PNG mipmap seti yalnızca API 26 altı legacy başlatıcılar içindir.
Windows'ta `.ico` zorunludur (vector kabul edilmez), o yüzden raster üretimi kaçınılmazdır
ve 256 master tek kaynaktır.

#### 4.6.4 Tutarlılık notu

- **Çizgi stili her platformda aynı karakterdedir:** beyaz yuvarlatılmış uçlu çizgi,
  kapalı mutlu gözler, bıyıklar, lime indirme oku detayı. Platformlar arasında "marka
  yeniden çizimi" yapılmaz; yalnızca boyut gereği detay azaltılır.
- **Küçük boyut kuralı (favicon'daki desenin aynısı):** 24px ve altında bıyıklar ve iç
  çizgiler atılır, gözler basitleşir, lime ok korunur (markanın tek renk imzası odur).
  16px'te yalnızca kafa silüeti + kulaklar + lime ok kalır.
- **Monochrome/bildirim silüetlerinde renk yoktur:** lime ok dahil her şey tek dolu
  şekle indirgenir; bu platformların teknik zorunluluğudur, marka gevşetmesi değildir.
- Zemin her varyantta `#0B101E`'dir; açık zeminli türetme (örn. light tema ikonu)
  bu planın kapsamı dışındadır (§4.2 light tema v2 işidir).

---

## 5. Ekran listesi (wireframe seviyesi)

### 5.1 Android

1. **Ana:** Üstte logo + ayarlar dişlisi; ortada büyük maskot (bayramlık hâlde yalnızca
   marka), altında link alanı (yapıştır + analiz birincil butonu), altında mod seçimi
   (Video/Ses segmenti) ve analiz sonucu belirince sonuç kartı + format ızgarası +
   tam genişlik İNDİR / ikincil "+ Kuyruğa ekle". Paylaş-intent ile gelindiyse analiz
   otomatik başlar, kullanıcı aynı akışta devam eder.
2. **Kuyruk:** Bekleyen/çalışan/tamamlanmış işlerin kart listesi; her kartta küçük resim,
   başlık, ilerleme çubuğu, hız/ETA metni ve (duruma göre) iptal/tekrar dene/dosya açma
   aksiyonları. Boşken maskot + "Kuyruk boş" + ana ekrana dönüş ipucu.
3. **Geçmiş:** İndirilen dosyaların listesi (küçük resim, başlık, tarih/boyut);
   satıra dokununca dosyayı aç/payla menüsü; üstte "Geçmişi temizle".
4. **Ayarlar (minimal, liste):** Varsayılan video kalitesi, varsayılan ses biçimi bilgisi,
   indirme konum bilgisi, yt-dlp/extractor sürüm bilgisi (Android'de extractor sürümü),
   Kullanım Şartları ve Gizlilik (uygulama içi sayfa, §8.5), Hakkında (lisanslar dahil),
   Tanılama/günlük görünümü (varsa v2).

Alt navigasyon üç sekmelidir (Ana/Kuyruk/Geçmiş); Ayarlar üst çubuktan açılır.
Dört sekmeli alt bar yerine bu düzen seçildi çünkü dördüncü sekme ürün ağırlığını Ayarlar'a
verir; Ayarlar bir "yer"den çok bir sayfadır.

### 5.2 Windows (tek pencere)

Uygulama tek penceredir; Android'deki dört ekran tek görünümde dikey akar (web düzeninin
birebir masaüstü hâli): üst bar (logo + GitHub/Sürüm), hero link alanı + mod sekmeleri,
sonuç kartı ve format ızgarası, altında kuyruk bölümü, altında geçmiş. Ayarlar, pencerenin
içinde ayrı bir görünüm olarak açılır (link alanını gizler) — MVP'de ikinci pencere açılızmaz.
"Sürükle-bırak": pencereye URL metni bırakıldığında alan dolar ve analiz başlar.
Pencere boyutu, web'deki 720px odak sütununu korur; geniş ekranda ortalanır
(web'in `.result`/`.how` max-width kalıbı aynen).

---

## 6. Dağıtım ve sürüm otomasyonu (üründen önce tasarlanan kısım)

### 6.1 GitHub Actions ile sürüm (Faz F)

Tek tetikleyici: `git tag vX.Y.Z`. İşler:

- **Android işi** (ubuntu): JDK 17 + Gradle; sürüm adı/ kodu tag'den türetilir;
  ABI-split APK'lar (önce **arm64-v8a**; armeabi-v7a aynı sürümde koşulla —
  Seal örneği her ABI'yi ayrı yayınlar). İmzalama: upload keystore'u GitHub Secrets'tan
  gelir (CI, anahtarı repo'ya koymaz). Çıktılar: `zoink-<sürüm>-arm64-v8a.apk` (+ koşullu
  `armeabi-v7a`) ve `SHA256SUMS` dosyası. Asset isimleri **sabit kalıpta** olmalıdır;
  landing butonları bu isimlere güvenir (§7 Faz E).
- **Windows işi** (windows-latest): Rust + Node araç zinciri; önce
  **sürümü sabit** yt-dlp.exe ve ffmpeg.exe indirilir, isimleri hedef üçlüyle
  (`-x86_64-pc-windows-msvc`) yeniden adlandırılır, sonra Tauri CLI ile derleme:
  - birincil: **NSIS kurulumu** (`Zoink-<sürüm>-setup.exe`, `perUser` kurulum — yönetici
    istemez, `%LOCALAPPDATA%`'ya kurulur; Tauri varsayılanı),
  - ikincil: **portable zip** (exe + yt-dlp + ffmpeg yan yana; kurulumsuz deneme için).
  - MSI **yapılmaz** (yalnızca kurumsal dağıtım istenirse v2; WiX Windows'ta derlenir ve
    VBSCRIPT önkoşulu gibi sürprizleri vardır, NSIS yeterlidir).
  - WebView2: varsayılan `downloadBootstrapper` yerine **`embedBootstrapper`** (~1,8 MB
    ek) seçilir; Win10 (Nisan 2018 sonrası)/Win11'de runtime zaten sistemdedir,
    offline installer (+127 MB) MVP'ye girmez.
- **Release taslağı (draft)** önce oluşturulur; asset'ler ve sağdan soldan checksum'lar
  insan gözüyle doğrulanıp taslak yayımlanır. Otomasyon "yayımlama onayı"nı atlamaz.

### 6.2 Kanallar ve politika konumlandırması

- **GitHub Releases birincil kanaldır** (landing butonları buraya bağlanır).
- **F-Droid ikincildir (Android):** Yol 1 (NewPipe) ile anti-feature'sız başvuru yolu açık;
  başvuru tarihi bu planın kararı değildir, sürüm sonrası ayrı iştir. Yol 2'ye dönülürse
  NonFreeNet etiketi önceden bilinerek başvurulur.
- **Play Store il sürümde yoktur.** Gerekçe: YouTube'dan indirme işlevine sahip uygulamalar,
  Play'in içerik edinme/yararlanma politikalarında yüksek reddetme/kaldırma riski taşır;
  ayrıca ön-plan servisi tipi beyanı ve geniş depolama izinleri ek inceleme yükü getirir.
  Bu, "asla Play yok" kararı değil, "önce kanalı kanıtla" sıralamasıdır. Yeniden açılma
  koşulu §8.3'te yazıldı.
- **Windows imzalama:** İlk sürümler **imzasız** kabul edilir. Sonuç: tarayıcıdan inen
  kurulumda SmartScreen "Windows PC'nizi koruduk" uyarısı verir ("Daha fazla bilgi →
  Yine de çalıştır" yolu landing'de adım adım anlatılır). Önemli istisna: **Windows 11
  Smart App Control açıksa imzasız uygulama tekil olarak izin verilemez** ve bloke olur —
  bu kullanıcılar için çözüm, imzalama yapılana kadar dokümante bir sınırdır.
  Seçenekler (fiyat teyidi iş kalemi, §9): OV sertifika (bireysele uygun, yıllık ücretli;
  ama 2024'ten beri EV de anında SmartScreen itibarı vermez — itibar zamanla ve tutarlı
  sertifikayla birikir) veya Azure Artifact/Trusted Signing (aylık abonelik modeli,
  CI'dan imzalama dostu; giriş maliyeti genelde OV sertifikadan düşüktür ama güncel
  fiyat Faz C/F'de resmî sayfadan doğrulanmalıdır — bu planda sayı verilmez).
  Karar, ilk kullanıcı geri bildirimi sonrası verilir; imzalama altyapısı (thumbprint/signCommand)
  ilk günden yapılandırma dosyasında yer tutar, sertifika sonradan takılır.

---

## 7. Fazlar ve kabul kriterleri

Her fazın "bitti" tanımı somuttur. Video zorunlulukları web araştırmasındaki öğrencilerdir:
**`cECD87asNEo`** (zor video: muxed yok, Piped 500, Invidious `formatStreams=0`) ve
**`dQw4w9WgXcQ`** (kolay/standart kontrol videosu). "Sesli çıktı" her kabulde
MediaExtractor (Android) / ffprobe (Windows) ile track doğrulaması demektir — dosya
adına veya uzantıya güvenilmez.

### Faz A — Android iskelet + analiz ekranı + mockup

**Kapsam:** `android/` Gradle projesi, tek aktivite Compose M3 uygulaması, karanlık tema
(§4.2), maskot ikonu (§4.6: adaptive foreground/background + monochrome katman + legacy PNG seti
+ splash), Ana ekran iskeleti: link alanı, yapıştır, mod segmenti,
sonuç kartı ve format ızgarası **sahte veriyle** (§2.3'teki iki video için hazır fixture).
Gerçek extractor bu fazda **en fazla** yalnızca başlık/medya bilgisi alacak şekilde
bağlanabilir; indirme yoktur.

**Bitti kriterleri:**
- Temiz derleme (debug APK) en az bir gerçek cihazda/emülatörde açılır; koyu tema ekran
  görüntüleri alınır (landing Faz E'de mockup olarak bunları kullanır).
- Ekran görüntüsünde: logo, link alanı, segment seçimi, sonuç kartı (cECD fixture'ı:
  başlık + süre + kapak), seçilebilir format kartları, tam genişlik İNDİR butonu görünür.
- APK boyutu (debug örnek) not edilir; yol-1 hedefi <25 MB için release tabanı ölçülür (kanıt Faz B'de).
- İzin listesi yalnızca gerekli olanlar; sunucu/backend hiç yoktur.
- Launcher ikonu yuvarlak ve squircle maskelerde kırpılmadan görünür; monochrome katman
  themed-icon önizlemesinde okunur; boş kuyruk/geçmiş yer tutucularında maskot pozu görünür (§4.6).

> **Durum notu (13 Ara 2026, Faz A iskelet turu):** `android/` iskeleti (Kotlin + Compose
> Material 3, dark-first tema, favicon'dan türetilen kedi başı vector drawable'ı + adaptive
> launcher icon XML'i) ile Ana (link alanı + yapıştır + Analiz Et + Video/Ses çipleri;
> Altyazı/Kapak pasif) / Kuyruk / Geçmiş (maskotlu boş durumlar) ekranları oluşturuldu ve
> GitHub Actions ile debug APK derleme hattı kuruldu (bkz. `android/README.md`).
> **Motor kısmı bu fazda yoktur:** gerçek analiz/indirme, sahte/fixture video verisi
> (başlık/süre/kapak/format uydurma) bilinçli olarak eklenmedi; geçerli linkte yalnızca
> video kimliği doğrulaması ve "sonuç motoru Faz B'de bağlanacak" durum kartı gösterilir.
> Kalan Faz A kalemleri — gerçek cihaz/emülatörde açılış + ekran görüntüleri, launcher maske
> kırpma ve monochrome kontrolü, legacy PNG mipmap seti, splash cilası — Faz B/D cihaz
> turuna devredilmiştir. İndirme motoru (NewPipeExtractor + MediaMuxer kanıtı) Faz B'de bekliyor.
> CI kanıtı: ilk koşu `gradle.properties` eksikliğiyle düştü, düzeltme sonrası koşu
> [49107999751](https://github.com/synxeren2/zoink/actions/runs/49107999751) başarıyla tamamlandı
> (debug APK artifact'ı `zoink-android-debug`).

### Faz B — Android indirme motoru + MediaMuxer (kanıt fazı)

**Kapsam:** NewPipeExtractor entegrasyonu (analiz + akış URL'leri), ön-plan servisli
sıralı kuyruk, tek-akım indirme (MediaStore), `MediaMuxer` kopyalama-birleştirme,
iptal/tekrar dene, bildirim. 2–3 günlük ilk dilim yalnızca kanıt prototipidir
(servissiz, tek dosyaya yazan minimal demux-mux döngüsü); prototip geçerse ürünleştirme
bu fazın kalanında yapılır, geçmezse §3.3'teki çıpa çalışır.

**Bitti kriterleri (kanıt):**
1. `cECD87asNEo` → **720p** sınıfında (itag136 avc1 video + itag140 ses) tek MP4;
   çıktı `MediaExtractor` probe'unda **video+ses track**, süre her ikisinde de ~160 sn
   bandında (video 162 sn ± 3 sn), cihazda oynatıldığında ses duyulur.
2. `dQw4w9WgXcQ` → istenen en yüksek uyumlu kalitede (hedef 1080p avc1+mp4a; cihaz/
   extractor elvermiyorsa **720p'ye dürüst düşüş + neden notu**) sesli MP4.
3. Ses isteği aynı videoda orijinal `.m4a` olarak iner; "MP3" etiketi kullanılmaz.
4. İndirme sırasında bildirim ilerler (küçük ikon §4.6'daki kedi başı silüeti; statü çubuğunda gerçekten görünür); iptal yarım dosyayı temizler; URL süresi dolma
   simülasyonunda (bekletilmiş analiz) iş bir kez kendiliğinden yenilenip tamamlanır.
5. Release APK (arm64) boyutu ölçülür ve yazılır; hedef <25 MB tutturulamazsa sapma
   gerekçesiyle kabul edilir ya da çıpa gözden geçirilir.
6. **Tüm çözünürlükler ve ses bitrateleri, tahmini boyutlarıyla listelenir** (kullanıcı
   isteği, Faz B turunda eklendi): extractor verisindeki her farklı yükseklik için en iyi
   uyumlu aday (MP4 birleştirilir çifti ve/veya progressive doğrudan seçenek) ve her farklı
   ses bitrate/codec kombinasyonu (m4a/opus/webm ayrımıyla) satır satır sunulur; her satırda
   boyut gösterilir — `contentLength` biliniyorsa kesin, bilinmiyorsa bitrate×süre ile
   yaklaşık (`~` ile işaretli), ikisi de yoksa "boyut bilinmiyor" (uydurma sayı yok).
   Varsayılan seçim: 720p çifti (yoksa ≤720 en yüksek), ses en yüksek m4a.

**Çıpa (dönüş) şartları:** mad.1 veya 2 üretilemiyorsa, ya da prototip 3. günde hâlâ
çıktısızsa → Yol 2'ye (youtubedl-android) dönüş kararı verilir, Faz B kriterleri
Yol 2'ye göre ("ffmpeg birleştirmesiyle aynı iki video, aynı track doğrulaması" +
"arm64 APK <50 MB") yeniden yazılır. Arayüz katmanı değişmediği için Faz A boşa gitmez.

### Faz C — Windows Tauri iskelet + yt-dlp sidecar (aynı kanıt)

**Kapsam:** `desktop/` Tauri v2 projesi, statik UI (`ui/`) mevcut web diliyle,
Rust job yöneticisi + `invoke`/`emit` köprüsü, yt-dlp + ffmpeg sidecar'lar (x64),
sürükle-bırak link, iptal, klasör seçimi. Ayarlardan yt-dlp sürümü bilgisi + ilk güncelleme akışı (§3.5).
Format listesi sınırlı basamaklı değildir: yt-dlp format listesindeki **tüm çözünürlükler ve
tüm ses bitrate/codec kombinasyonları**, her satırda tahmini boyutla (`filesize` kesin;
yoksa `filesize_approx` yaklaşık ve `~` işaretli; ikisi de yoksa "boyut bilinmiyor") listelenir.
**Playlist toplu indirme:** playlist linki analizde öğe listesi + seçim (tümü/hiçbiri/tek tek)
sunar; seçilen öğeler kuyruğa girer ve eşzamanlılık ayarına bağlı olarak birden çok iş çalışır.
**Altyazı/kapak gömme:** indirme sırasında altyazı dil seçimiyle videoya gömme
(`--embed-subs` mantığı) ve MP3'e kapak gömme (`--embed-thumbnail`); ayrı `.srt` indirme
zaten web Faz 3'te vardır, Windows'ta gömme esastır. **Tepsi modu + bildirim:** pencere
kapatma davranışı seçeneği (tepsiye küçült), indirmeler arka planda sürer, bitince Windows
toast bildirimi; tepsi menüsünde Göster/Çıkış. **Hız limiti + eşzamanlılık:** Ayarlar UI'ında
hız limiti (KB/s, yt-dlp `--limit-rate`) ve aynı anda çalışan indirme sayısı (örn. 1–3) seçimi,
kalıcı saklama. Sonraki adaylar (Faz C dışı, kapsam dışı): kesit indirme, tarayıcı çerezleri,
SponsorBlock.
Maskot (§4.6): `.ico` paketi (16…256) üretilip `tauri.conf.json`'a bağlanır; üst barda küçük logo,
About görünümünde maskot pozu; ana görünümde büyük hero pozu **kullanılmaz** (öneri §4.6.2).

**Bitti kriterleri:**
1. `cECD87asNEo` → 720p sesli MP4 (ffprobe: video+ses track; süre ~162 sn bandı),
   yt-dlp + ffmpeg birleştirmesiyle, ilerleme olayları UI'da canlı.
2. `dQw4w9WgXcQ` → 1080p sesli MP4.
3. MP3 isteği (128/320 kbit) ffmpeg ile gerçekten MP3 iner (ID3/senkron kontrolü web dersinde olanın karşılığı).
4. İptal, çalışan yt-dlp child'ını gerçekten sonlandırır; yarım dosyalar temizlenir.
5. İlk açılış internet olmadan da çalışır (pinned binary); ağ varken arka planda güncelleme
   kontrolü çalışır ve hash doğrulaması başarısız senaryoda paketlenmiş sürüme düşülür.
   (Bu madde Faz C'de "çalışıyor" demosuyla, otomatik test şartı aranmadan kabul edilir.)
6. Kurulum boyutu (NSIS + sidecar'lar) ölçülür ve yazılır.
7. Görev çubuğu/pencere ikonu doğru görünür; 16px basamak favicon sadeleştirmesiyle çamura dönmeden okunur (§4.6.4).
8. **Tüm çözünürlükler ve ses bitrateleri, tahmini boyutlarıyla listelenir:** yt-dlp format
   listesinden (`filesize`/`filesize_approx`) her çözünürlük ve her ses kombinasyonu satır
   satır sunulur; yaklaşık boyutlar `~` ile işaretlenir, bilinmeyen boyutta sayı uydurulmaz.
9. **Playlist toplu indirme:** küçük gerçek bir playlist ile seçimli toplu indirme kanıtı
   (en az 2 öğe); öğe seçimi (tümü/hiçbiri/tek tek) çalışır, seçilenler kuyruğa girer,
   iptal öğe (item) bazında çalışır.
10. **Altyazı/kapak gömme:** gömülü altyazılı MP4'te ffprobe ile subtitle stream kanıtı;
    MP3'te ID3 APIC/cover kanıtı.
11. **Tepsi modu + bildirim:** indirme sürerken pencere kapatılıp tepsiye küçültülür,
    indirme arka planda sürmeye devam eder ve bitince Windows toast bildirimi gelir;
    tepsi menüsünden Göster/Çıkış canlı demo/kanıtla gösterilir.
12. **Hız limiti + eşzamanlılık:** limit uygulanınca hızın tavanı aştığı log/ölçüm notuyla
    gözlemlenir; eşzamanlı iş sayısının gerçekten sınırladığı doğrulanır; iki ayar da
    kalıcı saklanır.

### Faz D — Paylaşılan kuyruk/geçmiş cilası + ikonlar

**Kapsam:** İki platformda kuyruk kartları, geçmiş listesi, boş durumlar (maskot),
tamamlandı jesti (§4.4), ikon setinin bitirilmesi (adaptive + mipmap basamakları;
Windows `.ico`, PNG basamakları). Maskot cila işleri (§4.6.3): boş durum illüstrasyonlarının
cilalı boyutu, tamamlandı kutlaması (pati-buton pozu), **hata/üzüntü pozu için tek yeni
çizim işi** (onaylanmazsa maskotsuz metin yedeği) ve monochrome katmanın cihazda son kontrolü.
"Paylaşılan" burada **kod** değil, UX ve kayıt şeması
paritesidir (§3.1): aynı fikstür videoları, aynı hata metinleri, aynı durum adları.

**Bitti kriterleri:**
- İki platformda da: üçlü indirme senaryosu (tek, kuyruktan, geçmişten aç) uçtan uca sorunsuz.
- Boş kuyruk/geçmiş ekranları maskotlu; tamamlandı jesti iki platformda da hissedilir (video kaydı ya da ekran görüntüsü ile landing'e hazır kanıt).
- İkonlar launcher'da/masaüstünde doğru görünür (yuvarlak/adaptif maske taşmaz).
- Hata durumunda kedi pozu ya onaylanmış hâliyle ekrandadır ya da bilinçli olarak metin yedeği kullanılır; sahte/yarım çizim görünmez (§4.6.2).

### Faz E — Tanıtım sitesi (landing)

**Kapsam:** Kök site landing'e döner: hero'da maskot + kısa iddia + platformlu indirme
butonları, ekran görüntüleri galerisi (önce Faz A mockup'ları, gerçek görüntüler hazır
oldukça onlarla değişir), "Nasıl çalışır?"ın kısa hâli, şartlar/gizlilik (web metninin
uygulama şartlarıyla birleşmiş hâli), GitHub bağlantısı. Maskot küçük rötuşları (§4.6.2):
hero pozu korunur, indirme kartlarında uygulamaların gerçek launcher ikonları
(adaptive önizleme PNG + Windows 64/128 PNG) gösterilir, favicon aynen kalır.
İndirme arayüzü (form, kuyruk,
geçmiş) kaldırılır. İndirme butonları GitHub Releases asset'lerine bağlanır
(sabit isim kalıbı nedeniyle doğrudan `releases/download/<tag>/<asset>`; sürüm bilgisi
buton altında yazılır). İmzasız exe uyarısı için "Windows uyarısını geçme" kısa adımları.

**Bitti kriterleri:**
- Vercel üzerinde landing; her iki buton da tıklanabilir ve Faz F çıktısı asset'leri indirir
  (Faz F'den önce butonlar güvenli bir "yakında" hâlinde durabilir — Faz E sırası F ile
  çakışırsa durum notu sayfada görünür; sahte indirme bağlantısı **olmaz**).
- Galeri 2 gerçek Android ekranı + 1 gerçek Windows pencere görüntüsü içerir; mockuplar
  gerçeklerle değişince kaldırılır, karışık kullanılmaz.
- `tests/check_site.py` yeni sayfa sözleşmesiyle geçerlidir (güncellenir, silinmez).
- Şartlar metninde placeholder kaldırılmıştır (§8.5).

### Faz F — CI ile Release otomasyonu

> **Durum (13 Ara 2026, ilk sürüm — tam otomasyon değil):** `tag -> release`
> otomasyonunun **iskeleti yapıldı** ve `v0.1.0` için uçtan uca çalıştırıldı.
> `.github/workflows/release.yml` (commit `c10b6c5`): `push` tag `v*.*.*` ve
> `workflow_dispatch` (`tag=v0.1.0`, `prerelease=true`) tetikleyicili; Android ve
> Windows işleri paralel derlenir, `publish` işi `softprops/action-gh-release@v2`
> ile tek prerelease oluşturur/günceller. Çalıştırma:
> https://github.com/synxeren2/zoink/actions/runs/49112482831 (yeşil) →
> https://github.com/synxeren2/zoink/releases/tag/v0.1.0 — asset'ler API ile
> doğrulandı (indirme yapılmadı): `zoink-android-v0.1.0-debug.apk` (9.481.669 bayt),
> `zoink-windows-v0.1.0-setup.exe` (126.876.074 bayt),
> `zoink-windows-v0.1.0-portable.zip` (166.746.157 bayt).
> **Henüz yok (tam otomasyona kalanlar):** Android release imzalama/keystore
> secret akışı ve Windows imzalama (APK debug, exe imzasız yayımlandı),
> `SHA256SUMS` asset'i, draft + insan onayı adımı, CI maskot/ikon asset kontrolü,
> README "Sürüm çıkarma" yönergesi ve ikinci test tag'iyle tekrar kanıtı.
> Tag-push yolu tanımlıdır ancak ilk sürüm `workflow_dispatch` ile çıkarıldı;
> mevcut `android.yml`/`windows.yml` adımları release workflow'una kopyalanmıştır
> (ortak composite action'a refactor ileride drift riskini azaltır).

**Kapsam:** §6.1'deki `release.yml`: tag → Android APK + Windows NSIS/portable zip +
SHA256SUMS, draft release; imzalama altyapısı yer tutucusu (Windows) ve Android
upload-keystore secret akışı belgelidir. README'ye "Sürüm çıkarma" bölümü eklenir.

**Bitti kriterleri:**
- Test tag'i (ör. `v0.0.1-test`, silinecek) iki platform asset'ini de **insan müdahalesi
  olmadan** draft release'e koyar; asset isimleri landing kalıbıyla birebir eşleşir.
- İkinci test tag'i aynı yolu tekrarlar (tek seferlik mucize değil, süreç); loglarda
  sır anahtarları geçmez.
- Sürüm çıkarma yönergesi README'dedir: tag, anahtarlar, asset doğrulama adımları.
- CI, maskot asset kontrolü yapar (§4.6.3): Android adaptive/monochrome XML'leri ve
  Windows `.ico` paketi yoksa derleme kırılır; asset'ler CI'da yeniden üretilmez, repo'da tutulur.

---

## 8. Riskler ve açık kararlar

### 8.1 Extractor kırılganlığı (en uzun vadeli risk)

- **Gerçek:** NewPipeExtractor 2026'da aylık+sıcak düzeltme temposunda yayınladı
  (v0.27.1, 10 Kas 2026); YouTube tarafında SABR zorlamasına karşı istemci değişimi,
  PoToken üretilemezliği nedeniyle istemci kaldırma gibi büyük kırılımlar sürüm
  notlarına girdi. yt-dlp tarafı haftalık günceller. İki motor da zaman zaman
  "analiz çalışmıyor" dönemine girer — bu, tasarımın değil ekosistemin gerçeğidir.
- **Kadans planı:** Android'de ayda bir (extractor sürümünü takip eden) sürüm çıkar;
  kırılma dönemlerinde hotfix APK ilk 48 saatte hedeflenir. Windows'ta yt-dlp'nin
  kendi güncellemesi bunu karşılar; yine de Zoink APK/exe sürümü çıkarma kadansı
  extractor'ı takip eder.
- **Kullanıcıya yansıtma:** Hata metni dürüst ve tek cümle; başlangıçta sessiz sürüm
  kontrolü; yaygın hata deseninde uygulama top bar'da tek satırlık bir bilgi çubuğu
  gösterebilir ("YouTube değişikliği nedeniyle analiz durdu, düzeltme yolda").
  Sahte "her şey yolunda" göstergesi **yoktur** (web sürümünün en önemli kültürel kuralı).

### 8.2 Lisanslar (karar hâlâ yok — ilk sürümden önce kapanmalı)

- **NewPipeExtractor: GPL-3.0.** Bağımlılıkla dağıtılan Zoink'in türev bütünü GPL-3.0
  ile yayımlanmalı: kaynak açık, aynı lisansla paylaşım. Yol 2 de (youtubedl-android +
  Seal) GPL-3.0'dır — **iki yolda da sonuç aynı**; fark yoktur (bu yüzden lisans, motor
  seçimini belirlemedi).
- **Windows tarafı:** yt-dlp (Unlicense) ayrı süreç olarak sidecar çalışır; Tauri/Rust
  tarafının lisansı uygulamanın lisansıdır. ffmpeg build'inin lisansı **build bayraklarına
  bağlıdır**: `--enable-gpl`/`--enable-nonfree` içeren build'lerde GPL koşulları devreye
  girer (libx264 gibi parçalar). Seçim: LGPL uyumlu build (gpl/nonfree kapatılmış) +
  üçüncü-taraf lisans bildirimleri ("Hakkında" sayfası). Faz C'de indirilen ffmpeg
  build'inin bayrakları kaydedilip bildirime yazılmalıdır. `ffmpeg.org/legal` sayfası
  bu ayrımı resmî olarak belgeler.
- **Açık karar (kullanıcıda):** Zoink'un ürün lisansı ne olacak? GPL-3.0 seçilirse her şey
  netleşir. "İleride kapalı lisans" ihtimali varsa motor seçimi yeniden açılır ve
  (muhtemelen) her iki kütüphane de elenir. **Bu karar Faz B başlangıcından önce verilmelidir.**

### 8.3 Play Store politikası

YouTube'dan indirme sağlayan uygulamalar Play politikalarında (içerik edinme/erişim)
yüksek risklidir: reddetme ve yayından kaldırma geçmişi olan bir kategoridir.
Buna ek olarak: ön-plan servis tipi beyanı, depolama izinleri ve "kullanıcı verisi"
beyanları inceleme yükünü artırır; Policy tarafı bu planda **bütçelenmez**.
Konum: GitHub (birincil) + F-Droid (hedef). **Yeniden açma koşulu:** uygulama olgunlaşıp
ayrı bir mağaza sürümü (muhtemelen indirici işlevsiz/dönüşümsüz bir kabuk) istenirse —
bu planın kapsamı değildir ve "kabuk" stratejisinin kendi politika riskleri ayrıca yazılmalıdır.

### 8.4 Dağıtım sürtünmeleri

- **İmzasız exe:** SmartScreen uyarısı + Win11 Smart App Control blokajı (§6.2).
  Landing, geçiş adımlarını yazar; imzalama Faz F sonrası ilk bakım işidir
  (OV yıllık / Azure aylık abonelik — güncel fiyat resmî kaynaktan teyit edilecek kalem).
- **APK yan-yükleme:** Tarayıcıdan APK kurulumunda Android "bilinmeyen kaynak" onayı
  ister; Play Protect taraması yapar. Landing kurulum adımlarını kısaca anlatır;
  uygulama içi öz-güncelleme **yapılmaz** (kendi kendini güncelleyen APK, hem Play'de
  hem F-Droid'ta sorun çıkarır; güncelleme = yeni_draft→yayın sürümü + başlangıçta nazik kontrol).
- **APK boyutu:** Yol 1 hedefi <25 MB'dır (ölçülecek). Yol 2'ye dönülürse 41–43 MB
  (arm64) ve universal yerine ABI-split şarttır (§3.3). Landing'de boyutu saklamıyoruz.

### 8.5 Hukukî / şartlar metni

- Web'deki şartlar bloğu (`index.html#terms`: kişisel kullanım, telif sorumluluğu,
  "olduğu gibi", gizlilik kısa notu) **her iki uygulamaya** taşınır: Android'de
  Ayarlar→Sayfada, Windows'ta Hakkında görünümünde ve ilk açılışta kısa bir
  sorumluluk hatırlatması (tek seferlik, engelleyici olmayan) olarak.
- Web metnindeki `telif@ornek-site.com` **placeholder'dır** — gerçek adres
  site sahibinden alınmadan hiçbir sürüm yayımlanmaz (Faz E "bitti" kriteri, §7).
- Uzman görüşü değildir; YouTube ToS ve telif riski ürün kararı olarak kullanıcınındır.
  Plan yalnızca mevcut metnin taşınmasını ve placeholder'ın kapanmasını şart koşar.

### 8.6 Platforma özgü teknik riskler

| Risk | Platform | Azaltma |
|---|---|---|
| MediaMuxer çift uyumsuzluğu (vp9/av1) | Android | Hedef çiftler dar tutulur (§3.4); uyumsuzda muxed'a düşülür, sessiz video asla sunulmaz |
| A/V senkron kayması | Android | Kanıt prototipi probe karşılaştırması (§7 Faz B mad.1) |
| Akış URL süresi dolması/IP bağı | Android | Anında indirme + tek sefer-otomatik yeniden analiz (§3.6) |
| Scoped storage yazma hataları | Android | MediaStore stratejisi, geniş izin yok (§3.4) |
| FGS tip bildirimi (Android 14+) | Android | Faz B'de cihazda doğrulanır; justification metni sürüm notuna girer |
| Sidecar argüman yetenek gevşekliği | Windows | İş JS'te değil Rust'tadır (§3.5 gerekçesi) |
| yt-dlp güncelleme ikamesi (bozuk binary) | Windows | Hash doğrulama + pinned fallback (§3.5) |
| AV/SmartScreen yanlış pozitif (imzasız yt-dlp.exe içerir) | Windows | Hash + açık `Hakkında`; imzalama Faz F sonrası (§6.2) |
| WebView2 yok eski Windows | Windows | embedBootstrapper; eski Windows (7) hedef dışı olarak belgelenir |

---

## 9. Açık kararlar listesi (kapatılması gerekenler)

| # | Karar | Sahibi | Ne zaman kapanmalı | Etkisi |
|---|---|---|---|---|
| 1 | Ürün lisansı (GPL-3.0 mı?) | Kullanıcı | Faz B öncesi | Motor seçimini kilitleyebilir (§8.2) |
| 2 | Android MVP'de çoklu-site paritesi şart mı? | Kullanıcı | Faz B öncesi | Şartsa birincil motor Yol 2 olur (§3.3 notu) |
| 3 | Pencere kapanırken uzun indirmeyi sorma mı, sürdürme mi? | Kullanıcı | Faz C öncesi | UX + süreç modeli (§3.6) |
| 4 | Telif iletişim adresi (placeholder yerine) | Site sahibi | İlk halka açık sürüm / Faz E öncesi | Şartlar metni (§8.5) |
| 5 | Windows imzalama: OV yıllık mı, Azure aylık mı, ne zaman? | Kullanıcı | İlk kullanıcı sonrası (Faz F sonrası bakım) | SmartScreen/Smart App Control sınırı |
| 6 | F-Droid başvuru zamanı | Kullanıcı | İlk kararlı sürüm sonrası | Dağıtım kanalı; Yol 2'de NonFreeNet etiketi kabulü |
| 7 | ffmpeg build kaynağı/bayrakları (LGPL uyumu) | Geliştirici (bu planla kayıtlı) | Faz C indirimi öncesi | Lisans bildirimi (§8.2) |
| 8 | Android FGS tipi beyanı | Geliştirici | Faz B cihaz doğrulamasında | İzin/inceleme yükü |
| 9 | Adaptive foreground: kafa mı tam gövde mi? (Öneri: kafa, §4.6.2) | Geliştirici+kullanıcı onayı | Faz A launcher önizlemesinde | Kırpılma/okunabilirlik |
| 10 | Hata/üzüntü pozu çizilecek mi, metin yedeği mi? | Kullanıcı | Faz D çizim onayında | Tek yeni çizim işi (§4.6.3) |
| 11 | Bildirim ikonu: vector drawable yeterli mi, PNG yoğunluk yedeği gerekir mi? | Geliştirici | Faz B cihaz testinde | Bazı cihazlarda bildirim ikonu görünmezliği |

---

## 10. Tahmini efor (kişi-gün, aralık)

Kesin tarih vaadi **verilmez**; aralıklar solo geliştirici ve orta düzey Android/Tauri
yeterliliği varsayar. Yeterlilik düşükse her faza +%30–50 öğrenme payı eklenir.
Kanıt kapısı (Faz B prototipi) riski diğer fazlara göre belirsizliği en yüksek kalemdir.

| Faz | Kapsam özeti | Aralık (kişi-gün) | En riskli kalem |
|---|---|---|---|
| A | Android iskelet + ekran + mockup | 3–5 | Compose+M3 tema/maskot doğru oturtma |
| B | İndirme motoru + MediaMuxer (kanıt dahil) | **8–14** | **En uzun kalem:** mux senkronu, URL tazeleme, FGS/MediaStore |
| C | Tauri iskelet + sidecar + aynı kanıt | 5–9 | Sidecar spawn/iptal, yol sorunları, güncelleme akışı |
| D | Kuyruk/geçmiş cilası + ikonlar | 4–7 | İki platformda parite cilası (kod paylaşımı yok) |
| E | Landing sitesi | 3–5 | Gerçek ekran görüntüleri + asset bağlantı kalıbı doğrulaması |
| F | CI release otomasyonu | 2–4 | İmzalama sırları (Android), Windows runner/toolchain |
| **Toplam** | | **25–44** | — |

Ara toplamların toplamı 25–44 verir (3+8+5+4+3+2 = 25; 5+14+9+7+5+4 = 44).
Maskot varyant üretimi (§4.6) bu aralıklara gömülüdür, ayrıca kişi-gün eklenmez —
tek istisna, hata pozu çizimi yaklaşık yarım–bir günü Faz D aralığı içindedir.
**En uzun kalem Faz B'dir** ve bunun nedeni indirme kodu değil, kanıtın kendisidir:
MediaMuxer davranışı cihaz/Android sürümüyle değişir; prototip günleri tahmin edilemez
kısmı taşır. Yol 2 çıpasına dönülürse Faz B aralığı **5–9 güne** iner (ffmpeg hazırdır)
ama APK boyutu ve F-Droid etiketi maliyeti ürün tarafına yazılır — efordan kazanç,
ürün ödünleşmesidir.

Bakım yükü (sürüm sonrası, faz dışı): Android extractor takibi ≈ ayda 1 sürüm günü
artı kırılma dönemlerinde hotfix; Windows yt-dlp güncellemesi otomatik, Zoink sürümü
ayda birden seyrek. Bu planın "bitişi" sürüm değildir; ilk yılın bakım kadansıdır.

---

## 11. Ek: Kaynaklar ve kanıt fotoğrafı (13 Aralık 2026 erişimi)

**Mevcut repo (yerel inceleme):**
- `README.md`, `index.html`, `style.css`, `assets/logo.svg`, `assets/mascot.svg`
- `backend/README_BACKEND.md` (job sözleşmesi, sessiz-video zinciri)
- `docs/yol-haritasi.md` (Faz 1–4), `docs/alternatif-indirme.md` (cECD zinciri, CORS)
- `docs/kartsiz-kalici-ucretsiz-backend.md` §1 (CORS tablosu §1.1, Mediabunny prototipi §1.3,
  youtubei.js durumu §1.2, Cobalt local-processing §1.6)

**Android motor kanıtı (GitHub, 13 Ara 2026):**
- NewPipeExtractor — https://github.com/TeamNewPipe/NewPipeExtractor
  (v0.27.1, 10 Kas 2026; son push 11 Ara 2026; GPL-3.0; desteklenen siteler: YouTube,
  SoundCloud, media.ccc.de, PeerTube, Bandcamp)
  Sürüm geçmişi: https://github.com/TeamNewPipe/NewPipeExtractor/releases
- Seal — https://github.com/JunkFood02/Seal (GPL-3.0; son kararlı 1.13.1, 16 Eki 2024;
  arm64 APK 43.069.442 bayt; repo son push 25 Kas 2026)
  F-Droid sayfası: https://f-droid.org/en/packages/com.junkfood.seal/
  (1.13.1 arm64 41 MiB; NonFreeNet anti-feature notu — yt-dlp güncellemesini GitHub'dan alır)
- youtubedl-android — https://github.com/yausername/youtubedl-android
  (0.18.1, 16 Kas 2025 ön-sürüm; Python 3.11 gömülü; `updateYoutubeDL` API'si;
  GPL-3.0; README'de scoped-storage kısıtı belgeli)
- yt-dlp — https://github.com/yt-dlp/yt-dlp/releases
  (2026.12.12, 13 Ara 2026; `yt-dlp.exe` 23.676.803 bayt; `yt-dlp_arm64.exe` 22.899.179 bayt)
- Chaquopy — https://chaquo.com/chaquopy/ (17.2.0, 26 Eki 2026; alternatif olarak not edildi,
  birincil yola alınmadı)

**Tauri v2 (resmî dokümanlar, 13 Ara 2026):**
- Sidecar — https://v2.tauri.app/develop/sidecar/
  (`externalBin`, hedef üçlüsü adlandırma, `shell:allow-spawn/execute` yetenekleri, argüman kısıtları)
- Shell eklentisi — https://v2.tauri.app/plugin/shell/
- Windows kurulum — https://v2.tauri.app/distribute/windows-installer/
  (NSIS/MSI yolları, WebView2 `downloadBootstrapper/embedBootstrapper/offlineInstaller`, kurulum modları)
- Windows imzalama — https://v2.tauri.app/distribute/sign/windows/
  (OV/Azure Key Vault/Azure Artifact Signing; SmartScreen + Smart App Control uyarıları;
  2024'ten itibaren EV'nin anında itibar vermediği notu)

**ffs/lisans:**
- FFmpeg lisans — https://ffmpeg.org/legal.html (LGPL ana hat; `--enable-gpl`/`--enable-nonfree`
  bayraklarının sonucu değiştirir)

---

*Bu doküman bir plandır. Fazlara giriş, her fazın "bitti" kriterinin kanıtıyla yapılır;
kanıt yoksa faz bitmiş sayılmaz ve çıpa kuralları (§3.3, §7 Faz B) devreye girer.*
