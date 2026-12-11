#!/usr/bin/env python3
"""YouTube indir sitesi icin statik QA kontrolleri (sadece stdlib).

Kullanim:
    python tests/check_site.py
    python tests/check_site.py <kok-dizin-yolu>

Dosya yoksa script cokmez; ilgili kontroller FAIL olarak raporlanir.
Exit code: FAIL varsa 1, yoksa 0.
"""

import re
import sys
from pathlib import Path

REQUIRED_FILES = ["index.html", "style.css", "app.js", "backend/server.py"]

REQUIRED_IDS = [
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
    "download-btn",
    "history-list",
    "clear-history-btn",
    "toast-container",
    # Faz 2: kuyruk + playlist bolumu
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
    # Ek gorev: indirme yolu (proxy) secici
    "proxy-select",
    # Faz 4: şartlar/gizlilik bölümü
    "terms",
]

# Ayarlar arayuzu kaldirildi: su id'ler index.html'de OLMAMALI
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

    # 4) app.js icinde "noembed" ve "youtube" geciyor mu?
    js = contents.get("app.js")
    for keyword in ("noembed", "youtube"):
        if js is None:
            record("FAIL", f'app.js icinde "{keyword}"', "dosya yok/okunamadi")
        elif keyword in js.lower():
            record("PASS", f'app.js icinde "{keyword}"')
        else:
            record("FAIL", f'app.js icinde "{keyword}"', "bulunamadi")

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

    # 5c) Faz 2: app.js job/info istemci uclari var mi?
    faz2_checks = [
        ("/api/jobs", "/api/jobs istemcisi"),
        ("/api/info", "/api/info istemcisi"),
        ("Kuyruğa ekle", "Kuyruğa ekle butonu metni (app.js/index.html)"),
        ("proxyMethod", "proxyMethod ayari (proxy secici)"),
        ("piped-ducks", "piped-ducks secenegi"),
        ("downloadViaSingleBrowserDirect", "tek host dali"),
    ]
    faz2_haystack = (js or "") + "\n" + (html or "")
    for needle, label in faz2_checks:
        if js is None:
            record("FAIL", f"Faz 2: {label}", "app.js yok/okunamadi")
        elif needle in faz2_haystack:
            record("PASS", f"Faz 2: {label}")
        else:
            record("FAIL", f"Faz 2: {label}", "bulunamadi")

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

    # 5e) Faz 3: frontend tur kartlari + generic akis + job ile tekil indirme
    faz3_frontend_checks = [
        ('data-mode="subtitle"', "Altyazi sekmesi (index.html)"),
        ('data-mode="thumbnail"', "Kapak sekmesi (index.html)"),
        ("settings.subtitleLang", "settings.subtitleLang saklaniyor"),
        ('kind: "subtitle"', "subtitle formati karti"),
        ('kind: "thumbnail"', "thumbnail formati karti"),
        ("downloadViaJob", "tekil job indirme yardimcisi"),
        ("isYouTube: false", "generic current isaretli"),
        ("Altyazı/kapak sunucu üzerinden indirilir", "altyazı/kapak job notu"),
        ("genericCandidateUrl", "generic URL adayi yardimcisi"),
        ("item.thumb", "gecmis thumb kullanimi"),
        ("jobPayloadForFormat", "kind'e gore job govdesi kurucu"),
    ]
    faz3_haystack = (js or "") + "\n" + (html or "")
    for needle, label in faz3_frontend_checks:
        if js is None:
            record("FAIL", f"Faz 3 frontend: {label}", "dosya yok/okunamadi")
        elif needle in faz3_haystack:
            record("PASS", f"Faz 3 frontend: {label}")
        else:
            record("FAIL", f"Faz 3 frontend: {label}", "bulunamadi")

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
    forced_frontend_checks = [
        ('value="provider"', "proxy-select provider secenegi (index.html)"),
        ("Alternatif sağlayıcı (yedek yol)", "provider etiketi (index.html/app.js, markasiz)"),
        ('provider: { label: "Alternatif sağlayıcı (yedek yol)" }', "PROXY_METHODS provider kaydi (app.js)"),
        ("onlyProvider", "tekil onlyProvider gonderimi (app.js)"),
        ("forceProvider", "kuyruk forceProvider gonderimi (app.js)"),
        ("payload.forceProvider = true", "kuyruk payload'ina forceProvider ekleme (app.js)"),
        ("item.proxyMethod", "kuyruk oge snapshot proxyMethod alani (app.js)"),
    ]
    forced_haystack = (js or "") + "\n" + (html or "")
    for needle, label in forced_frontend_checks:
        if js is None or html is None:
            record("FAIL", f"Zorla saglayici frontend: {label}", "dosya yok/okunamadi")
        elif needle in forced_haystack:
            record("PASS", f"Zorla saglayici frontend: {label}")
        else:
            record("FAIL", f"Zorla saglayici frontend: {label}", "bulunamadi")
    for needle, label in [
        ("onlyProvider", "README: onlyProvider"),
        ("forceProvider", "README: forceProvider"),
    ]:
        if needle in faz4_docs_haystack:
            record("PASS", f"Zorla saglayici dokuman: {label}")
        else:
            record("FAIL", f"Zorla saglayici dokuman: {label}", "bulunamadi")

    # 5h) Zoink rebrand: marka/service adi + ZOINK_FILE marker + ytindir_* anahtarlari korunur
    # (harici saglayici YOINKTOOLS_BASE_URL / yoink.tools adlari AYNEN kalir, bakilmez).
    rebrand_checks = []
    if server_src is not None:
        rebrand_checks += [
            ('"zoink-backend"', "health service zoink-backend (server.py)"),
            ("ZOINK_FILE:", "ZOINK_FILE marker (server.py)"),
            ('"Zoink/1.0"', "Server basligi Zoink/1.0 (server.py)"),
        ]
    if html is not None:
        rebrand_checks += [
            ("<title>Zoink — Video İndir</title>", "index title Zoink (index.html)"),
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
    if js is not None and '"ytindir_settings_v1"' in js and '"ytindir_history_v1"' in js:
        record("PASS", "Zoink rebrand: localStorage ytindir_* anahtarlari korunuyor (app.js)")
    else:
        record("FAIL", "Zoink rebrand: localStorage ytindir_* anahtarlari korunuyor (app.js)", "bulunamadi")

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

    # 6b) Sadelestirme (Cobalt tarzi): maskot dosyasi + hero'da gorunur buyuk baslik yok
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
        record("FAIL", "Hero: sr-only h1 + mascot img", "index.html yok/okunamadi")
    else:
        if "tek tıkla indirin" in html:
            record("FAIL", "Hero: 'tek tikla indirin' basligi kaldirildi", "baslik metni hala index.html'de")
        else:
            record("PASS", "Hero: 'tek tikla indirin' basligi kaldirildi")
        if "assets/mascot.svg" in html and '<h1 class="sr-only">Zoink — video indir</h1>' in html:
            record("PASS", "Hero: sr-only h1 + mascot img")
        else:
            record("FAIL", "Hero: sr-only h1 + mascot img", "mascot img veya sr-only h1 yok")

    # 7) Faz 2 genel kontrol: app.js'teki tum $("#...") ID referanslari index.html'de var mi?
    if js is None or html is None:
        record("FAIL", "app.js $() ID referanslari HTML'de var", "app.js/index.html yok/okunamadi")
    else:
        referenced = sorted(set(re.findall(r"""\$\(\s*["']#([A-Za-z0-9_-]+)["']\s*\)""", js)))
        html_ids = set(re.findall(r"""\bid\s*=\s*["']([^"']+)["']""", html))
        missing = [i for i in referenced if i not in html_ids]
        if missing:
            for mid in missing:
                record("FAIL", f"app.js ID referansi: #{mid}", "index.html'de yok")
        else:
            record("PASS", "app.js $() ID referanslari HTML'de karsilaniyor", f"{len(referenced)} benzersiz id")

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
