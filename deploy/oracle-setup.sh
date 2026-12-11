#!/usr/bin/env bash
# Zoink backend - Oracle Cloud Always Free (A1, Ubuntu) tek-komut kurulum.
#
# Kullanim (repo once VM'e clone edilmis olmali, bkz. docs/oracle-kurulum.md):
#   cd /opt/zoink
#   sudo bash deploy/oracle-setup.sh
#   sudo DOMAIN=zoink.example.com EMAIL=you@example.com bash deploy/oracle-setup.sh
#
# DOMAIN bos ise kurulum HTTP ile IP uzerinden calisir; certbot adimi atlanir.
# EMAIL opsiyoneldir; verilirse certbot --email olarak kullanir.
# Script idempotenttir: yeniden calistirmak guvenlidir.
set -euo pipefail

REPO_URL="https://github.com/synxeren2/zoink"
APP_DIR="/opt/zoink"
VENV_DIR="/opt/zoink-venv"
SERVICE_FILE="/etc/systemd/system/zoink.service"
NGINX_SITE="/etc/nginx/sites-available/zoink"
DOMAIN="${DOMAIN:-}"
CERTBOT_EMAIL="${EMAIL:-${CERTBOT_EMAIL:-}}"

log_step() { printf '[ADIM] %s\n' "$*"; }
log_ok() { printf '[OK] %s\n' "$*"; }
log_warn() { printf '[UYARI] %s\n' "$*" >&2; }
die() { printf '[HATA] %s\n' "$*" >&2; exit 1; }

warn_security_8000() {
    printf '%s\n' "==================================================================" >&2
    printf '%s\n' "  ONEMLI GUVENLIK UYARISI: 8000 portunu ASLA disari acmayin!" >&2
    printf '%s\n' "  Backend sunucusu 0.0.0.0:8000 bagliyor; dis dunya yalnizca" >&2
    printf '%s\n' "  nginx (80/443) uzerinden gelmeli. OCI guvenlik listesinde ve" >&2
    printf '%s\n' "  VM firewall'unda yalnizca 22, 80, 443 acik olmali; 8000 KAPALI." >&2
    printf '%s\n' "==================================================================" >&2
}

# ---------------------------------------------------------------------------
# 0) On kontroller: root + repo icinden calistirma
# ---------------------------------------------------------------------------
log_step "On kontroller yapiliyor"
if [ "$(id -u)" -ne 0 ]; then
    die "Bu script sudo ile calistirilmali: sudo DOMAIN=<domain> bash deploy/oracle-setup.sh"
fi
log_ok "root olarak calisiliyor"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
if [ ! -f "$REPO_ROOT/backend/server.py" ] || [ ! -f "$REPO_ROOT/index.html" ]; then
    die "Bu script repo icinden calistirilimali (backend/server.py ve index.html bulunamadi: $REPO_ROOT). Ilk kurulumda once: sudo apt update && sudo apt install -y git && sudo git clone $REPO_URL /opt/zoink && cd /opt/zoink && sudo bash deploy/oracle-setup.sh"
fi
log_ok "Repo icinden calisiliyor: $REPO_ROOT"

warn_security_8000

if [ -z "$DOMAIN" ]; then
    log_warn "DOMAIN verilmedi: kurulum http ile IP uzerinden calisacak; certbot adimi atlanacak. HTTPS icin DNS A kaydini hazirlayip DOMAIN=... ile yeniden calistirin."
else
    case "$DOMAIN" in
        *[!A-Za-z0-9.\-]*|.*|*.)
            die "Gecersiz DOMAIN degeri: '$DOMAIN' (yalnizca harf/rakam/nokta/tire kullanin)"
            ;;
    esac
    log_ok "DOMAIN: $DOMAIN"
fi

# ---------------------------------------------------------------------------
# 1) Sistem paketleri
# ---------------------------------------------------------------------------
log_step "Sistem paketleri guncelleniyor/kuruluyor (apt-get update + python3/ffmpeg/nginx/certbot/git)"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-venv python3-pip ffmpeg nginx certbot python3-certbot-nginx git curl ca-certificates
log_ok "Sistem paketleri hazir"

