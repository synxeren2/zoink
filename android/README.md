# Zoink — Android (Faz B: gerçek indirme motoru)

Kotlin + Jetpack Compose + Material 3 uygulaması. **İndirme motoru bağlıdır:** analiz
NewPipeExtractor ile, birleştirme `MediaMuxer` kopyalama-remux ile, çıktı `MediaStore`
ile yazılır (plan §3.3 Yol 1 kararı).

Plan: [`../docs/zoink-uygulama-plani.md`](../docs/zoink-uygulama-plani.md) — Faz B, §3.3/§3.4
motor tasarımı, §4 tasarım sistemi, §8.2 lisans.

## ⚖️ Lisans: GPL-3.0

NewPipeExtractor **GPL-3.0** lisanslıdır; bu uygulama kütüphaneyle birlikte dağıtıldığı
için türev bütün GPL-3.0 ile yayımlanır (plan §8.2 kararı). GPL-3.0 metni repo kökündeki
[`LICENSE`](../LICENSE) dosyasındadır (https://www.gnu.org/licenses/gpl-3.0.txt).

## Seçili sürüm seti (pinli)

| Bileşen | Sürüm | Neden |
|---|---|---|
| JDK | 17 (Temurin) | AGP 8.x/Kotlin 2.x için LTS taban |
| Gradle | 8.11.1 (wrapper `distributionUrl` pinli) | AGP 8.10'un varsayılan Gradle hattı |
| Android Gradle Plugin | 8.10.0 | compileSdk 36'yı destekleyen AGP hattı |
| Kotlin | 2.0.21 (+ `org.jetbrains.kotlin.plugin.compose`) | Compose derleyicisi Kotlin plugin'iyle gelir |
| Compose BOM | 2024.10.01 | Compose UI 1.7.x / Material3 1.3.x setini tek pin'den verir |
| compileSdk / targetSdk | 36 / 36 | Android 16 |
| minSdk | 26 | Adaptive icon için yeterli taban |
| **NewPipeExtractor** | **v0.27.1** (`com.github.TeamNewPipe:NewPipeExtractor`, JitPack) | Plan §3.3'teki pinli son stabil (13 Ara 2026 fotoğrafı: v0.27.1, 10 Kas 2026); JitPack build durumu `ok`, commit `6ce85c1af05bbb854bae73f8936fd9f75bb8f9e1` ile doğrulandı. YouTube kırılganlığı için aylık sürüm takibi gerekir (bkz. plan §8.1) |
| OkHttp | 4.12.0 | NewPipe Downloader uygulaması + akış indirme; extractor'ın kendi okhttp'siyle çakışmayı Gradle en yeni sürümle çözer |
| kotlinx-coroutines-android | 1.8.1 | Servis/UI zaman uyumsuz işleri (lifecycle-runtime-ktx ile aynı hat) |
| JUnit | 4.13.2 (test) | JVM birim testleri |

Sürüm değişikliği yapılacaksa Gradle + AGP + Kotlin + BOM birlikte ve CI'da doğrulanarak yapılır.

## Motor akışı (Faz B)

```
Kullanıcı URL -> Analiz (NewPipe StreamInfo, IO + 45 sn timeout)
  -> FormatSelector (saf domain mantığı):
       her yükseklik için en iyi avc1/MP4 video-only + en iyi m4a/ses çifti
         "MP4 720p (birleştirilir)"
       her yükseklikte progressive muxed "MP4 360p (doğrudan)"
       her (konteyner, bitrate) ses kombinasyonu "M4A 128 kbps (ses)"
       her satırda boyut: kesin (contentLength) / ~yaklaşık (bitrate×süre) / bilinmiyor
  -> İndir -> Foreground Service (dataSync): OkHttp ile cache'e parça parça indir
  -> MERGED ise MediaExtractor+MediaMuxer remux (video+ses track probe doğrulaması)
     PROGRESSIVE ise remux'suz doğrudan
  -> MediaStore: Downloads/Zoink (video/mp4) | Music/Zoink (audio/mp4)
     dosya adı: sanitize başlık + kalite etiketi
```

- **Kurallar:** WebM/Opus video-only çiftleri sessiz video üretmemek için listelenmez
  (not düşülür). Remux uyumsuzluğunda dosyalar silinir ve anlaşılır Türkçe hata gösterilir
  ("Bu format birleştirilemedi; ses (M4A) veya 360p seçeneğini dene"). İptal (bildirimden
  veya ekrandan) indirmeyi ve servisi durdurur, yarım dosyalar silinir.
- **Hata çevirisi:** bot engeli / 403 / zaman aşımı / gizli-kaldırılmış video gibi gerçek
  extractor hataları `UserError` ile Türkçeye çevrilir; ham metin kullanıcıya aynen basılmaz.
- **Birim testleri** (`:app:testDebugUnitTest`, CI'da assemble öncesi): YoutubeUrl ayrıştırma,
  tüm yükseklik/bitrate listesi üretimi, boyut hesabı (kesin/yaklaşık/bilinmiyor), varsayılan
  seçim, sessiz-video kapısı, hata çevirisi, dosya adı temizliği. Canlı YouTube çağrısı
  testlerde koşulmaz (CI IP'lerinden bot engeli flaky olur); canlı kanıt cihaz testindedir.

## Proje yapısı

```
android/
├── settings.gradle.kts        # google/mavenCentral + JitPack (NewPipeExtractor)
├── build.gradle.kts           # plugin sürüm pinleri (kök)
├── gradle/wrapper/            # wrapper jar + properties (Gradle 8.11.1 pinli)
├── gradlew / gradlew.bat
└── app/
    ├── build.gradle.kts       # applicationId: app.zoink, Compose açık
    └── src/
        ├── main/
        │   ├── AndroidManifest.xml   # INTERNET/POST_NOTIFICATIONS/FGS izinleri + DownloadService
        │   ├── java/app/zoink/
        │   │   ├── ZoinkApplication.kt      # NewPipe init (OkHttpDownloader)
        │   │   ├── MainActivity.kt          # paylaş-intent (ACTION_SEND) ilk metni alır
        │   │   ├── domain/                  # saf mantık (test edilebilir)
        │   │   │   ├── StreamOptions.kt     # aday/seçenek modeli, FormatSelector, boyut tahmini
        │   │   │   └── UserError.kt         # ham hata -> Türkçe kullanıcı mesajı
        │   │   ├── data/
        │   │   │   ├── OkHttpDownloader.kt  # NewPipe Downloader soyutlaması + paylaşılan client
        │   │   │   └── NewPipeAnalyzer.kt   # StreamInfo -> domain modeli (IO, timeout)
        │   │   ├── download/
        │   │   │   ├── DownloadService.kt   # FGS dataSync: indir -> remux -> MediaStore, bildirim/iptal
        │   │   │   ├── DownloadState.kt     # UI'a tek işlik durum akışı
        │   │   │   ├── FileDownloader.kt    # OkHttp akış indirici (ilerleme raporlu)
        │   │   │   ├── Remuxer.kt           # MediaExtractor/MediaMuxer kopyalama + track probe
        │   │   │   └── MediaStoreWriter.kt  # Downloads/Zoink | Music/Zoink yazımı
        │   │   └── ui/
        │   │       ├── Theme.kt             # M3 dark-first: #0B101E + lime #BFFF2E
        │   │       ├── ZoinkApp.kt          # Ana (analiz/sonuç/format/indir) / Kuyruk / Geçmiş
        │   │       └── YoutubeUrl.kt        # saf Kotlin URL ayrıştırma (birim testli)
        │   └── res/
        │       ├── drawable/ic_stat_zoink.xml       # bildirim silüet ikonu (Faz B §4.6)
        │       ├── drawable/ic_zoink_cat.xml        # favicon.svg -> vector (32x32)
        │       ├── mipmap-anydpi-v26/ic_launcher*.xml
        │       └── values/{colors,themes}.xml
        └── test/java/app/zoink/   # JVM birim testleri (YoutubeUrl, FormatSelector, UserError)
```

## Ekranlar

- **Ana (Analiz):** URL alanı + Yapıştır + Analiz Et (loading → sonuç kartı başlık/kanal/süre
  + degrade yer tutucu kapak alanı; Coil Faz D) → kaydırılabilir radio format listesi
  (her satır: etiket + kalite/konteyner/codec/boyut) → tam genişlik İndir butonu →
  ekranda ilerleme + iptal. Video modunda video seçenekleri, Ses modunda ses seçenekleri;
  varsayılan video 720p çifti (yoksa ≤720 en yüksek), varsayılan ses en yüksek m4a.
- **Kuyruk / Geçmiş:** maskotlu boş-durum ekranları (Faz D'de dolacak; bu fazda dokunulmadı).
- **Bildirim:** ilerleme %'si + İptal aksiyonu; bitince "İndirildi" bildirimi (uygulamayı açar).

## Derleme

Yerel: JDK 17 + Android SDK ile `./gradlew :app:assembleDebug` (bu turda yerel SDK
kullanılmadı; derleme GitHub Actions'tadır).

Normal akış **GitHub Actions**'tır (`.github/workflows/android.yml`): JDK 17 + pinli SDK
(Android 36) kurar, önce `:app:testDebugUnitTest`, sonra `:app:assembleDebug` çıktısını
`zoink-android-debug` artifact adıyla yükler.

## Faz B'de olmayanlar (Faz D'ye devredilenler)

- Kuyruk/Geçmiş ekranların dolması, indirme geçmişi kalıcılığı — Faz D.
- Küçük resim yükleme (Coil), bildirim hız/ETA cilası, tamamlandı jesti — Faz D.
- Altyazı/Kapak modları — Faz D/v2 (çipler pasif tutulur).
- URL süresi dolmasında otomatik yeniden analiz (plan §3.6) — Faz D adayı; Faz B'de
  analizden indirmeye geçiş kullanıcı akışıyla kısadır.
