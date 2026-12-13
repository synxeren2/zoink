# Zoink — Windows masaüstü (Tauri v2, Faz C iskeleti)

Tauri v2 iskeleti: statik arayüz (`ui/`, kök siteden kopyalanmış
`style.css` + `assets/logo.svg`/`mascot.svg`/`favicon.svg`) + Rust komut
köprüsü. Bu ekran **tam indirme arayüzü değildir** — iskelet kanıtı:

- Maskot + `zoink.` başlığı, (pasif) URL alanı, **"Araçları kontrol et"**
  butonu ve sonuç kartı.
- Buton, Rust komutu `tool_versions`'u çağırır. Komut önce gömülü
  sidecar'ı (`yt-dlp --version`, `ffmpeg -version`) dener; olmazsa
  uygulama yanındaki `yt-dlp.exe`/`ffmpeg.exe` dosyasına, geliştirmede
  `src-tauri/binaries/` altındaki hedef-üçlüsü adlı dosyaya, en son
  PATH'teki `yt-dlp`/`ffmpeg`'e düşer. Hiçbiri yoksa araç başına
  anlaşılır Türkçe hata gösterir.
- Yanlış/sahte indirme davranışı yoktur. İndirme motoru (analiz,
  kuyruk, ilerleme olayları, iptal) bir sonraki adımdır.

Kimlik: bundle identifier `app.zoink.desktop`, `productName: zoink`,
sürüm `0.1.0`. Pencere 880×760 (min 640×520), WebView2 kurulum modu
`embedBootstrapper`, NSIS kurulumu `currentUser`.

## Yapı

```
desktop/
  package.json              # @tauri-apps/cli ^2, @tauri-apps/api ^2 (devDeps)
  ui/                       # statik frontend (index.html, style.css, main.js, assets/)
  src-tauri/
    Cargo.toml              # tauri 2, tauri-plugin-shell 2, serde/serde_json
    tauri.conf.json         # bundle.externalBin: binaries/yt-dlp|ffmpeg|ffprobe
    build.rs
    capabilities/default.json
    binaries/               # sidecar'lar (repo'ya GİRMEZ, bkz. .gitignore)
    icons/icon.png          # 1024×1024 kaynak ikon; .ico seti `tauri icon` ile
    src/main.rs, src/lib.rs # tool_versions komutu burada
```

Notlar:

- Frontend bundler'sız statik dosyadır; `main.js`, `withGlobalTauri`
  köprüsünü (`window.__TAURI__.core.invoke`) kullanır. `@tauri-apps/api`
  paketi yine de pinlidir — bundler'lı yapıya geçişte import'a çevrilir.
- `capabilities/default.json` shell izinlerini dar tutar:
  `shell:allow-execute` + `shell:allow-spawn`, yalnızca
  `binaries/yt-dlp`, `binaries/ffmpeg`, `binaries/ffprobe` ve yalnızca
  `--version` / `-version` argümanlarıyla. Asıl çağrı yolu Rust
  komutudur; indirme motoru adımında argüman listesi Rust tarafında
  genişletilecek, JS'e doğrudan sidecar spawn'ı açılmayacaktır
  (plan §3.5).
- `devUrl` tanımlı değildir; `tauri dev`, Tauri CLI'ın yerleşik statik
  dosya sunucusuyla `ui/` klasörünü sunar. Ayrı bir frontend dev
  sunucusu gerekmez.

## Önkoşullar (yerel derleme)

- Windows 10 (1809+) / 11, WebView2 Runtime (Win11'de gömülü; yoksa
  kurulum `embedBootstrapper` ile getirir)
- Rust stable (MSVC): `rustup target add x86_64-pc-windows-msvc`
- Microsoft C++ Build Tools (MSVC)
- Node.js 20+

## Yerel geliştirme

```powershell
cd desktop
npm install
# 1) Sidecar'ları indirip hedef-üçlüsü adıyla koy (CI'dakilerle aynı pinler):
#    yt-dlp 2026.12.12  (sha256 aşağıda) -> src-tauri\binaries\yt-dlp-x86_64-pc-windows-msvc.exe
#    ffmpeg BtbN autobuild-2026-12-12-12-49 zip'inden bin\ffmpeg.exe + bin\ffprobe.exe
#    -> src-tauri\binaries\ffmpeg-x86_64-pc-windows-msvc.exe / ffprobe-...exe
# 2) İkon setini üret:
npm run tauri -- icon src-tauri/icons/icon.png
# 3) Geliştirme / derleme:
npm run tauri -- dev
npm run tauri -- build   # NSIS kurulumu: src-tauri\target\release\bundle\nsis\
```

