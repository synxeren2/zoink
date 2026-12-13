#!/usr/bin/env python3
"""Zoink landing sitesi icin statik QA kontrolleri (sadece stdlib).

Kullanim:
    python tests/check_site.py
    python tests/check_site.py <kok-dizin-yolu>

Dosya yoksa script cokmez; ilgili kontroller FAIL olarak raporlanir.
Exit code: FAIL varsa 1, yoksa 0.
"""

import re
import sys
from pathlib import Path

REQUIRED_FILES = ["index.html", "style.css", "landing.js", "backend/server.py"]

# Landing sayfası: üst bar hedefleri + Ekranlar/İndirme bölümleri + footer {year} + şartlar
REQUIRED_IDS = [
    "ust",
    "ozellikler",
    "ekranlar",
    "indir",
    "year",
    # Faz 4: şartlar/gizlilik bölümü (landing'de AYNEN korunur)
    "terms",
]

# Ayarlar arayuzu + eski indirme UI'i kaldirildi: su id'ler index.html'de OLMAMALI
FORBIDDEN_IDS = [
    "settings-btn",
    "settings-modal",
    "quality-select",
    "audio-format-select",
    "audio-bitrate-select",
    "filename-input",
    "set-use-local",
    "cobalt-api-input",
    "cobalt-key-input",
    "subtitle-lang-select",
    "close-settings-btn",
    "reset-settings-btn",
    "save-settings-btn",
    # Landing donusumu: eski indirme arayuzu id'leri (form/sonuc/kuyruk/playlist/gecmis/proxy)
    "url-form",
    "url-input",
    "paste-btn",
    "clear-btn",
    "submit-btn",
    "loading",
    "result-section",
    "video-thumb",
    "video-title",
    "video-author",
    "format-grid",
    "selected-info",
    "download-btn",
    "local-toggle",
    "proxy-select",
    "queue-section",
    "queue-list",
    "queue-empty",
    "queue-note",
    "bulk-input",
    "bulk-add-btn",
    "queue-start-btn",
    "queue-add-btn",
    "playlist-section",
    "playlist-list",
    "playlist-title",
    "playlist-summary",
    "playlist-truncated-note",
    "playlist-select-all-btn",
    "playlist-select-none-btn",
    "playlist-add-btn",
    "history-list",
    "clear-history-btn",
    "toast-container",
]

results = []  # (status, name, detail)


def record(status, name, detail=""):
    results.append((status, name, detail))
    suffix = f" - {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}")