# Servis kullanicisi: README_BACKEND.md ornegiyle tutarli olarak www-data.
log_step "Servis kullanicisi kontrol ediliyor (www-data)"
if id www-data >/dev/null 2>&1; then
    log_ok "www-data kullanicisi mevcut"
else
    log_step "www-data kullanicisi yok, olusturuluyor"
    useradd --system --no-create-home --shell /usr/sbin/nologin www-data
    log_ok "www-data kullanicisi olusturuldu"
fi

# ---------------------------------------------------------------------------
# 2) Repo: /opt/zoink'a clone veya git pull ile guncelleme
# ---------------------------------------------------------------------------
log_step "Repo /opt/zoink altina hazirlaniyor"
git config --global --add safe.directory "$APP_DIR" || true
if [ "$REPO_ROOT" = "$APP_DIR" ]; then
    # Calisan script dosyasi pull ile degisirse bash okumasi bozulabilir;
    # guncelleme rehberdeki gibi once elle pull, sonra scripti yeniden calistirma.
    log_step "$APP_DIR icinden calisiliyor; guvenlik icin bu kosuda git pull atlaniyor (once sudo git -C $APP_DIR pull --ff-only yapip scripti yeniden calistirin)"
elif [ -d "$APP_DIR/.git" ]; then
    log_step "Mevcut /opt/zoink guncelleniyor (git pull --ff-only)"
    git -C "$APP_DIR" pull --ff-only
    log_ok "/opt/zoink guncellendi"
elif [ -e "$APP_DIR" ] && [ -n "$(ls -A "$APP_DIR" 2>/dev/null || true)" ]; then
    die "$APP_DIR mevcut ama bir git reposu degil; elle kontrol edin (script, bos olmayan dizinin ustune yazmaz)"
else
    log_step "Repo clone ediliyor: $REPO_URL -> $APP_DIR"
    rm -rf "$APP_DIR"
    git clone "$REPO_URL" "$APP_DIR"
    log_ok "Repo clone edildi"
fi
[ -f "$APP_DIR/backend/server.py" ] || die "$APP_DIR/backend/server.py bulunamadi; clone/pull basarisiz olmus olabilir"
chown -R www-data:www-data "$APP_DIR"
log_ok "Repo hazir: $APP_DIR (sahiplik www-data:www-data)"

# ---------------------------------------------------------------------------
# 3) Sanal ortam + yt-dlp
# ---------------------------------------------------------------------------
log_step "Python venv hazirlaniyor: $VENV_DIR"
if [ ! -x "$VENV_DIR/bin/python" ]; then
    python3 -m venv "$VENV_DIR"
    log_ok "venv olusturuldu"
else
    log_ok "venv zaten mevcut"
fi
log_step "yt-dlp guncelleniyor (pip install -U yt-dlp)"
"$VENV_DIR/bin/pip" install -U yt-dlp
log_ok "yt-dlp guncellendi"

# ---------------------------------------------------------------------------
# 4) Binary dogrulamalari (yoksa net hatayla dur)
# ---------------------------------------------------------------------------
log_step "Binary dogrulamalari yapiliyor (ffmpeg/ffprobe/yt-dlp)"
command -v ffmpeg >/dev/null 2>&1 || die "ffmpeg bulunamadi; apt kurulumunu kontrol edin: apt-get install -y ffmpeg"
command -v ffprobe >/dev/null 2>&1 || die "ffprobe bulunamadi; ffmpeg paketi ffprobe'u da icerir, apt kurulumunu kontrol edin"
[ -x "$VENV_DIR/bin/yt-dlp" ] || die "yt-dlp bulunamadi: $VENV_DIR/bin/yt-dlp (pip install -U yt-dlp tekrar deneyin)"
ffmpeg -version | head -n 1
ffprobe -version | head -n 1
"$VENV_DIR/bin/yt-dlp" --version
log_ok "ffmpeg, ffprobe ve yt-dlp hazir"

