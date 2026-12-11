#!/usr/bin/env python3
"""zoink backend: stdlib http.server + yt-dlp subprocess. Port 8000."""

import ipaddress
import json
import mimetypes
import os
import queue
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

PORT = int(os.environ.get("PORT", "8000") or "8000")
STATIC_ROOT = Path(__file__).resolve().parent.parent  # youtube-indir/
ALLOWED_FORMATS = {"mp4", "mp3", "webm"}
ALLOWED_QUALITY = {"1080", "720", "480", "360"}
ALLOWED_BITRATE = {"320", "128"}


def _env_int(name, default):
    try:
        return int(float(os.environ.get(name, "") or default))
    except (TypeError, ValueError):
        return default


# Faz 1 job ayarlari (bkz. README_BACKEND.md). MAX_FILE_MB=0 sinirsiz.
# Faz 4 (herkese acik site sertlestirme): MAX_FILE_MB varsayilani 2048 (2 GB,
# public onerisi; 0 ile sinirsiz), MAX_DURATION_SECONDS varsayilani 10800
# (3 saat; 0 = sinirsiz), IP basina hiz limitleri ve TRUST_PROXY.
MAX_CONCURRENT = max(1, _env_int("MAX_CONCURRENT", 3))
MAX_QUEUE = max(0, _env_int("MAX_QUEUE", 50))
JOB_TTL_MINUTES = max(1, _env_int("JOB_TTL_MINUTES", 15))
MAX_FILE_MB = max(0, _env_int("MAX_FILE_MB", 2048))
MAX_PLAYLIST_ITEMS = max(1, _env_int("MAX_PLAYLIST_ITEMS", 50))
MAX_DURATION_SECONDS = max(0, _env_int("MAX_DURATION_SECONDS", 10800))
# 0 = sinirsiz; >0 ise dakikada o kadar istek (IP basina, kayan pencere).
RATE_LIMIT_PER_MINUTE = max(0, _env_int("RATE_LIMIT_PER_MINUTE", 10))
RATE_LIMIT_INFO_PER_MINUTE = max(0, _env_int("RATE_LIMIT_INFO_PER_MINUTE", 30))
# TRUST_PROXY=1 ise istemci IP'si X-Forwarded-For'un ilk adresinden alinir
# (nginx gibi ters vekil gerisinde); degilse soket peer adresi kullanilir.
TRUST_PROXY = (os.environ.get("TRUST_PROXY", "") or "").strip() == "1"
# Alternatif saglayici fallback'i (yalnizca YouTube video/audio yt-dlp hatasinda,
# bir kez; bkz. README_BACKEND.md "Saglayici fallback'i"). PROVIDER_FALLBACK=0
# tumuyle kapatir. Base URL tek env/sabitten gelir: kullanici girdisi host'u
# etkileyemez (SSRF) — kullanicidan gelen yalnizca `url` parametresidir.
PROVIDER_FALLBACK = (os.environ.get("PROVIDER_FALLBACK", "1") or "1").strip().lower() not in (
    "0", "false", "no", "off")
YOINKTOOLS_BASE_URL = (
    (os.environ.get("YOINKTOOLS_BASE_URL", "https://yoink.tools") or "https://yoink.tools")
    .strip().rstrip("/") or "https://yoink.tools")
PROVIDER_OPEN_TIMEOUT = 60       # ilk bayt beklemesi (sunucu merge'i dahil)
PROVIDER_TOTAL_TIMEOUT = 900     # govde indirme toplam tavani (saniye)
RATE_LIMIT_MESSAGE = "Çok fazla istek gönderdiniz, bir dakika bekleyip tekrar deneyin."
INFO_TIMEOUT = 60
FILE_MARKER = "ZOINK_FILE:"  # --print after_move ciktisini ayirmak icin onek


class RateLimiter:
    """IP basina kayan-pencere (son 60 sn) istek sayaci.

    Thread-safe; anahtar istemci IP'sidir. IP'ler yalnizca bu sayac
    icin bellekte tutulur: loglanmaz, diske/kalici depolamaya yazilmaz,
    job kayitlarina girmez. Eski kayitlar her `allow` cagrisinda kendi
    anahtari icin, `prune` ile de TTL temizleyici dongusunde toplu
    budanir; pencere disi anahtarlar silinir (bellek sizintisi yok).
    limit <= 0 ise sinirsizdir.
    """

    WINDOW_SECONDS = 60

    def __init__(self, limit_per_minute):
        self.limit = limit_per_minute
        self.lock = threading.Lock()
        self.hits = {}  # ip -> [epoch saniye, ...]

    def allow(self, key):
        """Bu anahtara izin var mi? Varsa kaydi isler ve True doner."""
        if self.limit <= 0:
            return True
        now = time.time()
        cutoff = now - self.WINDOW_SECONDS
        with self.lock:
            fresh = [t for t in self.hits.get(key, []) if t > cutoff]
            if len(fresh) >= self.limit:
                self.hits[key] = fresh
                return False
            fresh.append(now)
            self.hits[key] = fresh
            return True

    def prune(self):
        """Penceresi dolmus anahtarlari bellekten sil (TTL dongusunden cagrilir)."""
        cutoff = time.time() - self.WINDOW_SECONDS
        with self.lock:
            for key in list(self.hits):
                fresh = [t for t in self.hits[key] if t > cutoff]
                if fresh:
                    self.hits[key] = fresh
                else:
                    del self.hits[key]


# POST /api/jobs ve GET /api/info icin ayri sinirlar (Faz 4).
JOB_RATE_LIMITER = RateLimiter(RATE_LIMIT_PER_MINUTE)
INFO_RATE_LIMITER = RateLimiter(RATE_LIMIT_INFO_PER_MINUTE)


def prune_rate_limiters():
    JOB_RATE_LIMITER.prune()
    INFO_RATE_LIMITER.prune()


def _duration_limit_minutes_text():
    """MAX_DURATION_SECONDS'i dakika olarak okunabilir bicime cevir."""
    if MAX_DURATION_SECONDS % 60 == 0:
        return str(MAX_DURATION_SECONDS // 60)
    return ("%.2f" % (MAX_DURATION_SECONDS / 60)).rstrip("0").rstrip(".")


def duration_limit_message():
    # Hem dakika hem saniye yazilir: kucuk test sinirlarinda (orn. 10 sn)
    # "0.17 dakika" tek basina anlasilmaz; saniye degeri mesajda durur.
    if MAX_DURATION_SECONDS < 60:
        return (f"Video süre sınırını aşıyor "
                f"(en fazla {MAX_DURATION_SECONDS} saniye; "
                f"yaklaşık {_duration_limit_minutes_text()} dakika).")
    return (f"Video süre sınırını aşıyor "
            f"(en fazla {_duration_limit_minutes_text()} dakika; "
            f"{MAX_DURATION_SECONDS} saniye).")


def _output_indicates_duration_rejection(text):
    """yt-dlp ciktisi --match-filter / sure reddini mi gosteriyor?"""
    low = (text or "").lower()
    if "does not pass filter" in low or "doesn't pass filter" in low:
        return True
    if "match-filter" in low or "match_filter" in low:
        return True
    return "duration" in low and "skipping" in low


def _output_indicates_filesize_rejection(text):
    """yt-dlp ciktisi --max-filesize reddini mi gosteriyor?"""
    low = (text or "").lower()
    return ("larger than max-filesize" in low
            or "max-filesize" in low
            or "file is larger than" in low
            or "exceeds maximum" in low)


def yt_dlp_command():
    """yt-dlp komutunu bul, yoksa None don."""
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        return None
    return [sys.executable, "-m", "yt_dlp"]


def ffmpeg_available():
    """ffmpeg PATH'te mi? Yoksa yt-dlp bestvideo+bestaudio birleştirmesini
    sessizce atlar (rc=0 ile ayrı video-only/audio-only dosyalar bırakır)."""
    return shutil.which("ffmpeg") is not None


# Sunucu açılışında tespit (istek anında da taze kontrol yapılır).
HAS_FFMPEG = ffmpeg_available()


def has_audio_stream(file_path):
    """ffprobe varsa dosyada ses akışı var mı bak. ffprobe yoksa veya
    kontrol edilemezse True döner (bilinmiyor -> seçici + tek-dosya
    koruması yeterli kabul edilir)."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return True
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             str(file_path)],
            capture_output=True, text=True, timeout=60,
        )
    except Exception:
        return True
    if result.returncode != 0:
        return True
    return bool((result.stdout or "").strip())


def _youtube_host(raw):
    """URL'nin hostunu coz (semasiz URL'de ilk parca host kabul edilir)."""
    if not raw:
        return ""
    parsed = urlparse(raw.strip())
    host = (parsed.hostname or "").lower()
    if not host and parsed.path:
        host = (urlparse("//" + parsed.path).hostname or "").lower()
    return host


def _is_youtube_host(host):
    return host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")


def is_youtube_url(raw):
    """URL youtube.com / youtu.be hostuna ait mi?"""
    return _is_youtube_host(_youtube_host(raw))


# SSRF asgari koruması: yerel/özel adres aralıkları (literal IP/host için).
# 127.0.0.0/8, 10/8, 192.168/16, 172.16-31 (172.16.0.0/12), link-local, ::1.
_BLOCKED_NETWORKS = [
    ipaddress.ip_network(cidr)
    for cidr in (
        "127.0.0.0/8", "10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12",
        "169.254.0.0/16", "0.0.0.0/8", "::1/128", "fe80::/10",
    )
]


def _is_blocked_host(host):
    """localhost / *.local / *.localhost ve özel/yerel literal IP'ler mi?"""
    h = (host or "").strip().lower().rstrip(".")
    if not h:
        return True
    if h == "localhost" or h.endswith(".localhost") or h.endswith(".local"):
        return True
    # Tek sayı IP kodlaması (örn. 2130706433 = 127.0.0.1) de engellenir.
    if re.fullmatch(r"\d+", h):
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return any(ip.version == net.version and ip in net for net in _BLOCKED_NETWORKS)