def read_text(path):
    """Dosyayi guvenli sekilde oku; okunamazsa None don."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def main():
    # Windows konsolunda Turkce karakterler icin utf-8'e zorla (mümkünse)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if len(sys.argv) > 1:
        base = Path(sys.argv[1]).resolve()
    else:
        # tests/check_site.py -> kok dizin bu dosyanin bir ustunun ustu
        base = Path(__file__).resolve().parent.parent

    print(f"Denetlenen kok dizin: {base}")
    print("-" * 60)

    # 1) Dosya varligi
    contents = {}
    for rel in REQUIRED_FILES:
        path = base / rel
        if path.is_file():
            record("PASS", f"Dosya var: {rel}")
            contents[rel] = read_text(path)
            if contents[rel] is None:
                record("FAIL", f"Dosya okunamadi: {rel}")
        else:
            record("FAIL", f"Dosya var: {rel}", "bulunamadi")
            contents[rel] = None

    # 2) HTML icindeki gerekli ID'ler
    html = contents.get("index.html")
    for element_id in REQUIRED_IDS:
        if html is None:
            record("FAIL", f"HTML id: {element_id}", "index.html yok/okunamadi")
            continue
        pattern = r"""\bid\s*=\s*["']""" + re.escape(element_id) + r"""["']"""
        if re.search(pattern, html):
            record("PASS", f"HTML id: {element_id}")
        else:
            record("FAIL", f"HTML id: {element_id}", "bulunamadi")

    # 2b) Ayarlar arayuzu kaldirildi: bu id'ler index.html'de OLMAMALI
    for element_id in FORBIDDEN_IDS:
        if html is None:
            record("FAIL", f"HTML id YOK: {element_id}", "index.html yok/okunamadi")
            continue
        pattern = r"""\bid\s*=\s*["']""" + re.escape(element_id) + r"""["']"""
        if re.search(pattern, html):
            record("FAIL", f"HTML id YOK: {element_id}", "id hala var (ayarlar kaldirilmaliydi)")
        else:
            record("PASS", f"HTML id YOK: {element_id}")

    # 3) style.css bos degil mi?
    css = contents.get("style.css")
    if css is None:
        record("FAIL", "style.css bos degil", "dosya yok/okunamadi")
    elif not css.strip():
        record("FAIL", "style.css bos degil", "dosya bos")
    elif len(css.encode("utf-8", errors="replace")) < 100:
        record("WARN", "style.css bos degil", f"cok kucuk ({len(css)} karakter)")
    else:
        record("PASS", "style.css bos degil", f"{len(css)} karakter")

    # 4) Landing: landing.js var, indirme mantigi (noembed) yok; index.html landing.js'e bagli, app.js yok
    js = contents.get("landing.js")
    if js is None:
        record("FAIL", "landing.js indirme mantigi kaldirildi (noembed yok)", "dosya yok/okunamadi")
    elif "noembed" in js.lower():
        record("FAIL", "landing.js indirme mantigi kaldirildi (noembed yok)", "noembed hala landing.js'de")
    else:
        record("PASS", "landing.js indirme mantigi kaldirildi (noembed yok)")
    if html is None:
        record("FAIL", "index.html landing.js'e bagli (app.js yok)", "index.html yok/okunamadi")
    elif 'src="landing.js"' in html and "app.js" not in html:
        record("PASS", "index.html landing.js'e bagli (app.js yok)")
    else:
        record("FAIL", "index.html landing.js'e bagli (app.js yok)", "landing.js script etiketi yok veya app.js hala var")
    if (base / "app.js").is_file():
        record("FAIL", "Eski app.js kaldirildi", "app.js hala var")
    else:
        record("PASS", "Eski app.js kaldirildi")

    # 5) backend/server.py python compile oluyor mu?
    server_path = base / "backend" / "server.py"
    server_src = contents.get("backend/server.py")
    if server_src is None:
        record("FAIL", "backend/server.py compile", "dosya yok/okunamadi")
    else:
        try:
            # __pycache__ yazmadan dogrudan compile et
            compile(server_src, str(server_path), "exec")
            record("PASS", "backend/server.py compile")
        except SyntaxError as exc:
            record("FAIL", "backend/server.py compile", str(exc))

    # 5b) Faz 1: backend job sistemi + /api/info uclari var mi?
    faz1_checks = [
        ("/api/jobs", "/api/jobs ucu"),
        ("/api/info", "/api/info ucu"),
        ("class JobManager", "JobManager sinifi"),
        ("def build_job_args", "build_job_args fonksiyonu"),
        ("def build_video_args", "build_video_args fonksiyonu"),
        ("after_move:", "after_move filepath yakalama"),
        ("MAX_CONCURRENT", "MAX_CONCURRENT ayari"),
        ("JOB_TTL_MINUTES", "JOB_TTL_MINUTES ayari"),
        ("acodec!=none", "sessiz-video korumasi (acodec!=none)"),
    ]
    for needle, label in faz1_checks:
        if server_src is None:
            record("FAIL", f"backend/server.py: {label}", "dosya yok/okunamadi")
        elif needle in server_src:
            record("PASS", f"backend/server.py: {label}")
        else:
            record("FAIL", f"backend/server.py: {label}", "bulunamadi")

    # 5c) Faz 2 frontend istemci kontrolleri landing donusumunde kaldirildi
    # (indirme arayuzu yok; backend job/info kontrolleri 5b'de aynen kaldi).

    # 5d) Faz 3: backend subtitle/thumbnail job argumanlari + coklu site dogrulama
    faz3_backend_checks = [
        ("--write-subs", "subtitle: --write-subs"),
        ("--write-auto-subs", "subtitle: --write-auto-subs"),
        ("--convert-subs", "subtitle: --convert-subs"),
        ("--write-thumbnail", "thumbnail: --write-thumbnail"),
        ("--convert-thumbnails", "thumbnail: --convert-thumbnails"),
        ('"subtitle"', 'kind "subtitle" kabul ediliyor'),
        ('"thumbnail"', 'kind "thumbnail" kabul ediliyor'),
        ("subtitleLang", "subtitleLang govde alani"),
        ("def validate_url", "tek validate_url noktasi"),
        ("_is_blocked_host", "SSRF korumasi (_is_blocked_host)"),
        ("127.0.0.0/8", "SSRF: 127.0.0.0/8 blogu"),
    ]
    for needle, label in faz3_backend_checks:
        if server_src is None:
            record("FAIL", f"Faz 3 backend: {label}", "dosya yok/okunamadi")
        elif needle in server_src:
            record("PASS", f"Faz 3 backend: {label}")
        else:
            record("FAIL", f"Faz 3 backend: {label}", "bulunamadi")
    # Faz 3 eski stub'i ("henuz desteklenmiyor") kaldirilmali; subtitle/thumbnail artik gercek is.
    if server_src is None:
        record("FAIL", "Faz 3 backend: eski 400 stub'i kaldirildi", "dosya yok/okunamadi")
    elif "henüz desteklenmiyor" in server_src:
        record("FAIL", "Faz 3 backend: eski 400 stub'i kaldirildi", "stub hala var")
    else:
        record("PASS", "Faz 3 backend: eski 400 stub'i kaldirildi")

    # 5e) Faz 3 frontend kontrolleri landing donusumunde kaldirildi
    # (backend subtitle/thumbnail kontrolleri 5d'de aynen kaldi).

    # 5f) Faz 4: IP hiz limiti + sure/boyut sinirlari + TRUST_PROXY + sartlar bolumu
    faz4_backend_checks = [
        ("RATE_LIMIT_PER_MINUTE", "RATE_LIMIT_PER_MINUTE ayari"),
        ("RATE_LIMIT_INFO_PER_MINUTE", "RATE_LIMIT_INFO_PER_MINUTE ayari"),
        ("MAX_DURATION_SECONDS", "MAX_DURATION_SECONDS ayari"),
        ('"MAX_FILE_MB", 2048', "MAX_FILE_MB varsayilani 2048 (Faz 4)"),
        ("TRUST_PROXY", "TRUST_PROXY ayari"),
        ("X-Forwarded-For", "X-Forwarded-For istemci IP tespiti"),
        ("--match-filter", "--match-filter sure siniri baglantisi"),
        ("Çok fazla istek gönderdiniz, bir dakika bekleyip tekrar deneyin.", "429 Turkce hiz limiti mesaji"),
        ("class RateLimiter", "RateLimiter sinifi"),
        ("prune_rate_limiters", "hiz limiti sayaç budama (TTL dongusu)"),
        ("_client_ip", "_client_ip yardimcisi"),
    ]
    for needle, label in faz4_backend_checks:
        if server_src is None:
            record("FAIL", f"Faz 4 backend: {label}", "dosya yok/okunamadi")
        elif needle in server_src:
            record("PASS", f"Faz 4 backend: {label}")
        else:
            record("FAIL", f"Faz 4 backend: {label}", "bulunamadi")
    faz4_html_checks = [
        ('<details id="terms"', "#terms details bolumu (index.html)"),
        ('href="#terms"', "footer #terms linkleri (index.html)"),
        ("telif@ornek-site.com", "telif iletisim placeholder'i (index.html)"),
        ("Kullanım Şartları ve Gizlilik", "sartlar basligi (index.html)"),
    ]
    for needle, label in faz4_html_checks:
        if html is None:
            record("FAIL", f"Faz 4 frontend: {label}", "dosya yok/okunamadi")
        elif needle in html:
            record("PASS", f"Faz 4 frontend: {label}")
        else:
            record("FAIL", f"Faz 4 frontend: {label}", "bulunamadi")
    # Faz 4 yayin rehberi: iki README'de de FINAL env tablosu + VPS/systemd/nginx izleri
    backend_readme = read_text(base / "backend" / "README_BACKEND.md") or ""
    root_readme = read_text(base / "README.md") or ""
    faz4_docs_haystack = backend_readme + "\n" + root_readme
    for needle, label in [
        ("MAX_DURATION_SECONDS", "README: MAX_DURATION_SECONDS"),
        ("RATE_LIMIT_PER_MINUTE", "README: RATE_LIMIT_PER_MINUTE"),
        ("RATE_LIMIT_INFO_PER_MINUTE", "README: RATE_LIMIT_INFO_PER_MINUTE"),
        ("TRUST_PROXY", "README: TRUST_PROXY"),
        ("systemd", "README: systemd ornegi"),
        ("proxy_read_timeout", "README: nginx proxy_read_timeout"),
    ]:
        if needle in faz4_docs_haystack:
            record("PASS", f"Faz 4 dokuman: {label}")
        else:
            record("FAIL", f"Faz 4 dokuman: {label}", "bulunamadi")

    # 5g) Saglayici fallback'i: env'ler + provider fonksiyonu + moov trak dogrulamasi
    provider_checks = [
        ("PROVIDER_FALLBACK", "PROVIDER_FALLBACK env'i"),
        ("YOINKTOOLS_BASE_URL", "YOINKTOOLS_BASE_URL env'i"),
        ("def download_via_alternative_provider", "download_via_alternative_provider fonksiyonu"),
        ("def mp4_trak_handlers", "mp4_trak_handlers (moov trak dogrulamasi)"),
        ("def validate_alternative_file", "validate_alternative_file dogrulama kapisi"),
        ("import struct", "MP4 kutu ayristirmasi (struct)"),
        ("hdlr", "hdlr handler_tipi okuma"),
        ("PROVIDER_OPEN_TIMEOUT", "saglayici acilis timeout'u"),
        ("alternatif sağlayıcı da olmadı", "kullaniciya donen alternatif hata eki (marka yok)"),
    ]
    for needle, label in provider_checks:
        if server_src is None:
            record("FAIL", f"Provider fallback backend: {label}", "dosya yok/okunamadi")
        elif needle in server_src:
            record("PASS", f"Provider fallback backend: {label}")
        else:
            record("FAIL", f"Provider fallback backend: {label}", "bulunamadi")
    for needle, label in [
        ("PROVIDER_FALLBACK", "README: PROVIDER_FALLBACK"),
        ("YOINKTOOLS_BASE_URL", "README: YOINKTOOLS_BASE_URL"),
    ]:
        if needle in faz4_docs_haystack:
            record("PASS", f"Provider fallback dokuman: {label}")
        else:
            record("FAIL", f"Provider fallback dokuman: {label}", "bulunamadi")

    # 5i) Zorla saglayici modu: proxy-select provider secenegi + onlyProvider/forceProvider izleri
    forced_backend_checks = [
        ("onlyProvider", "legacy onlyProvider parametresi (server.py)"),
        ("forceProvider", "jobs forceProvider alani (server.py)"),
        ("_forceProvider", "job _forceProvider alani (server.py)"),
        ("alternatif sağlayıcı yalnızca YouTube bağlantılarında çalışır",
         "zorla mod YouTube disi reddi (server.py, markasiz)"),
        ("PROVIDER_FALLBACK=0); zorla sağlayıcı modu kullanılamaz",
         "zorla mod kapaliyken hata mesaji (server.py)"),
    ]
    for needle, label in forced_backend_checks:
        if server_src is None:
            record("FAIL", f"Zorla saglayici backend: {label}", "dosya yok/okunamadi")
        elif needle in server_src:
            record("PASS", f"Zorla saglayici backend: {label}")
        else:
            record("FAIL", f"Zorla saglayici backend: {label}", "bulunamadi")
    # Zorla saglayici frontend kontrolleri landing donusumunde kaldirildi
    # (proxy secici yok; backend kontrolleri yukarida aynen kaldi).
    for needle, label in [
        ("onlyProvider", "README: onlyProvider"),
        ("forceProvider", "README: forceProvider"),
    ]:
        if needle in faz4_docs_haystack:
            record("PASS", f"Zorla saglayici dokuman: {label}")
        else:
            record("FAIL", f"Zorla saglayici dokuman: {label}", "bulunamadi")

    # 5h) Zoink rebrand: marka/service adi + ZOINK_FILE marker korunur
    # (harici saglayici YOINKTOOLS_BASE_URL / yoink.tools adlari AYNEN kalir, bakilmez).
    # Landing JS'i localStorage kullanmaz: eski ytindir_* anahtarlari artik aranmaz.
    rebrand_checks = []
    if server_src is not None:
        rebrand_checks += [
            ('"zoink-backend"', "health service zoink-backend (server.py)"),
            ("ZOINK_FILE:", "ZOINK_FILE marker (server.py)"),
            ('"Zoink/1.0"', "Server basligi Zoink/1.0 (server.py)"),
        ]
    if html is not None:
        rebrand_checks += [
            ("<title>Zoink — Linki yapıştır. Zoink’la.</title>", "index title Zoink landing (index.html)"),
            ("zoink<b>.</b>", "marka kilidi zoink. (index.html)"),
        ]
    for needle, label in rebrand_checks:
        haystack = server_src if "server.py" in label else html
        if haystack is not None and needle in haystack:
            record("PASS", f"Zoink rebrand: {label}")
        else:
            record("FAIL", f"Zoink rebrand: {label}", "bulunamadi")
    if server_src is not None and "yoink-backend" not in server_src:
        record("PASS", "Zoink rebrand: eski yoink-backend service adi kalmadi")
    else:
        record("FAIL", "Zoink rebrand: eski yoink-backend service adi kalmadi", "hala var/yok")
    if js is not None and "ytindir_settings_v1" not in js and "localStorage" not in js:
        record("PASS", "Landing: landing.js localStorage/indirme anahtari kullanmiyor")
    else:
        record("FAIL", "Landing: landing.js localStorage/indirme anahtari kullanmiyor", "bulunamadi/eski anahtar var")

    # 6) assets/favicon.svg var mi?
    favicon = base / "assets" / "favicon.svg"
    if favicon.is_file():
        try:
            size = favicon.stat().st_size
        except OSError:
            size = 0
        if size > 0:
            record("PASS", "Dosya var: assets/favicon.svg", f"{size} bayt")
        else:
            record("WARN", "Dosya var: assets/favicon.svg", "dosya bos")
    else:
        record("FAIL", "Dosya var: assets/favicon.svg", "bulunamadi")

    # 6b) Landing hero: maskot dosyasi + gorunur buyuk baslik (sr-only degil)
    mascot = base / "assets" / "mascot.svg"
    if mascot.is_file():
        try:
            msize = mascot.stat().st_size
        except OSError:
            msize = 0
        if msize > 0:
            record("PASS", "Dosya var: assets/mascot.svg", f"{msize} bayt")
        else:
            record("FAIL", "Dosya var: assets/mascot.svg", "dosya bos")
    else:
        record("FAIL", "Dosya var: assets/mascot.svg", "bulunamadi")
    if html is None:
        record("FAIL", "Hero: 'tek tikla indirin' basligi kaldirildi", "index.html yok/okunamadi")
        record("FAIL", "Hero: gorunur h1 + mascot img", "index.html yok/okunamadi")
    else:
        if "tek tıkla indirin" in html:
            record("FAIL", "Hero: 'tek tikla indirin' basligi kaldirildi", "baslik metni hala index.html'de")
        else:
            record("PASS", "Hero: 'tek tikla indirin' basligi kaldirildi")
        if "assets/mascot.svg" in html and "<h1>Linki yapıştır. Zoink’la.</h1>" in html:
            record("PASS", "Hero: gorunur h1 + mascot img")
        else:
            record("FAIL", "Hero: gorunur h1 + mascot img", "mascot img veya gorunur h1 yok")

    # 6c) Landing kontrolleri: release linkleri, mockup siniflari, ekran bolumu, durust rozetler
    landing_checks = [
        ("https://github.com/synxeren2/zoink/releases/download/v0.1.0/zoink-android-v0.1.0-debug.apk",
         "Landing: Android APK release linki (index.html)"),
        ("https://github.com/synxeren2/zoink/releases/download/v0.1.0/zoink-windows-v0.1.0-setup.exe",
         "Landing: Windows setup release linki (index.html)"),
        ("https://github.com/synxeren2/zoink/releases/tag/v0.1.0",
         "Landing: v0.1.0 release sayfasi linki (index.html)"),
        ('id="ekranlar"', "Landing: Ekranlar bolumu id=ekranlar (index.html)"),
        ('id="ozellikler"', "Landing: Ozellikler bolumu id=ozellikler (index.html)"),
        ('id="indir"', "Landing: Indirme CTA bolumu id=indir (index.html)"),
        ('class="phone-mock', "Landing: telefon mockup sinifi phone-mock (index.html)"),
        ("win-mock", "Landing: Windows pencere mockup sinifi win-mock (index.html)"),
        ("ph-nav", "Landing: telefon alt navigasyon sinifi ph-nav (index.html)"),
        ("win-tools", "Landing: Windows Kurulu araclar sinifi win-tools (index.html)"),
        ("2026.12.12", "Landing: Windows mockup yt-dlp pini 2026.12.12 (index.html)"),
        ("N-129927", "Landing: Windows mockup ffmpeg pini N-129927 (index.html)"),
        ("Örnek video başlığı", "Landing: telefon mockup ornek sonuc karti (index.html)"),
        ("Geliştiriliyor", "Landing: ozellik kartlarinda gelistiriliyor rozeti (index.html)"),
        ("Yakında", "Landing: ozellik kartlarinda yakinda rozeti (index.html)"),
        ("Hemen dene", "Landing: alt CTA basligi Hemen dene (index.html)"),
    ]
    for needle, label in landing_checks:
        if html is None:
            record("FAIL", label, "index.html yok/okunamadi")
        elif needle in html:
            record("PASS", label)
        else:
            record("FAIL", label, "bulunamadi")

    # 7) Landing genel kontrol: landing.js'teki tum $("#...") ID referanslari index.html'de var mi?
    if js is None or html is None:
        record("FAIL", "landing.js $() ID referanslari HTML'de var", "landing.js/index.html yok/okunamadi")
    else:
        referenced = sorted(set(re.findall(r"""\$\(\s*["']#([A-Za-z0-9_-]+)["']\s*\)""", js)))
        html_ids = set(re.findall(r"""\bid\s*=\s*["']([^"']+)["']""", html))
        missing = [i for i in referenced if i not in html_ids]
        if missing:
            for mid in missing:
                record("FAIL", f"landing.js ID referansi: #{mid}", "index.html'de yok")
        else:
            record("PASS", "landing.js $() ID referanslari HTML'de karsilaniyor", f"{len(referenced)} benzersiz id")

    # Ozet
    total = len(results)
    passed = sum(1 for s, _, _ in results if s == "PASS")
    failed = sum(1 for s, _, _ in results if s == "FAIL")
    warned = sum(1 for s, _, _ in results if s == "WARN")

    print("-" * 60)
    print(f"Ozet: {passed}/{total} gecti, {failed} FAIL, {warned} WARN")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