# ---------------------------------------------------------------------------
# 5) systemd servisi
# ---------------------------------------------------------------------------
log_step "systemd servisi yaziliyor: $SERVICE_FILE"
cat > "$SERVICE_FILE" <<'EOF'
[Unit]
Description=zoink backend
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/zoink/backend
ExecStart=/opt/zoink-venv/bin/python /opt/zoink/backend/server.py
Restart=on-failure
RestartSec=3
User=www-data
Group=www-data
Environment=PORT=8000
Environment=TRUST_PROXY=1
Environment=MAX_CONCURRENT=2
Environment=MAX_QUEUE=50
Environment=JOB_TTL_MINUTES=15
Environment=MAX_FILE_MB=2048
Environment=MAX_PLAYLIST_ITEMS=50
Environment=MAX_DURATION_SECONDS=10800
Environment=RATE_LIMIT_PER_MINUTE=10
Environment=RATE_LIMIT_INFO_PER_MINUTE=30
Environment=PROVIDER_FALLBACK=1

[Install]
WantedBy=multi-user.target
EOF
log_ok "systemd unit yazildi"

log_step "Servis etkinlestiriliyor ve baslatiliyor (daemon-reload + enable --now + restart)"
systemctl daemon-reload
systemctl enable --now zoink
systemctl restart zoink
log_ok "zoink servisi baslatildi"

# Ilk health kontrolu: 5 deneme
log_step "Health kontrolu yapiliyor: http://127.0.0.1:8000/api/health (5 deneme)"
healthy=0
for attempt in 1 2 3 4 5; do
    if curl -fsS "http://127.0.0.1:8000/api/health" >/dev/null 2>&1; then
        healthy=1
        log_ok "Health kontrolu basarili (deneme $attempt)"
        break
    fi
    log_warn "Health denemesi $attempt/5 basarisiz; 2 saniye bekleniyor"
    sleep 2
done
if [ "$healthy" -ne 1 ]; then
    printf '%s\n' "--- Son servis gunlukleri (journalctl -u zoink -n 100) ---" >&2
    journalctl -u zoink -n 100 --no-pager >&2 || true
    die "Backend saglik kontrolunden gecemedi. Yukaridaki gunluklere bakin: sudo journalctl -u zoink -n 100 --no-pager"
fi

# ---------------------------------------------------------------------------
# 6) nginx site yapilandirmasi
# ---------------------------------------------------------------------------
log_step "nginx site yapilandirmasi yaziliyor: $NGINX_SITE"
if [ -n "$DOMAIN" ]; then
    SERVER_NAME="$DOMAIN"
else
    SERVER_NAME="_"
fi
cat > "$NGINX_SITE" <<EOF
server {
    listen 80;
    server_name $SERVER_NAME;

    root /opt/zoink;
    index index.html;
    client_max_body_size 1m;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 1200s;
        proxy_send_timeout 1200s;
    }

    location / {
        try_files \$uri \$uri/ =404;
    }
}
EOF
log_ok "nginx site yazildi (server_name: $SERVER_NAME)"

if ! nginx -t; then
    die "nginx -t basarisiz; symlink/reload yapilmadi. Yukaridaki hatayi duzeltip scripti yeniden calistirin."
fi
log_ok "nginx -t gecti"

# Zoink 80 portunu devralirken varsayilan siteyle cakismayi onle.
if [ -L /etc/nginx/sites-enabled/default ] || [ -e /etc/nginx/sites-enabled/default ]; then
    log_warn "Varsayilan nginx sitesi devre disi birakiliyor (/etc/nginx/sites-enabled/default kaldirildi; sites-available/default silinmedi)"
    rm -f /etc/nginx/sites-enabled/default
fi
ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/zoink
# Symlink sonrasi ikinci bir nginx -t ile reload oncesi son kontrol.
# (Ilk nginx -t sites-available'daki dosyayi degil, o an etkin config'i dogrular;
#  bu ikinci kontrol etkinlestirilen zoink conf'unu da kapsar.)
if ! nginx -t; then
    rm -f /etc/nginx/sites-enabled/zoink
    die "nginx -t symlink sonrasi basarisiz; zoink symlink'i geri alindi, calisan nginx config'i bozulmadi. Hatayi duzeltip scripti yeniden calistirin."