def validate_url(raw):
    """TEK doğrulama noktası — jobs/info/legacy download hepsi bunu kullanır.

    Faz 3 çoklu site: herhangi http/https URL kabul edilir (YouTube dahil,
    yt-dlp'nin desteklediği siteler backend üzerinden işlenir).
    Reddedilenler (None döner):
    - şema yok veya http/https dışında (örn. ftp://),
    - hostname yok,
    - yerel/özel adresler: localhost, *.local, *.localhost ve literal
      127.0.0.0/8, 10.0.0.0/8, 192.168.0.0/16, 172.16.0.0/12, 169.254/16,
      ::1 (SSRF'e karşı asgari koruma; DNS çözümlemesi yapılmaz).
    Geçerliyse kırpılmış URL döner. Not: Faz 1'deki "şemasızsa https ekle"
    davranışı kaldırıldı; şema artık zorunlu (ön yüz YouTube linklerini
    zaten https:// ile normalize eder).
    """
    if not raw or not str(raw).strip():
        return None
    url = str(raw).strip()
    if any(ch.isspace() for ch in url):
        return None
    try:
        parsed = urlparse(url)
        host = parsed.hostname
    except ValueError:
        return None
    if parsed.scheme.lower() not in ("http", "https"):
        return None
    if not host:
        return None
    if _is_blocked_host(host):
        return None
    return url


def normalize(value, allowed, default, param_name):
    """Değeri allowed kümesine normalize et; uygunsuzsa ValueError fırlat."""
    if value is None or value == "":
        return default
    v = value.strip().lower()
    for suffix in ("kbps", "k", "p"):
        if v.endswith(suffix):
            v = v[: -len(suffix)]
            break
    if v not in allowed:
        raise ValueError(
            f"Geçersiz {param_name}: {value!r}. İzinliler: {', '.join(sorted(allowed))}"
        )
    return v


# -- alternatif saglayici fallback'i (yalnizca YouTube video/audio) --
# Dokumansiz uc: GET {YOINKTOOLS_BASE_URL}/api/download?url=...&format=video|audio...
# Video: format=video, quality=<q>p (yalnizca gecerli liste), codec/container
# mp4'te h264/mp4, webm'de vp9/webm (360p'de canli dogrulandi; webm yalnizca
# ffprobe ile ses dogrulamasi mumkunse denenir). Ses: format=audio,
# audioFormat=mp3, audioBitrate=128|320. Gecersiz kalite ASLA gonderilmez
# (saglayici gecersizi "best"e dusurup dev dosya indirebiliyor).

_PROVIDER_QUALITY = {"1080": "1080p", "720": "720p", "480": "480p", "360": "360p"}


def _sanitize_filename_stem(value, fallback="video"):
    """Basliktan dosya adi gondegisi: guvensiz karakterleri temizle, kirp."""
    text = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', " ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = text[:120].strip(" .")
    return text or fallback


def _youtube_id_hint(url):
    """Baslik yokken dosya adi onerisi icin video kimligini coz (yoksa '')."""
    try:
        parsed = urlparse(str(url or ""))
        vals = parse_qs(parsed.query).get("v") or []
        if vals:
            return _sanitize_filename_stem(vals[0], "")
        parts = [p for p in parsed.path.split("/") if p]
        host = (parsed.hostname or "").lower()
        if parts and (host == "youtu.be" or parts[0] in ("shorts", "embed", "live", "v")):
            cand = parts[0] if host == "youtu.be" else (parts[1] if len(parts) > 1 else "")
            return _sanitize_filename_stem(cand, "")
    except Exception:
        pass
    return ""


def _truthy_flag(value):
    """onlyProvider / forceProvider bayragi: JSON true, 1, "1"/"true"/"yes"/"on"."""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return value == 1


def _provider_error_reason(reason):
    """Zorla mod hata sebebinden saglayici markasini ayikla (marka gorunmez)."""
    text = str(reason or "bilinmeyen hata")
    return re.sub(r"yoink\.tools|yoink", "alternatif sağlayıcı", text,
                  flags=re.IGNORECASE)


def _append_provider_failure(original, reason, limit=500):
    """Ozgün yt-dlp hatasini koru + 'alternatif sağlayıcı da olmadı: <sebep>' ekle."""
    orig = (original or "İndirme başarısız oldu.").strip()
    suffix = f" alternatif sağlayıcı da olmadı: {reason}"
    if len(orig) + len(suffix) <= limit:
        return orig + suffix
    keep = max(0, limit - len(suffix))
    return (orig[:keep].rstrip() + suffix)[:limit]


def _iter_mp4_boxes(fh, start, end):
    """MP4 kutularini (tip, offset, boyut, baslik_boyu) olarak gez.

    Boyutu bozuk/sinir disinda kalan kutuda da kayit uretir ve durur;
    cagiran bunun dosya sonunu asip asmadiğini denetler."""
    offset = start
    while offset + 8 <= end:
        fh.seek(offset)
        header = fh.read(8)
        if len(header) < 8:
            break
        size32, typ_raw = struct.unpack(">I4s", header)
        typ = typ_raw.decode("latin-1")
        header_size = 8
        if size32 == 1:
            raw = fh.read(8)
            if len(raw) < 8:
                yield typ, offset, header_size, header_size
                break
            (size,) = struct.unpack(">Q", raw)
            header_size = 16
        elif size32 == 0:
            size = end - offset
        else:
            size = size32
        yield typ, offset, size, header_size
        if size < header_size:
            break
        offset += size


def _parse_mp4_trak_handlers(file_path):
    """Gercek kutu ayristirmasi: (handler_tipleri_kumesi, kutu_yapisi_saglam_mi).

    Ust seviye kutular dosyayi tam dosemeli; moov>trak>mdia>hdlr zincirindeki
    handler_type alanlari (payload: version/flags 4B + pre_defined 4B +
    handler 4B) offset'le okunur. Kismi dosya (son kutu dosyayi asiyor ya da
    dosya basi/sonu dosemiyor) saglam sayilmaz."""
    handlers = set()
    ok = True
    try:
        file_size = Path(file_path).stat().st_size
        with open(file_path, "rb") as fh:
            top = list(_iter_mp4_boxes(fh, 0, file_size))
            if not top:
                return handlers, False
            cursor = 0
            for _typ, off, size, hdr in top:
                if off != cursor or size < hdr or off + size > file_size:
                    ok = False
                cursor = off + size
            if cursor != file_size:
                ok = False
            for typ, off, size, hdr in top:
                if typ != "moov":
                    continue
                moov_end = min(off + size, file_size)
                for ttyp, toff, tsize, thdr in _iter_mp4_boxes(fh, off + hdr, moov_end):
                    if toff + tsize > moov_end or tsize < thdr:
                        ok = False
                        continue
                    if ttyp != "trak":
                        continue
                    for mtyp, moff, msize, mhdr in _iter_mp4_boxes(
                            fh, toff + thdr, min(toff + tsize, moov_end)):
                        if moff + msize > moov_end or msize < mhdr:
                            ok = False
                            continue
                        if mtyp != "mdia":
                            continue
                        for htyp, hoff, hsize, hhdr in _iter_mp4_boxes(
                                fh, moff + mhdr, min(moff + msize, moov_end)):
                            if hoff + hsize > moov_end or hsize < hhdr:
                                ok = False
                                continue
                            if htyp != "hdlr":
                                continue
                            payload = hoff + hhdr
                            if payload + 12 > hoff + hsize:
                                ok = False
                                continue
                            fh.seek(payload + 8)
                            raw = fh.read(4)
                            if len(raw) == 4:
                                handlers.add(raw.decode("latin-1"))
    except (OSError, struct.error, ValueError):
        return handlers, False
    return handlers, ok


def mp4_trak_handlers(file_path):
    """MP4 dosyasindaki trak handler tipleri (orn. {'vide', 'soun'})."""
    handlers, _ok = _parse_mp4_trak_handlers(file_path)
    return handlers


def _mp3_id3_or_frame_sync(file_path):
    """MP3 mu? ID3 basligini atlayip ardindan MPEG frame senkronu ara.

    Ilk baytlarda senkron (0xFF + 0xE0 maskesi, rezerve olmayan
    version/layer bitleri) yoksa False. Kirpilmis/bos dosya gectirilemez."""
    try:
        file_size = Path(file_path).stat().st_size
        if file_size < 4:
            return False
        with open(file_path, "rb") as fh:
            head = fh.read(10)
            offset = 0
            if len(head) == 10 and head[:3] == b"ID3":
                tag_size = ((head[6] & 0x7F) << 21) | ((head[7] & 0x7F) << 14) \
                    | ((head[8] & 0x7F) << 7) | (head[9] & 0x7F)
                offset = 10 + tag_size
                if head[5] & 0x10:
                    offset += 10
            if offset >= file_size:
                return False
            fh.seek(offset)
            chunk = fh.read(1024)
            for i in range(len(chunk) - 1):
                b0, b1 = chunk[i], chunk[i + 1]
                if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
                    continue
                if ((b1 >> 3) & 0x03) == 0x01:   # rezerve surum: frame degil
                    continue
                if ((b1 >> 1) & 0x03) == 0x00:   # rezerve layer
                    continue
                return True
    except OSError:
        return False
    return False