Çıktılar: kurulum `zoink_0.1.0_x64-setup.exe` (NSIS) ve portable
`src-tauri\target\release\zoink.exe` (sidecar'lar kurulumda exe'nin
yanına düz adlarıyla konur; portable kullanımda üç sidecar'ı
`zoink.exe` ile aynı klasöre koymak yeterlidir — `tool_versions`
önce sidecar'ı, olmazsa uygulama yanındaki dosyayı bulur).

## İkon kaynağı

`src-tauri/icons/icon.png` (1024×1024), kök `assets/logo.svg`'den
(koyu `#0B101E` zeminli kare) Chrome headless ile rasterleştirilmiştir.
`.ico` dahil ikon seti repo'da tutulmaz; CI'da ve yerelde
`tauri icon src-tauri/icons/icon.png` ile üretilir
(`tauri.conf.json` → `bundle.icon` bu çıktıyı bekler).

## CI ile derleme (GitHub Actions)

`.github/workflows/windows.yml`, `desktop/**` veya kendi dosyası
değişince (ve elle tetiklenince) `windows-latest` üzerinde derler:

1. Node 20 + Rust stable (MSVC target) + cargo cache
   (`~/.cargo` + `desktop/src-tauri/target`).
2. **Sidecar indirme — runner ağından**, pinli sürüm + SHA256 doğrulaması.
   Hash uyuşmazsa adım fail olur.
3. `npm install` → `tauri icon` → `tauri build` (NSIS).
4. Artifact `zoink-windows`: NSIS setup exe + portable set
   (`zoink.exe`, `yt-dlp.exe`, `ffmpeg.exe`, `ffprobe.exe` yan yana).

### Pinli sidecar sürümleri

| Araç | Sürüm | Kaynak | SHA256 |
|---|---|---|---|
| yt-dlp | `2026.12.12` | `yt-dlp/yt-dlp` releases, `yt-dlp.exe` | `4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6` |
| ffmpeg/ffprobe | BtbN `autobuild-2026-12-12-12-49`, asset `ffmpeg-N-129927-g09108af8f4-win64-gpl.zip` | `FFmpeg-Builds/FFmpeg-Builds` (eski adıyla BtbN) autobuild | `bf1118abdd2ae7ac68500adb62d526800acb2f4a070307ad7290c6cd99ed49c7` |

Sürüm yükseltme: workflow'daki `env:` pinlerini ve bu tabloyu birlikte
güncelle. Dated BtbN autobuild etiketi ileride silinirse indirme 404
verir ve iş kırmızı olur — çözüm pin'i güncel tarihli sürüme çekmektir
(`latest` etiketi bilinçli kullanılmaz; hash'i sabitlenemez).

Lisans notu: Pinli ffmpeg, adından da görüldüğü gibi GPL build'idir
(`win64-gpl`). Build bayraklarının lisans sonucu, ürün lisansı
kararıyla birlikte kapanacak açık kalemdir (plan §8.2, §9 #7);
bu iskelet o kararı vermez.

## Sürüm pinleri özeti

- Tauri: Cargo `tauri = "2"`, `tauri-build = "2"`,
  `tauri-plugin-shell = "2"`; npm `@tauri-apps/cli ^2`,
  `@tauri-apps/api ^2`.
- Rust: stable + `x86_64-pc-windows-msvc`. Node: 20 (CI).
- Uygulama: `0.1.0` her üç yerde de (`package.json`,
  `src-tauri/Cargo.toml`, `tauri.conf.json`) aynı tutulur.

## Kalan iş (bu iskelette yok)

- İndirme motoru: Rust iş yöneticisi, `analyze`/indirme komutları,
  `emit` ile ilerleme olayları, iptal, klasör seçimi (§3.5).
- yt-dlp otomatik güncelleme akışı (hash-doğrulamalı, pinned fallback).
- İmzalama (SmartScreen) ve Faz F release otomasyonu.