fi
systemctl reload nginx || systemctl restart nginx
log_ok "nginx etkinlestirildi ve reload edildi"

# ---------------------------------------------------------------------------
# 7) Firewall (ufw) + OCI guvenlik listesi hatirlatmasi
# ---------------------------------------------------------------------------
log_step "Firewall kontrol ediliyor (ufw)"
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -qi '^Status: active'; then
    # 22'ye dokunulmuyor; yalnizca 80/443 aciliyor. 8000 asla acilmiyor.
    ufw allow 80/tcp
    ufw allow 443/tcp
    log_ok "ufw aktif: 80/tcp ve 443/tcp izinleri eklendi (22'ye dokunulmadi, 8000 acilmadi)"
else
    log_warn "ufw aktif degil/yok. OCI guvenlik listesi (VCN > Security Lists) Oracle konsolundan elle acilmali: 22 (tercihen kendi IP'niz), 80, 443. 8000'i ACMEYIN."
fi

# ---------------------------------------------------------------------------
# 8) HTTPS (certbot) - yalnizca DOMAIN verilmisse
# ---------------------------------------------------------------------------
if [ -z "$DOMAIN" ]; then
    log_warn "DOMAIN bos oldugu icin certbot adimi atlaniyor; site http ile calisacak"
else
    log_step "HTTPS sertifikasi aliniyor (certbot --nginx -d $DOMAIN)"
    log_warn "DOMAIN kaydinizin DNS A kaydi bu VM'in public IP'sine isaret etmeli ve 80 portu disaridan acik olmali; yoksa certbot dogrulamasi basarisiz olur"
    certbot_args=(certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos)
    if [ -n "$CERTBOT_EMAIL" ]; then
        certbot_args+=(--email "$CERTBOT_EMAIL" --no-eff-email)
        log_ok "Certbot e-postasi kullanilacak: $CERTBOT_EMAIL"
    else
        log_warn "EMAIL verilmedi: certbot e-posta bildirimleri/yenileme hatirlatmalari gonderemez ve bazan e-postasiz hesap acilmaz. Onerilen kullanim: sudo DOMAIN=<domain> EMAIL=<e-posta> bash deploy/oracle-setup.sh (veya sonradan: sudo certbot --nginx -d $DOMAIN --agree-tos --email <e-posta>)"
    fi
    if "${certbot_args[@]}"; then
        log_ok "HTTPS sertifikasi alindi/etkinlestirildi"
    else
        log_warn "certbot basarisiz oldu (DNS/80 portu/secilmis e-posta kontrol edin); HTTP kurulumu calismaya devam ediyor. DNS duzelince scripti yeniden calistirin veya certbot'u elle calistirin"
    fi
fi

# ---------------------------------------------------------------------------
# 9) Kapanis + ozet
# ---------------------------------------------------------------------------
log_step "Son kontroller ve ozet"
if curl -fsS "http://127.0.0.1/api/health" >/dev/null 2>&1; then
    log_ok "nginx uzerinden health kontrolu basarili: http://127.0.0.1/api/health"
else
    log_warn "nginx uzerinden http://127.0.0.1/api/health kontrolu basarisiz (dogrudan backend http://127.0.0.1:8000/api/health saglikliydi). nginx gunluklerine bakin: sudo tail -n 50 /var/log/nginx/error.log"
fi

warn_security_8000
log_ok "Kurulum tamamlandi"
if [ -n "$DOMAIN" ]; then
    printf '%s\n' "Site:      https://$DOMAIN/  (sertifika basarisiz olduysa http://$DOMAIN/)"
    printf '%s\n' "Health:    https://$DOMAIN/api/health"
else
    printf '%s\n' "Site:      http://<VM_PUBLIC_IP>/  (Oracle konsolundaki public IPv4)"
    printf '%s\n' "Health:    http://<VM_PUBLIC_IP>/api/health"
fi
printf '%s\n' "Durum:     sudo systemctl status zoink"
printf '%s\n' "Gunluk:    sudo journalctl -u zoink -n 100 --no-pager"
printf '%s\n' "Yeniden baslat: sudo systemctl restart zoink"