def _ffprobe_has_audio_stream_strict(file_path):
    """ffprobe ile ses akisi VARLIGI (katı). ffprobe yok/hata -> False
    (mevcut has_audio_stream'in 'bilinmiyor -> True' davranisi burda yok)."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return False
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             str(file_path)],
            capture_output=True, text=True, timeout=60,
        )
    except Exception:
        return False
    return result.returncode == 0 and bool((result.stdout or "").strip())


def validate_alternative_file(file_path, kind, fmt):
    """Alternatif saglayici dosyasini 'ready' olmadan ONCE dogrula.

    Donus: (gecti, sebep). Gecemeyen dosya kullaniciya ASLA gitmez:
    - mp4 video: moov trak handler'larinda hem 'vide' hem 'soun' + saglam kutular
    - webm video: ffprobe ile ses akisi (ffprobe yoksa bu dal gecemez)
    - mp3 ses: ID3/frame-sync; ses mp4/m4a ise moov'da 'soun' traki
    """
    path = Path(file_path)
    try:
        if path.stat().st_size <= 0:
            return False, "dosya boş"
    except OSError:
        return False, "dosya yok"
    ext = path.suffix.lower()
    if kind == "audio":
        if ext in (".m4a", ".mp4"):
            handlers, ok = _parse_mp4_trak_handlers(path)
            if ok and "soun" in handlers:
                return True, ""
            return False, "ses izi (soun) doğrulanamadı"
        if _mp3_id3_or_frame_sync(path):
            return True, ""
        return False, "ses başlığı (ID3/frame senkronu) doğrulanamadı"
    if kind == "video":
        if fmt == "webm" or ext == ".webm":
            if _ffprobe_has_audio_stream_strict(path):
                return True, ""
            return False, "ses akışı doğrulanamadı"
        handlers, ok = _parse_mp4_trak_handlers(path)
        if ok and {"vide", "soun"} <= handlers:
            return True, ""
        return False, "hem görüntü hem ses izi doğrulanamadı"
    return False, "desteklenmeyen iş türü"


def download_via_alternative_provider(url, kind, fmt, quality, bitrate, dest_path,
                                      title=None, progress_cb=None, cancelled_cb=None):
    """Alternatif saglayicidan dosyayi dest_path'e indir + dogrula.

    Donus: (basarili, sebep). Basarisizlikta dest_path silinir. progress_cb,
    govde parca parca inerken yuzdeyle (bilinmiyorsa None) cagrilir."""
    dest = Path(dest_path)

    def fail(reason):
        try:
            dest.unlink()
        except OSError:
            pass
        return False, reason

    def notify(pct):
        if progress_cb is None:
            return
        try:
            progress_cb(pct)
        except Exception:
            pass

    def is_cancelled():
        if cancelled_cb is None:
            return False
        try:
            return bool(cancelled_cb())
        except Exception:
            return False

    if not PROVIDER_FALLBACK:
        return False, "alternatif sağlayıcı kapalı"
    if kind not in ("video", "audio"):
        return False, "yalnızca video/ses işlerinde denenir"
    if not is_youtube_url(url):
        return False, "yalnızca YouTube bağlantılarında denenir"
    params = {
        "url": url, "format": kind,
        "filename": _sanitize_filename_stem(
            title, "ses" if kind == "audio" else "video"),
    }
    expected_ctypes = set()
    if kind == "video":
        q = str(quality or "").strip().lower().rstrip("p")
        if q not in _PROVIDER_QUALITY:
            # Gecersiz deger ASLA gonderilmez (saglayici "best"e dusurur).
            return False, f"geçersiz kalite değeri gönderilmedi: {quality!r}"
        params["quality"] = _PROVIDER_QUALITY[q]
        if fmt == "mp4":
            params.update({"codec": "h264", "container": "mp4"})
            expected_ctypes = {"video/mp4"}
        elif fmt == "webm":
            # 360p vp9/webm canlida dogrulandi; ancak ses dogrulamasi icin
            # ffprobe sart (yoksa sessiz riski alinmaz, dal atlanir).
            if not shutil.which("ffprobe"):
                return False, "webm için ses doğrulaması yapılamadığından bu dal atlandı"
            params.update({"codec": "vp9", "container": "webm"})
            expected_ctypes = {"video/webm"}
        else:
            return False, "desteklenmeyen video formatı"
    else:
        br = str(bitrate or "").strip().lower()
        for suffix in ("kbps", "k"):
            if br.endswith(suffix):
                br = br[: -len(suffix)]
                break
        if br not in ("128", "320"):
            return False, f"geçersiz ses bitrate değeri gönderilmedi: {bitrate!r}"
        params.update({"audioFormat": "mp3", "audioBitrate": br})
        expected_ctypes = {"audio/mpeg", "audio/mp3"}

    full_url = f"{YOINKTOOLS_BASE_URL}/api/download?{urlencode(params)}"
    request = urllib.request.Request(
        full_url,
        headers={"User-Agent": "Mozilla/5.0",
                 "Accept": "video/*, audio/*, application/octet-stream"},
    )
    limit_bytes = MAX_FILE_MB * 1024 * 1024 if MAX_FILE_MB > 0 else None
    deadline = time.monotonic() + PROVIDER_TOTAL_TIMEOUT
    written = 0
    failure = None
    try:
        with urllib.request.urlopen(request, timeout=PROVIDER_OPEN_TIMEOUT) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            if status not in (200, 206):
                return fail(f"HTTP {status}")
            ctype = resp.headers.get_content_type().lower() if resp.headers else ""
            if ctype not in expected_ctypes:
                return fail(f"beklenmeyen içerik türü: {ctype or 'yok'}")
            expected_total = None
            crange = resp.headers.get("Content-Range") or ""
            if "/" in crange:
                tail = crange.rsplit("/", 1)[-1].strip()
                if tail.isdigit():
                    expected_total = int(tail)
            if expected_total is None:
                clen = (resp.headers.get("Content-Length") or "").strip()
                if clen.isdigit():
                    expected_total = int(clen)
            if limit_bytes and expected_total is not None and expected_total > limit_bytes:
                # Govde HIC indirilmez; sinir asimi asikar.
                return fail(f"dosya boyutu sınırını aşıyor (en fazla {MAX_FILE_MB} MB)")
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                return fail(clean_error(str(exc))[:200] or "hedef klasör oluşturulamadı")
            notify(0.0 if expected_total else None)
            with dest.open("wb") as out:
                while True:
                    if is_cancelled():
                        failure = "iptal edildi"
                        break
                    if time.monotonic() > deadline:
                        failure = "zaman aşımı"
                        break
                    chunk = resp.read(1024 * 64)
                    if not chunk:
                        break
                    out.write(chunk)
                    written += len(chunk)
                    if limit_bytes and written > limit_bytes:
                        failure = f"dosya boyutu sınırını aşıyor (en fazla {MAX_FILE_MB} MB)"
                        break
                    if expected_total:
                        notify(min(100.0, written * 100.0 / expected_total))
            if failure is None and written == 0:
                failure = "boş yanıt"
            elif failure is None and expected_total is not None \
                    and written != expected_total:
                failure = f"dosya eksik indi ({written}/{expected_total} bayt)"
    except urllib.error.HTTPError as exc:
        snippet = ""
        try:
            snippet = re.sub(r"\s+", " ", exc.read(2048).decode("utf-8", "replace")).strip()
        except Exception:
            snippet = ""
        reason = f"HTTP {exc.code}" + (f": {snippet[:200]}" if snippet else "")
        return fail(reason[:250])
    except urllib.error.URLError as exc:
        return fail((clean_error(str(getattr(exc, "reason", exc))) or "bağlantı hatası")[:200])
    except Exception as exc:  # socket zaman asimi, IncompleteRead, yazma hatasi...
        return fail((clean_error(str(exc)) or exc.__class__.__name__)[:200])
    if failure is not None:
        return fail(failure)
    ok, reason = validate_alternative_file(dest, kind, fmt)
    if not ok:
        return fail(reason)
    return True, ""


# -- job arguman uretimi (kind -> args ayrimi; Faz 3'te subtitle/thumbnail buraya) --

def build_video_args(fmt, quality, has_ffmpeg):
    """Video format zinciri: MEVCUT sessiz-video duzeltmesiyle ayni.
    ffmpeg varsa bestvideo+bestaudio -> muxed best[acodec!=none]; yoksa yalnizca
    acodec'li dallar. Cıplak bestvideo son care YOK."""
    if fmt == "webm":
        if has_ffmpeg:
            return [
                "-f",
                f"bestvideo[height<={quality}][ext=webm]+bestaudio[ext=webm]"
                f"/bestvideo[height<={quality}]+bestaudio"
                f"/best[height<={quality}][ext=webm][acodec!=none]"
                f"/best[height<={quality}][acodec!=none]",
                "--merge-output-format", "webm",
            ]
        return [
            "-f",
            f"best[height<={quality}][ext=webm][acodec!=none]"
            f"/best[height<={quality}][acodec!=none]",
        ]
    # mp4
    if has_ffmpeg:
        return [
            "-f",
            f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]"
            f"/bestvideo[height<={quality}]+bestaudio"
            f"/best[height<={quality}][ext=mp4][acodec!=none]"
            f"/best[height<={quality}][acodec!=none]",
            "--merge-output-format", "mp4",
        ]
    return [
        "-f",
        f"best[height<={quality}][ext=mp4][acodec!=none]"
        f"/best[height<={quality}][acodec!=none]",
    ]


def build_audio_args(bitrate):
    """Mevcut mp3 cikarim yolu."""
    return ["-x", "--audio-format", "mp3", "--audio-quality", bitrate + "K"]


DEFAULT_SUBTITLE_LANG = "tr.*,en.*"
_SUBTITLE_LANG_RE = re.compile(r"[A-Za-z0-9_.\-*,]+")


def normalize_subtitle_lang(value):
    """subtitleLang gövde alanını doğrula; yoksa varsayılan tr.*,en.* döner."""
    if value is None or str(value).strip() == "":
        return DEFAULT_SUBTITLE_LANG
    v = str(value).strip()
    if len(v) > 120 or not _SUBTITLE_LANG_RE.fullmatch(v):
        raise ValueError(
            "Geçersiz subtitleLang: yalnızca harf/rakam, '.', '*', '-', '_' "
            "ve ',' içeren bir dil deseni gönderin (örn. 'tr.*,en.*', 'en.*')."
        )
    return v


