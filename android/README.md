# Zoink — Android (Faz A iskeleti)

Kotlin + Jetpack Compose + Material 3 iskeleti. Bu fazda **gerçek çıkarma/indirme yoktur**;
arayüz dürüst placeholder'dır, sahte video verisi üretilmez. İndirme motoru
(NewPipeExtractor + MediaMuxer önerisi, plan §3.3) Faz B'de bağlanacaktır.

Plan: [`../docs/zoink-uygulama-plani.md`](../docs/zoink-uygulama-plani.md) — Faz A, §4 tasarım sistemi,
§4.6 maskot bölümü.

## Seçili sürüm seti (pinli, Aralık 2026 bağlamında çalışan kombinasyon)

| Bileşen | Sürüm | Neden |
|---|---|---|
| JDK | 17 (Temurin) | AGP 8.x/Kotlin 2.x için LTS taban |
| Gradle | 8.11.1 (wrapper `distributionUrl` pinli) | AGP 8.10'un varsayılan Gradle hattı |
| Android Gradle Plugin | 8.10.0 | compileSdk 36'yı destekleyen AGP hattı; en yeniyi körlemesine almak yerine olgun 8.10 pinlendi |
| Kotlin | 2.0.21 (+ `org.jetbrains.kotlin.plugin.compose`) | Compose derleyicisi artık Kotlin plugin'iyle gelir; 2.0.21 olgun ve BOM 2024.10.01 ile uyumlu |
| Compose BOM | 2024.10.01 | Compose UI 1.7.x / Material3 1.3.x / activity-compose 1.9.3 / core-ktx 1.13.1 setini tek pin'den verir |
| compileSdk / targetSdk | 36 / 36 | Android 16; sorun çıkarsa setin tamamı birlikte 35'e çekilip CI'da düzeltilir |
| minSdk | 26 | Adaptive icon için yeterli taban; legacy PNG gerekmez |

Sürüm değişikliği yapılacaksa Gradle + AGP + Kotlin + BOM birlikte ve CI'da doğrulanarak yapılır.

## Proje yapısı

```
android/
├── settings.gradle.kts
├── build.gradle.kts          # plugin sürüm pinleri (kök)
├── gradle/wrapper/           # wrapper jar + properties (Gradle 8.11.1 pinli)
├── gradlew / gradlew.bat
└── app/
    ├── build.gradle.kts      # applicationId: app.zoink, Compose açık
    └── src/main/
        ├── AndroidManifest.xml
        ├── java/app/zoink/
        │   ├── MainActivity.kt          # paylaş-intent (ACTION_SEND) ilk metni alır
        │   └── ui/
        │       ├── Theme.kt             # M3 dark-first: #0B101E + lime #BFFF2E
        │       ├── ZoinkApp.kt          # Ana / Kuyruk / Geçmiş (basit state)
        │       └── YoutubeUrl.kt        # watch/shorts/youtu.be video-id doğrulama
        └── res/
            ├── drawable/ic_zoink_cat.xml          # favicon.svg -> vector (32x32)
            ├── drawable/ic_launcher_foreground.xml # adaptive ön plan (108dp)
            ├── mipmap-anydpi-v26/ic_launcher*.xml  # adaptive icon: bg #0B101E + foreground
            └── values/{colors,themes}.xml
```

## Ekranlar (Faz A)

- **Üst bar:** maskot ikonu + `zoink.` metni.
- **Ana (Analiz):** URL alanı ("YouTube linki yapıştır"), Yapıştır butonu (panodan okur),
  Analiz Et butonu (boşken disabled), mod çipleri — Video/Ses aktif, Altyazı/Kapak pasif placeholder.
  Basit doğrulama video kimliğini çıkarır; geçersizse hata metni gösterir.
  Geçerli linkte dürüst durum kartı: *"Sonuç motoru Faz B'de bağlanacak..."* — başlık/süre/kapak/format **uydurulmaz**.
- **Kuyruk / Geçmiş:** maskotlu boş-durum ekranları ("Henüz bir şey yok" + kısa açıklama).
- Alt `NavigationBar`: Ana / Kuyruk / Geçmiş. Tek aktivite, navigation şimdilik state ile.

## Derleme

Yerel: JDK 17 + Android SDK ile:

```bash
./gradlew :app:assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

Normal akış **GitHub Actions**'tır (`.github/workflows/android.yml`): JDK 17 + pinli SDK
(Android 36) kurar, wrapper varsa `./gradlew`, yoksa `setup-gradle` ile pinli Gradle 8.11.1
çalıştırır ve `:app:assembleDebug` çıktısını `zoink-android-debug` artifact adıyla yükler.

> Not: Gradle wrapper jar'ı bu turda doğrudan Gradle deposundan alınıp eklendi (8.11.1).
> Wrapper hiç olmasaydı CI `setup-gradle` dalından derlerdi; ilk yerel kurulumda
> `./gradlew wrapper` ile üretmek de aynı sürümü verir.

## Faz A'da olmayanlar (Faz B/D'ye devredilenler)

- Gerçek analiz/indirme motoru, kuyruk servisi, bildirim, izinler (INTERNET vb.) — **Faz B**.
- Sahte/fixture video verisi — bilinçli olarak yok (plan Faz A metnindeki fixture fikri bu turda uygulanmadı).
- Space Grotesk + Inter font gömme, light tema — Faz D/v2 (plan §4.2–4.3).
- Monochrome (themed) icon katmanı, legacy PNG mipmap seti, splash cilası, hata pozu — Faz D (plan §4.6).
- Gerçek cihaz/emülatör ekran görüntüsü ve launcher maske kırpma kontrolü — cihaz turunda.