def build_subtitle_args(subtitle_lang):
    """Faz 3 altyazı işi: --skip-download + subs/auto-subs -> srt'ye çevir.

    --sub-format srt/best ayrıca verilir: doğrudan .srt sunulabiliyorsa
    yt-dlp onu indirir ve --convert-subs srt, ffmpeg olmadan da
    'zaten istenen formatta' deyip geçer (canlı testte doğrulandı). Doğrudan
    srt yoksa (.vtt) convertor ffmpeg ister; ffmpeg yoksa iş katmanındaki
    VTT->SRT yedeği devreye girer.
    """
    lang = normalize_subtitle_lang(subtitle_lang)
    return [
        "--skip-download", "--write-subs", "--write-auto-subs",
        "--sub-langs", lang, "--sub-format", "srt/best",
        "--convert-subs", "srt",
    ]


def build_thumbnail_args():
    """Faz 3 kapak işi: --skip-download + thumbnail -> jpg'ye çevir.

    Dönüşüm ffmpeg isterse ve ortamda yoksa yt-dlp orijinal görseli
    (örn. .webp) bırakıp hata verir; iş katmanı o dosyayı kabul eder.
    """
    return ["--skip-download", "--write-thumbnail", "--convert-thumbnails", "jpg"]


def build_job_args(cmd_base, kind, fmt, quality, bitrate, url, tmpdir, has_ffmpeg,
                   subtitle_lang=None):
    """Job icin tam yt-dlp argumanlarini kur (video/audio/subtitle/thumbnail)."""
    if kind not in ("video", "audio", "subtitle", "thumbnail"):
        raise ValueError(
            f"Geçersiz kind: {kind!r}. İzinliler: video, audio, subtitle, thumbnail")
    outtmpl = os.path.join(tmpdir, "%(title)s.%(ext)s")
    args = cmd_base + [
        "--no-playlist", "--restrict-filenames", "--newline",
        "-o", outtmpl,
        # Final dosyayi glob tahminiyle degil, after_move filepath ile yakala.
        # --print tek basina yt-dlp'yi sessize alir (progress bastirilir);
        # --no-quiet bilgi/progress satirlarini geri acar.
        "--print", f"after_move:{FILE_MARKER}%(filepath)s",
        "--no-quiet",
    ]
    if MAX_FILE_MB > 0:
        args += ["--max-filesize", f"{MAX_FILE_MB}M"]
    # Faz 4: sure siniri yalnizca video/audio joblarinda (subtitle/thumbnail
    # islerinde uygulanmaz). MAX_DURATION_SECONDS=0 sinirsiz demektir.
    if kind in ("video", "audio") and MAX_DURATION_SECONDS > 0:
        args += ["--match-filter", f"duration <= {MAX_DURATION_SECONDS}"]
    if kind == "audio":
        args += build_audio_args(bitrate)
    elif kind == "subtitle":
        args += build_subtitle_args(subtitle_lang)
    elif kind == "thumbnail":
        args += build_thumbnail_args()
    else:
        args += build_video_args(fmt, quality, has_ffmpeg)
    args.append(url)
    return args


_ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
_DOWNLOAD_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%(?:.*?at\s+(\S+))?(?:.*?ETA\s+(\S+))?")
_PROCESSING_HINTS = (
    "[Merger]", "[ExtractAudio]", "[MoveFiles]", "ffmpeg",
    "Merging", "Extracting", "Deleting original file", "Moving file",
)


def clean_error(text, limit=500):
    """stderr/stdout ozeti: ANSI temizle, ERROR satirlarini (yoksa son satirlari)
    al, ~500 kr ile sinirla."""
    lines = []
    for line in _ANSI_RE.sub("", text or "").splitlines():
        line = line.strip()
        if line:
            lines.append(line)
    err_lines = [ln for ln in lines if ln.startswith("ERROR")]
    picked = err_lines[-3:] if err_lines else lines[-5:]
    detail = re.sub(r"\s+", " ", " ".join(picked)).strip()
    if len(detail) > limit:
        detail = detail[-limit:]
        idx = detail.find(" ")
        if idx > 0:
            detail = detail[idx + 1:]
    return detail


_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".bmp"}
_SUBTITLE_EXTS = {".srt", ".vtt", ".ass", ".lrc", ".ttml"}


def _vtt_timestamp_to_srt(ts):
    """00:01:23.456 veya 01:23.456 -> 00:01:23,456 (konum bilgisi atılır)."""
    ts = ts.strip().split()[0] if ts.split() else ts.strip()
    m = re.match(r"(?:(\d+):)?(\d{1,2}):(\d{2})\.(\d{1,3})", ts)
    if not m:
        return None
    hours = int(m.group(1) or 0)
    return f"{hours:02d}:{int(m.group(2)):02d}:{int(m.group(3)):02d},{m.group(4).ljust(3, '0')}"


def vtt_text_to_srt(text):
    """Basit VTT->SRT dönüşümü (ffmpeg yokken yedek yol). Cue'lar korunur,
    HTML etiketleri (örn. <c>) atılır. Cue yoksa boş metin döner."""
    blocks = []
    lines = (text or "").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "-->" not in line:
            i += 1
            continue
        start_raw, _, rest = line.partition("-->")
        start = _vtt_timestamp_to_srt(start_raw)
        end = _vtt_timestamp_to_srt(rest)
        i += 1
        payload = []
        while i < len(lines) and lines[i].strip():
            payload.append(lines[i])
            i += 1
        if not start or not end:
            continue
        clean_payload = re.sub(r"<[^>]+>", "", "\n".join(payload)).strip()
        if clean_payload:
            blocks.append((start, end, clean_payload))
    return "".join(
        f"{n}\n{start} --> {end}\n{payload}\n\n"
        for n, (start, end, payload) in enumerate(blocks, 1)
    )


def _convert_vtt_file_to_srt(vtt_path):
    """Passtaki .vtt'yi aynı isimle .srt'ye çevirir; başarısızsa None."""
    try:
        text = Path(vtt_path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    srt_text = vtt_text_to_srt(text)
    if not srt_text.strip():
        return None
    out = Path(vtt_path).with_suffix(".srt")
    try:
        out.write_text(srt_text, encoding="utf-8")
    except OSError:
        return None
    return out


def _pick_final_media_file(kind, tmpdir, captured, subtitle_lang):
    """subtitle/thumbnail işlerinde final dosyayı bul.

    Canlı test: --skip-download işlerinde yt-dlp `after_move` çıktısını
    BASMAZLAR (ana dosya taşınmıyor), bu yüzden marker birincil yol olarak
    korunup tutmazsa tmpdir'deki adaylardan seçim yapılır:
    - thumbnail: jpg>png>webp önceliği (ffmpeg yokken orijinal görsel kabul).
    - subtitle: istenen dilin tam eşleşmesi önce, sonra .srt>.vtt; seçilen
      .vtt ise dahili VTT->SRT yedeğiyle .srt üretilir.
    """
    root = Path(tmpdir) if tmpdir else None
    wanted_exts = _IMAGE_EXTS if kind == "thumbnail" else _SUBTITLE_EXTS
    if captured:
        cand = Path(captured)
        try:
            if cand.is_file() and cand.stat().st_size > 0 \
                    and cand.suffix.lower() in wanted_exts:
                return cand
        except OSError:
            pass
    if root is None or not root.is_dir():
        return None
    files = []
    for p in root.iterdir():
        try:
            if p.is_file() and p.stat().st_size > 0 \
                    and not p.name.endswith((".part", ".ytdl")):
                files.append(p)
        except OSError:
            continue
    if kind == "thumbnail":
        imgs = [p for p in files if p.suffix.lower() in _IMAGE_EXTS]
        if not imgs:
            return None
        pref = {".jpg": 0, ".jpeg": 1, ".png": 2, ".webp": 3, ".avif": 4, ".gif": 5, ".bmp": 6}
        return sorted(imgs, key=lambda p: (pref.get(p.suffix.lower(), 9),
                                           -p.stat().st_size))[0]
    subs = [p for p in files if p.suffix.lower() in _SUBTITLE_EXTS]
    if not subs:
        return None
    bases = [t.strip().split(".")[0].lower()
             for t in (subtitle_lang or DEFAULT_SUBTITLE_LANG).split(",") if t.strip()]

    def _score(p):
        parts = p.stem.rsplit(".", 1)
        lang = parts[-1].lower() if len(parts) > 1 else ""
        if lang in bases:
            rank = 0
        elif any(lang.startswith(b + "-") for b in bases):
            rank = 1
        else:
            rank = 2
        ext_rank = {".srt": 0, ".vtt": 1, ".ass": 2, ".lrc": 3}.get(p.suffix.lower(), 4)
        return (rank, ext_rank, len(p.name))

    best = sorted(subs, key=_score)[0]
    if best.suffix.lower() == ".vtt":
        converted = _convert_vtt_file_to_srt(best)
        if converted is not None and converted.is_file() \
                and converted.stat().st_size > 0:
            return converted
    return best


def _relevant_output_line(lines, kind):
    """yt-dlp çıktısından ilgili (altyazı/kapak) satırı bul; yoksa genel özet.
    Önce güçlü işaretler (no subtitles / requested languages / ERROR),
    sonra genel anahtarlar; böylece '[SubtitlesConvertor] Converting...' gibi
    yanıltıcı ara satırlar gerçek uyarının önüne geçmez."""
    if kind == "subtitle":
        strong = ("no subtitles", "requested languages", "there are no", "altyazı", "error")
        keys = ("subtitle", "caption")
    else:
        strong = ("error", "kapak")
        keys = ("thumbnail", "image")
    cleaned = [_ANSI_RE.sub("", ln).strip() for ln in (lines or [])]
    for wanted in (strong, keys):
        for clean in reversed(cleaned):
            if clean and any(k in clean.lower() for k in wanted):
                return clean
    return clean_error("\n".join(lines or []))


class QueueFull(Exception):
    pass


_PUBLIC_FIELDS = (
    "id", "status", "progress", "speed", "eta", "title",
    "filename", "error", "kind", "url", "createdAt",
)


class JobManager:
    """FIFO kuyruk + MAX_CONCURRENT isci thread + TTL temizleyici (stdlib)."""

    def __init__(self):
        self.jobs = {}
        self.lock = threading.RLock()
        self.queue = queue.Queue()
        self._started = False

    # -- genel --
    def start_background(self):
        with self.lock:
            if self._started:
                return
            self._started = True
        for _ in range(MAX_CONCURRENT):
            threading.Thread(target=self._worker_loop, daemon=True).start()
        threading.Thread(target=self._cleaner_loop, daemon=True).start()

    @staticmethod
    def _public(job):
        return {k: job.get(k) for k in _PUBLIC_FIELDS}

    def get(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            return dict(job) if job else None

    def _update(self, job_id, **fields):
        with self.lock:
            job = self.jobs.get(job_id)
            if job:
                job.update(fields)

    # -- olusturma / iptal --
    def create(self, kind, fmt, quality, bitrate, url, subtitle_lang=None,
               force_provider=False):
        self.start_background()
        with self.lock:
            queued = sum(1 for j in self.jobs.values() if j["status"] == "queued")
            if queued >= MAX_QUEUE:
                raise QueueFull("Kuyruk dolu, lütfen daha sonra tekrar deneyin.")
            job_id = uuid.uuid4().hex
            now_epoch = time.time()
            job = {
                "id": job_id, "status": "queued", "progress": None,
                "speed": None, "eta": None, "title": None, "filename": None,
                "error": None, "kind": kind, "url": url,
                "createdAt": datetime.fromtimestamp(now_epoch, timezone.utc).isoformat(),
                "_format": fmt, "_quality": quality, "_bitrate": bitrate,
                "_subtitleLang": subtitle_lang or DEFAULT_SUBTITLE_LANG,
                "_forceProvider": bool(force_provider),
                "_proc": None, "_tmpdir": None, "_filepath": None,
                "_cancelled": False, "_created_epoch": now_epoch,
            }
            self.jobs[job_id] = job
            self.queue.put(job_id)
            return self._public(job)

    def cancel(self, job_id):
        """Isi cancelled yap, calisan sureci terminate/kill et, dosyalari sil."""
        proc = tmpdir = None
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return False
            job["_cancelled"] = True
            job["status"] = "cancelled"
            proc, tmpdir = job.get("_proc"), job.get("_tmpdir")
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
        with self.lock:
            job = self.jobs.get(job_id)
            if job:
                job["_tmpdir"] = None
                job["_filepath"] = None
        return True

    def _cleanup_tmpdir(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            tmpdir = job.get("_tmpdir") if job else None
            if job:
                job["_tmpdir"] = job["_filepath"] = None
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)

    # -- isci --
    def _worker_loop(self):
        while True:
            job_id = self.queue.get()
            try:
                self._run_job(job_id)
            except Exception as exc:  # isci olmesin
                with self.lock:
                    job = self.jobs.get(job_id)
                    cancelled = bool(job and job.get("_cancelled"))
                if not cancelled:
                    self._update(job_id, status="error", error=clean_error(str(exc)))
            finally:
                self.queue.task_done()

    def _try_alternative_provider(self, job_id, kind, fmt, quality, bitrate,
                                  url, tmpdir, original_detail):
        """Video/audio job'unda yt-dlp yolu basarisiz oldugunda BIR KEZ
        alternatif saglayiciyi dene. Sonucu (ready/error) kendisi yazar;
        cagiran hemen return eder. Kosullar: PROVIDER_FALLBACK acik,
        kind video/audio, URL yalnizca YouTube. Sure/boyut siniri reddi
        meseleleri cagiran tarafta elenir (limitler fallback'le asilamaz);
        kapali/kosul disi ise ozgun hata aynen yazilir."""
        if (not PROVIDER_FALLBACK or kind not in ("video", "audio")
                or not is_youtube_url(url)):
            self._update(job_id, status="error", error=original_detail)
            self._cleanup_tmpdir(job_id)
            return False
        with self.lock:
            cur = self.jobs.get(job_id)
            if cur and (cur.get("_cancelled") or cur["status"] == "cancelled"):
                self._cleanup_tmpdir(job_id)
                return False
            title = cur.get("title") if cur else None
        ext = ".mp3" if kind == "audio" else (".webm" if fmt == "webm" else ".mp4")
        stem = _sanitize_filename_stem(
            title or _youtube_id_hint(url),
            "ses" if kind == "audio" else "video")
        dest = Path(tmpdir) / f"{stem}{ext}"
        counter = 2
        while dest.exists():
            dest = Path(tmpdir) / f"{stem}-{counter}{ext}"
            counter += 1

        def progress_cb(pct):
            if pct is None:
                self._update(job_id, status="downloading")
            else:
                self._update(job_id, status="downloading", progress=pct,
                             speed=None, eta=None)

        def cancelled_cb():
            with self.lock:
                job = self.jobs.get(job_id)
                return bool(job and (job.get("_cancelled")
                                     or job["status"] == "cancelled"))

        # Ilk bayt oncesi sunucu birlestirme bekler: durum processing.
        self._update(job_id, status="processing", progress=None,
                     speed=None, eta=None, error=None)
        ok, reason = download_via_alternative_provider(
            url, kind, fmt, quality, bitrate, dest,
            title=title or stem, progress_cb=progress_cb,
            cancelled_cb=cancelled_cb)
        if cancelled_cb():
            self._cleanup_tmpdir(job_id)
            return False
        if ok and dest.is_file():
            for p in list(Path(tmpdir).iterdir()):
                if p.is_file() and p.resolve() != dest.resolve():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            with self.lock:
                cur = self.jobs.get(job_id)
                final_title = (cur.get("title") if cur else None) or dest.stem
                if cur:
                    cur.update(status="ready", progress=100.0, speed=None,
                               eta=None, title=final_title,
                               filename=dest.name, error=None,
                               _filepath=str(dest))
            return True
        combined = _append_provider_failure(
            original_detail, reason or "bilinmeyen hata")
        self._update(job_id, status="error", error=combined)
        self._cleanup_tmpdir(job_id)
        return False

    def _run_job(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if not job or job.get("_cancelled") or job["status"] == "cancelled":
                return
            kind, url = job["kind"], job["url"]
            fmt, quality, bitrate = job["_format"], job["_quality"], job["_bitrate"]
            subtitle_lang = job.get("_subtitleLang") or DEFAULT_SUBTITLE_LANG
            force_provider = bool(job.get("_forceProvider"))
        if force_provider:
            # Zorla saglayici modu: yt-dlp subprocess'i HIC calistirilmaz;
            # dogrudan mevcut saglayici helper'i (processing -> ready/error,
            # progress guncellemeleri ayni helper'dan). Oluşturma ucunda da
            # dogrulanir; burasi savunma katmanidir. Sure bilgisi saglayicida
            # yok: boyut + timeout sinirlari helper icinde denetlenir
            # (bkz. README_BACKEND "Zorla saglayici modu").
            if kind not in ("video", "audio"):
                self._update(job_id, status="error", error=(
                    "Alternatif sağlayıcı zorla modu yalnızca video/ses "
                    "işlerinde çalışır; altyazı/kapak için bu modu kullanmayın."))
                return
            if not PROVIDER_FALLBACK:
                self._update(job_id, status="error", error=(
                    "Alternatif sağlayıcı kapalı (PROVIDER_FALLBACK=0); "
                    "zorla sağlayıcı modu kullanılamaz."))
                return
            if not is_youtube_url(url):
                self._update(job_id, status="error", error=(
                    "alternatif sağlayıcı yalnızca YouTube bağlantılarında çalışır"))
                return
            tmpdir = tempfile.mkdtemp(prefix=f"zoink-job-{job_id[:8]}-")
            self._update(job_id, status="processing", _tmpdir=tmpdir, error=None)
            self._try_alternative_provider(
                job_id, kind, fmt, quality, bitrate, url, tmpdir,
                "Seçili alternatif sağlayıcı yolu ile indirme başarısız oldu.")
            return

        cmd_base = yt_dlp_command()
        if not cmd_base:
            self._update(job_id, status="error",
                         error="yt-dlp kurulu değil: pip install yt-dlp")
            return
        has_ffmpeg = HAS_FFMPEG or ffmpeg_available()
        tmpdir = tempfile.mkdtemp(prefix=f"zoink-job-{job_id[:8]}-")
        self._update(job_id, status="downloading", _tmpdir=tmpdir)
        try:
            args = build_job_args(cmd_base, kind, fmt, quality, bitrate,
                                  url, tmpdir, has_ffmpeg, subtitle_lang)
        except ValueError as exc:
            self._update(job_id, status="error", error=str(exc))
            self._cleanup_tmpdir(job_id)
            return

        proc = subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
        )
        with self.lock:
            cur = self.jobs.get(job_id)
            if cur:
                cur["_proc"] = proc
                cancelled = cur.get("_cancelled")
            else:
                cancelled = True
        if cancelled:  # Popen ile _proc kaydi arasinda iptal geldiyse
            try:
                proc.terminate()
            except Exception:
                pass
            self._cleanup_tmpdir(job_id)
            return

        captured = None
        last_lines = []
        progress = None
        try:
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                if line.strip():
                    last_lines.append(line)
                    del last_lines[:-30]
                if line.startswith(FILE_MARKER):
                    captured = line[len(FILE_MARKER):].strip()
                    continue
                if "Destination:" in line:
                    dest = line.rsplit("Destination:", 1)[-1].strip()
                    if dest:
                        self._update(job_id, title=Path(dest).stem)
                m = _DOWNLOAD_RE.search(line)
                if m:
                    progress = float(m.group(1))
                    self._update(job_id, status="downloading", progress=progress,
                                 speed=m.group(2), eta=m.group(3))
                    continue
                if any(h in line for h in _PROCESSING_HINTS) or progress == 100.0:
                    self._update(job_id, status="processing")
        except Exception:
            pass
        rc = proc.wait()
        self._update(job_id, _proc=None)

        with self.lock:
            cur = self.jobs.get(job_id)
            cancelled = bool(cur and (cur.get("_cancelled") or cur["status"] == "cancelled"))
        if cancelled:
            self._cleanup_tmpdir(job_id)
            return
        final = None
        if kind in ("subtitle", "thumbnail"):
            # Faz 3: --skip-download islerinde after_move basilmaz (canli test);
            # marker tutarsa o, tutmazsa tmpdir'deki adaylardan secim yapilir.
            # rc!=0 olsa bile kullanilabilir final varsa kabul edilir: ozellikle
            # thumbnail'de ffmpeg yoksa donusum hata verir ama orijinal gorsel
            # (orn. webp) hazirdir ("sessizce hata verme, dosyayi hazir isaretle").
            # Altyazida da bir varyant 429 verse bile inmis .srt/.vtt kabul edilir.
            final = _pick_final_media_file(kind, tmpdir, captured, subtitle_lang)
            if final is None:
                relevant = _relevant_output_line(last_lines, kind)
                if kind == "subtitle":
                    msg = f"altyazı bulunamadı (istenen diller: {subtitle_lang})"
                    if relevant:
                        msg += f": {relevant}"
                else:
                    msg = "Kapak görseli bulunamadı"
                    if relevant:
                        msg += f": {relevant}"
                self._update(job_id, status="error", error=msg[:500])
                self._cleanup_tmpdir(job_id)
                return
        elif rc != 0:
            joined = "\n".join(last_lines)
            fallback_excluded = False  # sure/boyut reddi: fallback limitleri asamaz
            if (kind in ("video", "audio") and MAX_DURATION_SECONDS > 0
                    and _output_indicates_duration_rejection(joined)):
                fallback_excluded = True
                # Faz 4: sure siniri asimi anlasilir Turkce mesajla raporlanir
                # (yt-dlp'nin Ingilizce "does not pass filter" satiri yerine gecmez);
                # kisa teknik ozet parantez icinde korunur.
                detail = duration_limit_message()
                clean = clean_error(joined)
                if clean:
                    detail += f" ({clean})"
                detail = detail[-500:] if len(detail) > 500 else detail
            elif MAX_FILE_MB > 0 and _output_indicates_filesize_rejection(joined):
                fallback_excluded = True
                detail = (f"Dosya boyutu sınırını aşıyor (en fazla {MAX_FILE_MB} MB).")
                clean = clean_error(joined)
                if clean:
                    detail += f" ({clean})"
                detail = detail[-500:] if len(detail) > 500 else detail
            else:
                detail = clean_error(joined) or "yt-dlp indirme başarısız oldu."
                if kind == "video" and not has_ffmpeg:
                    detail += (" (ffmpeg kurulu değil: yalnızca sesli birleşik/muxed "
                               "format istenebilir; birleştirme için ffmpeg kurun)")
                    detail = detail[-500:] if len(detail) > 500 else detail
            if not fallback_excluded:
                # rc!=0 (video/audio): bir kez alternatif saglayici dene.
                # Basarisizsa ozgun hata korunur + sebep eklenir (helper yazar).
                self._try_alternative_provider(
                    job_id, kind, fmt, quality, bitrate, url, tmpdir, detail)
                return
            self._update(job_id, status="error", error=detail)
            self._cleanup_tmpdir(job_id)
            return

        if kind not in ("subtitle", "thumbnail"):
            # rc=0: final dosyayi yakala. Marker birincil yol; yakalanamazsa yalnizca
            # tek dosya kaldiysa kabul et, birden cok ara dosya (= sessiz video riski)
            # varsa HATA ver, hicbir ara dosyayi gonderme.
            final = Path(captured) if captured else None
            if final is None or not final.is_file():
                files = []
                if Path(tmpdir).is_dir():
                    files = [p for p in Path(tmpdir).iterdir()
                             if p.is_file() and not p.name.endswith((".part", ".ytdl"))]
                if len(files) == 1:
                    final = files[0]
                elif len(files) > 1:
                    names = ", ".join(sorted(p.name for p in files))
                    detail = (
                        "Ses ve görüntü birleştirilemedi; birden çok ara dosya kaldı "
                        f"ve final dosya belirlenemedi, sessiz dosya gönderilmedi. Dosyalar: {names}")
                    # Job'da final dogrulamasi hatasi da fallback tetikler;
                    # sessiz ara dosya ASLA gonderilmez, yalnizca dogrulanmis
                    # alternatif dosya ready olabilir (legacy'de bu dal yoktur).
                    self._try_alternative_provider(
                        job_id, kind, fmt, quality, bitrate, url, tmpdir, detail)
                    return
                else:
                    joined = "\n".join(last_lines)
                    if (kind in ("video", "audio") and MAX_DURATION_SECONDS > 0
                            and _output_indicates_duration_rejection(joined)):
                        self._update(job_id, status="error",
                                     error=duration_limit_message())
                        self._cleanup_tmpdir(job_id)
                        return
                    if MAX_FILE_MB > 0 and _output_indicates_filesize_rejection(joined):
                        self._update(job_id, status="error", error=(
                            f"Dosya boyutu sınırını aşıyor (en fazla {MAX_FILE_MB} MB)."))
                        self._cleanup_tmpdir(job_id)
                        return
                    self._try_alternative_provider(
                        job_id, kind, fmt, quality, bitrate, url, tmpdir,
                        "İndirilen final dosya bulunamadı (filepath yakalanamadı).")
                    return
        # Final disi ara dosyalari (örn. .f396/.f140) temizle, finali sakla.
        for p in list(Path(tmpdir).iterdir()):
            if p.is_file() and p.resolve() != final.resolve():
                try:
                    p.unlink()
                except OSError:
                    pass
        if kind == "video" and not has_audio_stream(final):
            # Sessiz final gonderilmez; job'da dogrulanmis alternatif denenir.
            self._try_alternative_provider(
                job_id, kind, fmt, quality, bitrate, url, tmpdir,
                "İndirilen dosyada ses akışı bulunamadı; sessiz dosya gönderilmedi.")
            return
        with self.lock:
            cur = self.jobs.get(job_id)
            title = (cur.get("title") if cur else None) or final.stem
            if cur:
                cur.update(status="ready", progress=100.0, speed=None, eta=None,
                           title=title, filename=final.name, error=None,
                           _filepath=str(final))

    # -- TTL temizleyici --
    def _cleaner_loop(self):
        while True:
            time.sleep(60)
            try:
                self._expire()
            except Exception:
                pass
            try:
                # Faz 4: hiz limiti sayaclari da ayni dongude budanir;
                # IP anahtarlari bellekte birikmez (gizlilik + RAM).
                prune_rate_limiters()
            except Exception:
                pass

    def _expire(self):
        cutoff = time.time() - JOB_TTL_MINUTES * 60
        with self.lock:
            expired = [
                jid for jid, j in self.jobs.items()
                if j["_created_epoch"] < cutoff
                and j["status"] not in ("downloading", "processing")
            ]
            records = []
            for jid in expired:
                job = self.jobs.pop(jid)
                records.append(job.get("_tmpdir"))
        for tmpdir in records:
            if tmpdir:
                shutil.rmtree(tmpdir, ignore_errors=True)


JOB_MANAGER = JobManager()


class Handler(BaseHTTPRequestHandler):
    server_version = "Zoink/1.0"

    # -- yardımcılar -------------------------------------------------
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Max-Age", "86400")

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status, message):
        self._json(status, {"ok": False, "error": message})

    def _client_ip(self):
        """Hiz limiti sayacinin anahtari olacak istemci IP'si.

        TRUST_PROXY=1 ise X-Forwarded-For'un ilk adresi (ters vekil
        gerisinde gercek istemci), degilse soket peer adresi. Dondurulen
        deger yalnizca bellek ici sayacta anahtar olur; hicbir yere
        loglanmaz ve job kayitlarina girmez (gizlilik).
        """
        if TRUST_PROXY:
            xff = self.headers.get("X-Forwarded-For") or ""
            first = xff.split(",")[0].strip() if xff else ""
            if first:
                return first
        try:
            return self.client_address[0] if self.client_address else "unknown"
        except Exception:
            return "unknown"

    def log_message(self, format, *args):
        # Varsayilan BaseHTTPRequestHandler logu istemci IP'sini basar;
        # gizlilik sozu geregi IP loga yazilmaz (yalnizca zaman + satir).
        try:
            sys.stderr.write("%s - %s\n" % (
                time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
                format % args))
        except Exception:
            pass

    # -- genel -------------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/health":
            self._json(200, {"ok": True, "service": "zoink-backend"})
        elif path == "/api/download":
            self._download(parse_qs(parsed.query))
        elif path == "/api/info":
            self._info(parse_qs(parsed.query))
        elif path.startswith("/api/jobs/"):
            self._job_get(path)
        elif path == "/api" or path.startswith("/api/"):
            self._error(404, "Bulunamadı: " + path)
        else:
            self._static(path)

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/jobs":
            self._job_create()
        else:
            self._error(404, "Bulunamadı: " + path)

    def do_DELETE(self):
        path = unquote(urlparse(self.path).path)
        parts = [p for p in path.split("/") if p]
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "jobs":
            job_id = parts[2]
            if JOB_MANAGER.cancel(job_id):
                self._json(200, {"ok": True, "id": job_id, "status": "cancelled"})
            else:
                self._error(404, "İş bulunamadı: " + job_id)
        else:
            self._error(404, "Bulunamadı: " + path)

    # -- info --------------------------------------------------------
    def _run_info_json(self, args):
        """yt-dlp JSON ciktisi calistir: (data|None, hata_ozeti|None)."""
        try:
            result = subprocess.run(
                args, capture_output=True, text=True, timeout=INFO_TIMEOUT,
                stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
            )
        except subprocess.TimeoutExpired:
            return None, f"yt-dlp zaman aşımı ({INFO_TIMEOUT} sn)."
        except Exception as exc:
            return None, f"yt-dlp çalıştırılamadı: {exc}"
        if result.returncode != 0:
            detail = clean_error(result.stderr or result.stdout) or "yt-dlp başarısız oldu."
            return None, detail
        try:
            return json.loads(result.stdout), None
        except Exception:
            return None, "yt-dlp çıktısı ayrıştırılamadı."

    def _info(self, query):
        # Faz 4: IP basina /api/info hiz limiti (varsayilan 30/dk, daha gevsek).
        if not INFO_RATE_LIMITER.allow(self._client_ip()):
            self._error(429, RATE_LIMIT_MESSAGE)
            return
        vals = query.get("url")
        raw_url = vals[0] if vals else ""
        url = validate_url(raw_url)
        if not url:
            self._error(400, "Geçersiz URL. http/https ile başlayan herkese açık bir bağlantı gönderin (şema zorunlu; yerel/özel adresler reddedilir).")
            return
        cmd_base = yt_dlp_command()
        if not cmd_base:
            self._error(503, "yt-dlp kurulu değil: pip install yt-dlp")
            return
        # Once tek kayitla bak: _type=playlist ise playlist, degilse tek video.
        probe, err = self._run_info_json(
            cmd_base + ["--flat-playlist", "--dump-single-json", "--skip-download",
                        "--playlist-end", "1", url])
        if err:
            self._error(502, f"Bilgi alınamadı: {err}")
            return
        if isinstance(probe, dict) and probe.get("_type") == "playlist":
            data, err = self._run_info_json(
                cmd_base + ["--flat-playlist", "--dump-single-json", "--skip-download",
                            "--playlist-end", str(MAX_PLAYLIST_ITEMS + 1), url])
            if err:
                self._error(502, f"Playlist bilgisi alınamadı: {err}")
                return
            raw_entries = [e for e in (data.get("entries") or []) if isinstance(e, dict)]
            truncated = len(raw_entries) > MAX_PLAYLIST_ITEMS
            entries = []
            for e in raw_entries[:MAX_PLAYLIST_ITEMS]:
                eid = e.get("id")
                eurl = e.get("webpage_url") or e.get("url") or (
                    f"https://www.youtube.com/watch?v={eid}" if eid else None)
                ethumb = e.get("thumbnail")
                if not ethumb and isinstance(e.get("thumbnails"), list):
                    for th in e["thumbnails"]:
                        if isinstance(th, dict) and th.get("url"):
                            ethumb = th["url"]
                            break
                entries.append({"id": eid, "title": e.get("title"),
                                "duration": e.get("duration"), "url": eurl,
                                "thumbnail": ethumb})
            self._json(200, {"type": "playlist", "id": data.get("id"),
                             "title": data.get("title"), "entries": entries,
                             "truncated": truncated})
            return
        if not isinstance(probe, dict):
            self._error(502, "Bilgi alınamadı: yt-dlp çıktısı ayrıştırılamadı.")
            return
        uploader = probe.get("uploader") or probe.get("creator") or probe.get("channel")
        self._json(200, {
            "type": "video",
            "id": probe.get("id"),
            "title": probe.get("title"),
            "uploader": uploader,
            "channel": probe.get("channel") or uploader,
            "duration": probe.get("duration"),
            "thumbnail": probe.get("thumbnail"),
            "webpageUrl": probe.get("webpage_url") or probe.get("url"),
            "subtitles": sorted((probe.get("subtitles") or {}).keys()),
            "automaticSubtitles": sorted((probe.get("automatic_captions") or {}).keys()),
        })

    # -- jobs --------------------------------------------------------
    def _job_create(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length < 0 or length > 1_000_000:
            self._error(400, "Geçersiz gövde boyutu.")
            return
        raw_body = self.rfile.read(length) if length else b""
        # Faz 4: IP basina POST /api/jobs hiz limiti (varsayilan 10/dk).
        # Govde okunduktan sonra, dogrulamadan once sayilir; asimda 429 +
        # Turkce mesaj (on yuz bu metni aynen gosterir).
        if not JOB_RATE_LIMITER.allow(self._client_ip()):
            self._error(429, RATE_LIMIT_MESSAGE)
            return
        try:
            body = json.loads(raw_body.decode("utf-8") or "{}")
        except Exception:
            self._error(400, "JSON gövdesi ayrıştırılamadı.")
            return
        if not isinstance(body, dict):
            self._error(400, "JSON gövdesi nesne olmalı.")
            return
        url = validate_url(body.get("url"))
        if not url:
            self._error(400, "Geçersiz URL. http/https ile başlayan herkese açık bir bağlantı gönderin (şema zorunlu; yerel/özel adresler reddedilir).")
            return
        kind = str(body.get("kind") or "").strip().lower()
        if kind and kind not in ("video", "audio", "subtitle", "thumbnail"):
            self._error(400, f"Geçersiz kind: {kind!r}. İzinliler: video, audio, subtitle, thumbnail")
            return
        fmt_explicit = body.get("format") is not None
        fmt = str(body.get("format") or "").strip().lower()
        if kind not in ("subtitle", "thumbnail") and fmt and fmt not in ALLOWED_FORMATS:
            self._error(400, f"Geçersiz format: {fmt!r}. İzinliler: mp4, mp3, webm")
            return
        if not kind:
            kind = "audio" if fmt == "mp3" else "video"
        if kind == "subtitle":
            fmt = "srt"
        elif kind == "thumbnail":
            fmt = "jpg"
        elif kind == "audio":
            if fmt_explicit and fmt != "mp3":
                self._error(400, "Ses işlerinde format 'mp3' olmalı.")
                return
            fmt = "mp3"
        else:  # video
            if fmt_explicit and fmt == "mp3":
                self._error(400, "Video işlerinde format 'mp3' olamaz; ses için kind='audio' kullanın.")
                return
            fmt = fmt or "mp4"
        force_provider = _truthy_flag(body.get("forceProvider"))
        if force_provider:
            # Zorla saglayici modu dogrulamalari (job olusturulmadan 400):
            # yalnizca video/audio, yalnizca YouTube, PROVIDER_FALLBACK acik.
            if kind in ("subtitle", "thumbnail"):
                self._error(400, "Alternatif sağlayıcı zorla modu yalnızca video/ses işlerinde çalışır; altyazı/kapak için forceProvider kullanmayın.")
                return
            if not is_youtube_url(url):
                self._error(400, "alternatif sağlayıcı yalnızca YouTube bağlantılarında çalışır")
                return
            if not PROVIDER_FALLBACK:
                self._error(400, "Alternatif sağlayıcı kapalı (PROVIDER_FALLBACK=0); zorla sağlayıcı modu kullanılamaz.")
                return
        try:
            quality = normalize(body.get("quality"), ALLOWED_QUALITY, "720", "quality")
            bitrate = normalize(body.get("audioBitrate"), ALLOWED_BITRATE, "320", "audioBitrate")
            subtitle_lang = normalize_subtitle_lang(body.get("subtitleLang"))
        except ValueError as exc:
            self._error(400, str(exc))
            return
        # Zorla modda yt-dlp subprocess'i atlanir; kurulum yoklugu da engel degil.
        if not force_provider and not yt_dlp_command():
            self._error(503, "yt-dlp kurulu değil: pip install yt-dlp")
            return
        try:
            job = JOB_MANAGER.create(kind, fmt, quality, bitrate, url, subtitle_lang,
                                     force_provider=force_provider)
        except QueueFull as exc:
            self._error(429, str(exc))
            return
        self._json(201, job)

    def _job_get(self, path):
        parts = [p for p in path.split("/") if p]
        # ["api", "jobs", "{id}"] veya ["api", "jobs", "{id}", "download"]
        if len(parts) == 3:
            job = JOB_MANAGER.get(parts[2])
            if not job:
                self._error(404, "İş bulunamadı: " + parts[2])
                return
            self._json(200, {k: job.get(k) for k in _PUBLIC_FIELDS})
        elif len(parts) == 4 and parts[3] == "download":
            job = JOB_MANAGER.get(parts[2])
            if not job:
                self._error(404, "İş bulunamadı: " + parts[2])
                return
            if job["status"] != "ready":
                self._json(409, {
                    "ok": False,
                    "error": f"Dosya henüz hazır değil (durum: {job['status']}).",
                    "status": job["status"],
                })
                return
            filepath = job.get("_filepath")
            if not filepath or not Path(filepath).is_file():
                self._error(404, "İş dosyası bulunamadı (TTL dolmuş olabilir).")
                return
            # Dosyayi silme: TTL temizleyecek, ayni is tekrar indirilebilir.
            self._send_file(Path(filepath))
        else:
            self._error(404, "Bulunamadı: " + path)

    # -- statik ------------------------------------------------------
    def _static(self, path):
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (STATIC_ROOT / rel).resolve()
        # Path traversal koruması: hedef kökün içinde kalmalı.
        try:
            target.relative_to(STATIC_ROOT.resolve())
        except ValueError:
            self._error(403, "Erişim reddedildi.")
            return
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            self._error(404, "Dosya bulunamadı.")
            return
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(target.stat().st_size))
        self._cors()
        self.end_headers()
        try:
            with target.open("rb") as f:
                shutil.copyfileobj(f, self.wfile, length=1024 * 64)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- indirme -----------------------------------------------------
    def _try_alternative_download(self, url, fmt, quality, bitrate, tmpdir):
        """Legacy'de yt-dlp HATA verdiginde bir kez alternatif saglayici dene.

        Donus: (dosya, '') basarida; (None, sebep) denendi ama olmadi;
        (None, '') kosul disi (kapali / YouTube degil) — cagiran ozgun
        hatayi aynen doner. Cok-dosya/sessiz korumasi bu helper'i cagirmaz:
        fallback yalnizca yt-dlp hata/timeout yolundadir, sessiz dosyayi
        'kurtarmak' icin degil; sure/boyut reddi de cagiran tarafta elenir."""
        if not PROVIDER_FALLBACK or not is_youtube_url(url):
            return None, ""
        kind = "audio" if fmt == "mp3" else "video"
        ext = ".mp3" if kind == "audio" else (".webm" if fmt == "webm" else ".mp4")
        stem = _sanitize_filename_stem(
            _youtube_id_hint(url), "ses" if kind == "audio" else "video")
        dest = Path(tmpdir) / f"{stem}{ext}"
        counter = 2
        while dest.exists():
            dest = Path(tmpdir) / f"{stem}-{counter}{ext}"
            counter += 1
        ok, reason = download_via_alternative_provider(
            url, kind, fmt, quality, bitrate, dest, title=stem)
        if ok and dest.is_file():
            return dest, ""
        return None, reason or "bilinmeyen hata"

    def _download(self, query):
        def first(name):
            vals = query.get(name)
            return vals[0] if vals else None

        # Legacy yol da TEK validate_url'i kullanır (Faz 3 çoklu site);
        # şema artık zorunlu, şemasız URL burada 400 alır.
        url = validate_url(first("url") or "")
        if not url:
            self._error(400, "Geçersiz URL. http/https ile başlayan herkese açık bir bağlantı gönderin (şema zorunlu; yerel/özel adresler reddedilir).")
            return

        only_provider = _truthy_flag(first("onlyProvider"))
        kind_hint = (first("kind") or "").strip().lower()
        fmt_hint = (first("format") or "").strip().lower()
        if only_provider and (kind_hint in ("subtitle", "thumbnail")
                              or fmt_hint in ("srt", "vtt", "jpg", "jpeg", "png", "webp")):
            self._error(400, "Alternatif sağlayıcı zorla modu yalnızca video/ses işlerinde çalışır; altyazı/kapak için onlyProvider kullanmayın.")
            return

        fmt = (first("format") or "mp4").strip().lower()
        if fmt not in ALLOWED_FORMATS:
            self._error(400, f"Geçersiz format: {fmt!r}. İzinliler: mp4, mp3, webm")
            return
        try:
            quality = normalize(first("quality"), ALLOWED_QUALITY, "720", "quality")
            bitrate = normalize(first("audioBitrate"), ALLOWED_BITRATE, "320", "audioBitrate")
        except ValueError as exc:
            self._error(400, str(exc))
            return

        if only_provider:
            # Zorla saglayici modu: yt-dlp HIC denenmeden dogrudan saglayici
            # yardimcisi + dogrulama kapisi; basarida mevcut attachment akisi.
            # Sure bilgisi saglayicida yok: boyut (saglayici yaniti/helper) +
            # timeout sinirlari gecerlidir (bkz. README_BACKEND).
            if not PROVIDER_FALLBACK:
                self._error(400, "Alternatif sağlayıcı kapalı (PROVIDER_FALLBACK=0); zorla sağlayıcı modu kullanılamaz.")
                return
            if not is_youtube_url(url):
                self._error(400, "alternatif sağlayıcı yalnızca YouTube bağlantılarında çalışır")
                return
            tmpdir = tempfile.mkdtemp(prefix="zoink-provider-")
            try:
                try:
                    alt_file, alt_reason = self._try_alternative_download(
                        url, fmt, quality, bitrate, tmpdir)
                except Exception as exc:
                    alt_file, alt_reason = None, clean_error(str(exc)) or "bilinmeyen hata"
                if alt_file is not None:
                    self._send_file(alt_file)
                else:
                    reason = _provider_error_reason(alt_reason or "bilinmeyen hata")
                    self._error(500, f"Alternatif sağlayıcı ile indirme başarısız oldu: {reason}"[:800])
            finally:
                shutil.rmtree(tmpdir, ignore_errors=True)
            return

        cmd_base = yt_dlp_command()
        if not cmd_base:
            self._error(503, "yt-dlp kurulu değil: pip install yt-dlp")
            return

        has_ffmpeg = HAS_FFMPEG or ffmpeg_available()

        tmpdir = tempfile.mkdtemp(prefix="zoink-")
        try:
            outtmpl = os.path.join(tmpdir, "%(title)s.%(ext)s")
            args = cmd_base + ["--no-playlist", "--restrict-filenames", "-o", outtmpl]
            # Faz 4: legacy yol da ayni sinirlari kullanir (video/ses:
            # sure + boyut); subtitle/thumbnail yalnizca job yolundadir.
            if MAX_FILE_MB > 0:
                args += ["--max-filesize", f"{MAX_FILE_MB}M"]
            if MAX_DURATION_SECONDS > 0:
                args += ["--match-filter", f"duration <= {MAX_DURATION_SECONDS}"]
            if fmt == "mp3":
                args += ["-x", "--audio-format", "mp3", "--audio-quality", bitrate + "K"]
            elif fmt == "webm":
                if has_ffmpeg:
                    # Önce birleştirme (video+ses), sonra SESLİ muxed tek dosya.
                    # Zincirde çıplak bestvideo / sondaki çıplak `best` YOK:
                    # video-only tek dosya sessiz çıktı üretir.
                    args += [
                        "-f",
                        f"bestvideo[height<={quality}][ext=webm]+bestaudio[ext=webm]"
                        f"/bestvideo[height<={quality}]+bestaudio"
                        f"/best[height<={quality}][ext=webm][acodec!=none]"
                        f"/best[height<={quality}][acodec!=none]",
                        "--merge-output-format", "webm",
                    ]
                else:
                    # ffmpeg yok: +bestaudio birleştirilemez, o dalları hiç
                    # deneme. Yalnızca acodec'li (muxed) tek dosya; yoksa
                    # yt-dlp hata verir ve aşağıda JSON hata döner (sessiz
                    # dosya asla gönderilmez).
                    args += [
                        "-f",
                        f"best[height<={quality}][ext=webm][acodec!=none]"
                        f"/best[height<={quality}][acodec!=none]",
                    ]
            else:  # mp4
                if has_ffmpeg:
                    args += [
                        "-f",
                        f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]"
                        f"/bestvideo[height<={quality}]+bestaudio"
                        f"/best[height<={quality}][ext=mp4][acodec!=none]"
                        f"/best[height<={quality}][acodec!=none]",
                        "--merge-output-format", "mp4",
                    ]
                else:
                    args += [
                        "-f",
                        f"best[height<={quality}][ext=mp4][acodec!=none]"
                        f"/best[height<={quality}][acodec!=none]",
                    ]
            args.append(url)

            result = subprocess.run(
                args, capture_output=True, text=True, timeout=900,
                stdin=subprocess.DEVNULL,
            )
            if result.returncode != 0:
                raw_detail = (result.stderr or result.stdout or "").strip()
                if MAX_DURATION_SECONDS > 0 and _output_indicates_duration_rejection(raw_detail):
                    self._error(500, f"İndirme başarısız: {duration_limit_message()}")
                    return
                if MAX_FILE_MB > 0 and _output_indicates_filesize_rejection(raw_detail):
                    self._error(500, (
                        f"İndirme başarısız: Dosya boyutu sınırını aşıyor "
                        f"(en fazla {MAX_FILE_MB} MB)."))
                    return
                detail = raw_detail
                # Son anlamlı satırları göster, çok uzun olmasın.
                detail = "\n".join(detail.splitlines()[-5:]) or "yt-dlp indirme başarısız oldu."
                if fmt != "mp3" and not has_ffmpeg:
                    detail += (
                        " (ffmpeg kurulu değil: yalnızca sesli birleşik/muxed "
                        "format istenebilir; birleştirme için ffmpeg kurun)"
                    )
                # rc!=0: bir kez alternatif saglayici dene (sure/boyut
                # reddi yukarida donmustur, limitler asilamaz).
                alt_file, alt_reason = self._try_alternative_download(
                    url, fmt, quality, bitrate, tmpdir)
                if alt_file is not None:
                    self._send_file(alt_file)
                    return
                if alt_reason:
                    detail = _append_provider_failure(detail, alt_reason, limit=800)
                self._error(500, f"İndirme başarısız: {detail}")
                return

            files = [p for p in Path(tmpdir).iterdir()
                     if p.is_file() and not p.name.endswith((".part", ".ytdl"))]
            if not files:
                raw_out = (result.stderr or result.stdout or "")
                if MAX_DURATION_SECONDS > 0 and _output_indicates_duration_rejection(raw_out):
                    self._error(500, f"İndirme başarısız: {duration_limit_message()}")
                else:
                    self._error(500, "İndirilen dosya bulunamadı.")
                return
            if len(files) > 1:
                # ASIL BUG: ffmpeg yokken yt-dlp "...formats won't be merged"
                # uyarısıyla rc=0 döner ve video-only (.f<id>.mp4/.webm) ile
                # ses dosyasını ayrı bırakır. Eskiden en büyük dosya (sesli
                # yerine sessiz video) gönderiliyordu. Artık göndermiyoruz.
                names = ", ".join(sorted(p.name for p in files))
                self._error(
                    500,
                    "Ses ve görüntü birleştirilemedi (ffmpeg gerekli "
                    f"olabilir); sessiz dosya gönderilmedi. Dosyalar: {names}",
                )
                return
            file = files[0]
            if fmt != "mp3" and not has_audio_stream(file):
                self._error(
                    500,
                    "İndirilen dosyada ses akışı bulunamadı; "
                    "sessiz dosya gönderilmedi.",
                )
                return
            self._send_file(file)
        except subprocess.TimeoutExpired:
            alt_file, alt_reason = None, ""
            try:
                alt_file, alt_reason = self._try_alternative_download(
                    url, fmt, quality, bitrate, tmpdir)
            except Exception:
                alt_file, alt_reason = None, ""
            if alt_file is not None:
                self._send_file(alt_file)
            elif alt_reason:
                self._error(504, _append_provider_failure(
                    "İndirme zaman aşımına uğradı.", alt_reason, limit=800))
            else:
                self._error(504, "İndirme zaman aşımına uğradı.")
        except Exception as exc:  # beklenmedik hata -> JSON dön
            self._error(500, f"Sunucu hatası: {exc}")
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _send_file(self, file):
        ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        ascii_name = file.name.encode("ascii", "replace").decode("ascii").replace('"', "")
        encoded = quote(file.name)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(file.stat().st_size))
        self.send_header(
            "Content-Disposition",
            f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded}',
        )
        self._cors()
        self.end_headers()
        try:
            with file.open("rb") as f:
                shutil.copyfileobj(f, self.wfile, length=1024 * 64)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    JOB_MANAGER.start_background()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"zoink-backend http://localhost:{PORT}/  (static: {STATIC_ROOT})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
