# Zoink backend — Oracle Cloud Always Free A1 VM kurulum rehberi

Bu rehber, Zoink backend'ini **Oracle Cloud Always Free** katmanında kalıcı
ücretsiz bir ARM VM üzerinde tek komutla (`deploy/oracle-setup.sh`) ayağa
kaldırmanız içindir. Hesap/VM adımlarını tarayıcıdan siz yapacaksınız (kimlik
ve kart doğrulama sizde); VM'e SSH ile bağlandıktan sonra tek işiniz
§5'teki ("VM'de scripti tek komutla çalıştırma") komutları
çalıştırmak.

> **Önce bunları bilin:** Home region seçimi kalıcıdır ve sonradan
> değiştirilemez. Kayıtta geçerli bir kartla kimlik doğrulaması gerekir.
> A1 kapasitesi garanti değildir (“Out of host capacity” alabilirsiniz).
> **8000 portunu OCI güvenlik listesinde asla açmayın** — dış dünya yalnızca
> 80/443'ten nginx'e gelecek, backend 8000'de yalnızca yerel/nginx arkasında
> kalacak.

Fiyat/limit bilgileri 11 Aralık 2026'da resmî kaynaklardan doğrulanmıştır;
ayrıntılar ve kaynak listesi için: [`ucretsiz-backend-barindirma.md`](ucretsiz-backend-barindirma.md).
Kapsam daraldıkça bu rehber oradaki Oracle bölümünün (özellikle §2.2 ve §5)
uygulanabilir özetidir.

---

## 1) Hesap açma (Oracle konsolu, tarayıcı)

1. [cloud.oracle.com](https://cloud.oracle.com) adresine gidin ve **“Start for free” / “Ücretsiz başlayın”** düğmesine tıklayın.
2. E-posta adresinizi, adınızı ve **ülkenizi** girip doğrulama bağlantısını bekleyin.
3. **Bölge (region) seçimi — en kritik adım:** Kayıtta seçtiğiniz **home region
   sonradan değiştirilemez** ve Always Free kaynakları yalnızca o region'da
   ücretsizdir; acele seçmeyin. Türkiye'ye yakın bir EU region seçin: listede
   varsa **Frankfurt** ilk tercihtir, yoksa Amsterdam/Paris gibi Türkiye'ye
   yakın EU seçeneklerinden birine bakın. ⚠️ **Dürüst sınır:** Hangi EU
   region'da A1 kapasitesi olacağını garanti edemeyiz; kapasite bölge ve
   availability domain'e (AD) göre değişir, yoğun dönemlerde dolu olabilir.
   Seçimi burada yapıp kapasite sorununu §2'deki AD deneyerek aşmaya çalışın.
4. **Kimlik doğrulama için kart bilgisi istenir:** Resmî Free Tier SSS'ine göre
   kayıtta kredi/debit kart bilgisi gerekir ve küçük, geçici bir authorization
   hold konur (genelde 3–5 gün içinde düşer). **PIN'li debit kartlar ile
   sanal/ön ödemeli kartlar kabul edilmeyebilir** — kayıt kart yüzünden
   takılırsa gerçek bir kredi kartı (veya PIN'siz debit) deneyin; reddedilirse
   kartı tekrar tekrar denemek yerine bankanızın online işlem/3D Secure
   ayarlarını kontrol edin.
5. Telefon doğrulamasını tamamlayıp konsola ilk girişi yapın. Yeni hesabınızda
   **tenancy** ve varsayılan VCN (virtual cloud network) hazır gelir.

### Always Free katmanı ne veriyor?

- **VM:** Home region'da toplam **2 OCPU + 12 GB RAM**'e kadar
  `VM.Standard.A1.Flex` (ARM). Bu payı tek instance'a (2 OCPU/12 GB) vermek
  zoink için en uygunu; 2× AMD `E2.1.Micro` seçeneği de var ama RAM'i 1 GB —
  bu iş için A1 açık ara üstündür. Ayrıca toplam **200 GB** block volume
  (boot volume dahil) ve ayda **10 TB outbound egress** ücretsizdir. Bu,
  video indirme backend'i için belirleyici avantajdır (diğer free
  seçeneklerde egress 1–5 GB/ay seviyesindeydi).
- **Uyku yok:** Normal bir VPS; `backend/README_BACKEND.md`'deki systemd +
  nginx kurulumu birebir uygulanır. Script bunu otomatikleştirir.
- **Idle reclamation riski:** 7 günlük pencerede CPU, network ve bellek
  kullanımı (95. persentil) **%20'nin altında** kalırsa instance “idle”
  sayılıp Oracle tarafından **geri kazanılabilir (reclaim)**. Çok düşük
  trafikli bir kişisel site bu sınıra takılabilir. Bunu önlemek için VM'i
  gerçekten (hafif ama düzenli) kullanıma açık tutun ve ilk hafta
  konsoldaki CPU/memory/network grafiklerini izleyin; sahte yük
  üretmek yerine gerçek trafiğin ölçüsünü görün. Garanti verilemez.
- **Kapasite riski:** “Out of host capacity” hatası, ilgili AD'de A1 hostu
  doluysa alınabilir. Kapasite garantisi yoktur (taktik: §2).

---

## 2) VM oluşturma (Compute → Instances)

Konsolda **Compute > Instances > Create instance**:

| Alan | Seçim |
|---|---|
| Name | `zoink` |
| Image | **Canonical Ubuntu 24.04 AArch64** (A1 ARM şekli x86 imajı çalıştırmaz; “AArch64” etiketini kontrol edin) |
| Shape | **VM.Standard.A1.Flex** — **2 OCPU / 12 GB RAM**; **“Always Free eligible”** etiketinin göründüğünü mutlaka kontrol edin (görünmüyorsa şekli büyütmeyin, ücretli olabilir) |
| Boot volume | **50 GB** (ücretsiz 200 GB toplamının içinde; job geçici dosyaları bu diske yazılır) |
| Networking | **Public IPv4 açık** (varsayılan VCN/subnet'te “Assign a public IPv4 address” seçili gelsin) |
| SSH keys | Yeni key çifti oluşturun (**Generate a key pair**) ve **private key'i indirin** |

⚠️ **Private key uyarısı:** OCI, ürettiği private key'i (örn. `ssh-key-*.key`
dosyası) size **bir kez** indirtir. Kaybederseniz VM'e SSH ile girilemez
(kurtarma yolu yoktur; pratikte VM'i silip key'i yeniden üretmek gerekir).
İndirdiğiniz dosyayı şifre yöneticinizde / yedekli, güvenli bir yerde saklayın;
kimseyle/paylaşmayın, repo'ya atmayın.

**“Out of host capacity” alırsanız:** Aynı region içinde **farklı Availability
Domain (AD-1, AD-2, …)** deneyerek tekrar oluşturmayı deneyin:

1. Create instance formunda availability domain'i değiştirin (formdaki AD
   açılır listesinden başka bir AD seçin).
2. Şekil/imaj/key seçimleri aynı kalsın, **“Always Free eligible”** etiketini
   her seferinde kontrol edin, tekrar **Create** edin.
3. Bütün AD'ler doluysa bir süre bekleyip tekrar deneyin; home region'u
   değiştiremezsiniz ve kapasite garanti edilemez. Şekli paid alana
   çıkarmayın.

Instance **Running** olunca detay sayfasındaki **Public IPv4 address**'i not
alın — DNS ve SSH için bu adresi kullanacaksınız.

---

## 3) Güvenlik listesi (VCN) — 22 / 80 / 443 aç, 8000'i açma

Instance detayında **Networking** bölümünden subnet'inize, oradan ilişkili
**Security List**'e gidin (varsayılan VCN'de genelde “Default Security List”):
**Add Ingress Rules** ile şunları ekleyin (sırayla):

| Port | Kaynak | Not |
|---|---|---|
| **22/tcp** | Tercihen **kendi IP adresiniz** (örn. `x.x.x.x/32`); bulamıyorsanız geçici olarak `0.0.0.0/0` | SSH girişi. Kendi IP'nizden açmak çok daha güvenli |
| **80/tcp** | `0.0.0.0/0` | HTTP + certbot doğrulaması için gerekli |
| **443/tcp** | `0.0.0.0/0` | HTTPS |

⚠️ **8000'i bu listede tanımlamayın/açmayın.** Backend sunucusu `0.0.0.0:8000`
bağlıyor; onu koruyan tek şey bu güvenlik listesidir (ve VM firewall'undaki
durum). 8000 dışarı açık olursa hız limiti/X-Forwarded-For koruması baypas
edilebilir; dış dünya yalnızca nginx'e (80/443) ulaşmalı. Script de bunu
başta ve sonda tekrar vurgular.

VM içindeki `ufw` (varsa ve aktifse) ile güvenlik listesi **birlikte**
çalışır: ikisi de izin vermeli. Script `ufw` aktifse 22'ye dokunmadan
80/443'ü açar; ufw yoksa yukarıdaki konsol adımı şarttır.

---

## 4) Windows'tan SSH bağlantısı

### Seçenek A — OpenSSH (önerilen, kurulum gerekmez)

Windows 10/11'de OpenSSH istemcisi yerleşik gelir. Private key dosyanızı
örn. `C:\Users\<kullanıcı>\.ssh\zoink.key` gibi bir yola kaydedin, sonra
PowerShell'de:

```powershell
ssh -i "C:\Users\<kullanıcı>\.ssh\zoink.key" ubuntu@<PUBLIC_IP>
```

İlk bağlantıda host parmak izi sorar; `yes` yazıp geçin. Canonical Ubuntu
imajında kullanıcı adı **`ubuntu`**'dur ve `sudo` şifresiz çalışır.

> Windows “permissions too open” hatası verirse key dosyasının yalnızca kendi
> kullanıcı hesabınıza açık olduğunu kontrol edin (dosya Özellikler >
> Güvenlik'ten başkalarının erişimini kaldırın).

### Seçenek B — PuTTY

1. **PuTTYgen**'i açın → **Load** ile indirdiğiniz private key'i seçin →
   **Save private key** ile `.ppk` dosyasına çevirin (aynı güvenli yere).
2. **PuTTY**'de Host Name: `ubuntu@<PUBLIC_IP>`, Port: `22`.
3. **Connection > SSH > Auth** altında “Browse” ile `.ppk` dosyanızı seçin,
   Session kaydedip **Open** deyin.

---

## 5) VM'de scripti tek komutla çalıştırma

Scriptin **ilk çalışmadan önce repo VM'de yoksa** script kendini clone
edemez (script repo'nun içindedir). Akış bu yüzden şöyle: önce git'i elle
kurup repo'yu clone edin, sonra scripti repo içinden çalıştırın. Script,
repo içinden çalıştırılmadığını algılarsa bunu net hatayla söyler.

```bash
# 1) Git kur + repo'yu /opt/zoink'a clone et (ilk seferde bir kez)
sudo apt update && sudo apt install -y git
sudo git clone https://github.com/synxeren2/zoink /opt/zoink

# 2) (Domain kullanacaksanız) DNS'e A kaydı ekleyin: zoink.example.com -> <VM_PUBLIC_IP>
#    Certbot, domain bu IP'ye işaret etmeden doğrulama yapamaz.

# 3a) Domainsiz (yalnızca IP + HTTP ile test):
cd /opt/zoink
sudo bash deploy/oracle-setup.sh

# 3b) Domain ile (önerilen kalıcı kullanım; e-posta sertifika bildirimleri için):
sudo DOMAIN=zoink.example.com EMAIL=<e-posta-adresiniz> bash deploy/oracle-setup.sh
```

**DOMAIN'li / DOMAIN'siz farkı:**

| Durum | Sonuç |
|---|---|
| `DOMAIN` yok | Kurulum yine tamamlanır; nginx `server_name _` ile **http://<IP>/** üzerinden çalışır; **certbot adımı atlanır**, HTTPS sertifikası alınmaz (tarayıcıda güvenlik uyarısı normaldir). Test için yeterli, kalıcı yayın için önerilmez |
| `DOMAIN=...` var | Önce DNS A kaydının VM IP'sine işaret etmesi gerekir; nginx o domainle yapılandırılır ve script `certbot --nginx -d <DOMAIN> --non-interactive --agree-tos` ile HTTPS'i de kurar. `EMAIL=...` verirseniz `--email` de eklenir (önerilen: yenileme/süre bildirimlerini almak için) |

Script her çalıştırmada şunları yapar (idempotenttir, tekrar güvenle
çalıştırın):

1. `apt-get update` + kurulum: `python3`, `python3-venv`, `python3-pip`,
   `ffmpeg` (ffprobe'u da getirir), `nginx`, `certbot`,
   `python3-certbot-nginx`, `git`, `curl` — kuruluysa dokunmaz.
2. Servis kullanıcısı olarak mevcut README örneğiyle tutarlı şekilde
   **`www-data`**'yı kullanır (yoksa oluşturur); `/opt/zoink` sahipliğini
   ona verir.
3. Repo'yu `/opt/zoink`'a hazırlar: script başka bir clone'dan
   çalışıyorsa orada yoksa `git clone https://github.com/synxeren2/zoink`,
   varsa `git pull --ff-only`. Script `/opt/zoink` içinden çalışıyorsa
   çalışan script dosyası pull ile bozulmasın diye pull'u atlar — önce
   `sudo git -C /opt/zoink pull --ff-only` yapıp scripti yeniden çalıştırın.
4. `/opt/zoink-venv` oluşturur (yoksa) ve `/opt/zoink-venv/bin/pip install -U yt-dlp`.
5. `ffmpeg -version`, `ffprobe -version`, `yt-dlp --version` doğrular;
   biri eksikse net hatayla durur.
6. `/etc/systemd/system/zoink.service` yazar:
   `WorkingDirectory=/opt/zoink/backend`,
   `ExecStart=/opt/zoink-venv/bin/python /opt/zoink/backend/server.py`,
   `Restart=on-failure`, `User=www-data` ve env'ler:
   `PORT=8000`, `TRUST_PROXY=1`, `MAX_CONCURRENT=2`,
   `RATE_LIMIT_PER_MINUTE=10`, `RATE_LIMIT_INFO_PER_MINUTE=30`,
   `MAX_FILE_MB=2048`, `MAX_DURATION_SECONDS=10800`, `PROVIDER_FALLBACK=1`
   (+ varsayılanlar `MAX_QUEUE=50`, `JOB_TTL_MINUTES=15`,
   `MAX_PLAYLIST_ITEMS=50`).
7. `systemctl daemon-reload` + `enable --now zoink` + `restart zoink`, ardından
   `curl http://127.0.0.1:8000/api/health` ile **5 denemeli** health kontrolü;
   olmazsa `journalctl -u zoink` çıktısını basıp hatayla durur.
8. nginx site tanımı yazar (`/etc/nginx/sites-available/zoink`):
   `root /opt/zoink` (statik ön yüz), `location /api/` →
   `proxy_pass http://127.0.0.1:8000`, `proxy_set_header Host`,
   `X-Forwarded-For`, `X-Forwarded-Proto` (+`X-Real-IP`),
   `proxy_read_timeout 1200s`, `proxy_send_timeout 1200s`,
   `client_max_body_size 1m` (job POST gövdeleri küçüktür).
   `nginx -t` **geçerse** symlink + reload yapar; varsayılan siteyi
   devre dışı bırakır (port 80 çakışmasını önlemek için, log'a yazar).
9. `ufw` aktifse 22'ye dokunmadan **80/443** izinlerini ekler; ufw
   yoksa/aktif değilse OCI güvenlik listesinin konsoldan eklenmesi
   gerektiğini hatırlatır.
10. `DOMAIN` verilmişse certbot (yoksa uyarıyla atlar); sonunda tekrar 8000
    uyarısını ve adres özetini basar.

---

## 6) Doğrulama kontrolleri

Script sonunda sağlık kontrolünü yapar; siz de şunları teyit edin:

```bash
curl -s http://127.0.0.1:8000/api/health
# {"ok": true, "service": "zoink-backend"} bekleniyor

sudo systemctl status zoink
ffmpeg -version | head -n 1
ffprobe -version | head -n 1
/opt/zoink-venv/bin/yt-dlp --version
```

Domain ile kurduysanız:

```bash
curl -s https://<domain>/api/health
```

ve tarayıcıdan `https://<domain>/` adresini açın: site gelmeli, sonra küçük
bir mp3 işini uçtan uca deneyin (link ver → bilgi al → iş aç → durum
polling'i → indir). Domainsiz kurulumda `http://<VM_PUBLIC_IP>/api/health`
adresini tarayıcıdan deneyin.

> Yayın öncesi not: `index.html`'deki şartlar bölümündeki
> `telif@ornek-site.com` adresi bir **PLACEHOLDER**'dır; gerçek telif/DMCA
> bildirim adresinizle değiştirin (bkz. `backend/README_BACKEND.md`).

---

## 7) Günlük komutlar ve güncelleme

```bash
sudo systemctl status zoink
sudo journalctl -u zoink -n 100 --no-pager     # son 100 satır
sudo journalctl -u zoink -f                    # canlı takip
sudo systemctl restart zoink
sudo nginx -t && sudo systemctl reload nginx   # nginx ayarını değiştirdiyseniz
```

**yt-dlp güncel tutun** (extractor'lar sık kırılır; özellikle YouTube bot
engeli görürseniz ilk yapılacak iş budur):

```bash
sudo /opt/zoink-venv/bin/pip install -U yt-dlp
sudo systemctl restart zoink
```

**Kod güncellemesi** (`/opt/zoink` içinden kurduysanız):

```bash
cd /opt/zoink
sudo git pull --ff-only
sudo DOMAIN=<domain> EMAIL=<e-posta> bash deploy/oracle-setup.sh   # idempotent; eksikleri tamamlar
```

(“dubious ownership” hatası alırsanız: `sudo git config --global --add safe.directory /opt/zoink`
ekleyip pull'u tekrarlayın — script bunu zaten kurar.)

Disk/job dosyaları `/tmp` altındadır (TTL 15 dk); yer durumunu ara sıra
`df -h` ile kontrol edin.

---

## 8) Sık sorunlar

- **“Out of host capacity”:** §2'deki gibi aynı region'da farklı AD deneyin;
  hiçbiri uygun değilse bekleyip tekrar deneyin. Kapasite garanti edilemez,
  home region değiştirilemez.
- **SSH bağlanamıyor:** Kullanıcı `ubuntu`, doğru private key, güvenlik
  listesinde 22'nin (tercihen kendi IP'nizden) açık olduğunu ve public
  IP'nin doğru olduğunu kontrol edin. Private key kayıpsa kurtarma yoktur.
- **Dışarıdan 80/443 açılmıyor ama VM içinde `curl` çalışıyor:** Sırayla OCI
  güvenlik listesi (22/80/443 var mı, 8000 **yok** mu) → VM içi firewall
  (`sudo ufw status`) → `sudo nginx -t` ve `/var/log/nginx/error.log`.
- **certbot başarısız:** Script kurulumu yarıda bırakmaz, uyarıyla devam
  eder; HTTP çalışır ama HTTPS olmaz. Kontrol edilecekler: DNS A kaydı bu
  VM'in public IP'sine işaret ediyor mu (yayılması zaman alabilir), 80
  portu dışarıdan açık mı, `EMAIL=...` verdiniz mi? `EMAIL` vermezseniz
  certbot hesap/bildirim e-postası kuramaz (script uyarır). Düzeltince
  scripti yeniden çalıştırın veya elle:
  `sudo certbot --nginx -d <domain> --agree-tos --email <e-posta>`.
- **8000 yanlışlıkla açıldı:** Güvenlik listesinden ve firewall'dan derhal
  kaldırın; dış erişim yalnızca nginx üzerinden olmalı.
- **Idle reclamation uyarısı:** 7 gün boyunca CPU/network/bellek <%20
  üçlüsüne takılırsa instance geri kazanılabilir. Konsoldaki kullanım
  grafiklerini ilk hafta izleyin; işe yarar gerçek kullanım (site trafiği)
  tutun, garantisi yoktur.
- **YouTube bot engeli / “Sign in to confirm you're not a bot”:** Veri
  merkezi IP'leri bot sanılabilir. Önce yt-dlp'yi güncelleyin
  (`pip install -U yt-dlp` + `systemctl restart zoink`). Bu kurulumda
  **`PROVIDER_FALLBACK=1` zaten systemd unit'inde açıktır**: yt-dlp bir
  YouTube video/ses işinde başarısız olursa backend otomatik olarak bir kez
  alternatif sağlayıcıyı dener. Bu da garanti değildir; yayın öncesi gerçek
  bir videoyla uçtan uca test edin.

---

## 9) Vercel ile ilişki

Bu kurulumdan sonra site **aynı domainde nginx üzerinden** tam fonksiyonlu
çalışır: statik ön yüz `/opt/zoink` kökünden, `/api/*` backend'den (8000)
servis edilir; kod değişikliği gerekmez (`API_BASE` aynı kökeni kullanır).
Önerilen model budur (araştırma §6, seçenek c).

- Aynı domain hem Vercel'de hem VM'de aktif olamaz: DNS A kaydı VM'i gösteriyorsa
  site VM'den gelir. Vercel deploy'u isterseniz yedek/ön yüz aynası olarak
  kalabilir (örn. kendi `*.vercel.app` adresinde test); domain'i Vercel'de
  kullanacaksanız DNS'i tersine çevirmeniz gerekir.
- Vercel statik yüklemesine kurulum scriptleri girmesin diye `.vercelignore`'a
  `deploy` satırı eklidir.
- Siteyi domainle yayınladıktan sonra GitHub repo sayfasındaki **homepage**
  alanını (Repo > Settings/About) domain adresiyle güncelleyin:
  `https://<domain>`.

---

## Hızlı özet (kontrol listesi)

1. ☐ cloud.oracle.com → Start for free; **EU home region** (varsa Frankfurt)
   seçimi **kalıcı**, acele etme.
2. ☐ Kartla kimlik doğrulama (geçici hold; PIN'li debit/sanal kart
   reddedilebilir).
3. ☐ Compute > Create instance: `zoink`, Canonical Ubuntu 24.04 AArch64,
   `VM.Standard.A1.Flex` **2 OCPU/12 GB** (“Always Free eligible” kontrolü),
   50 GB boot, public IPv4, **private key'i indir ve sakla**.
4. ☐ Kapasite hatasında farklı AD dene.
5. ☐ Güvenlik listesi: **22 (kendi IP'n), 80, 443** — **8000 kapalı**.
6. ☐ Windows'tan SSH (`ubuntu@<IP>`, OpenSSH ya da PuTTY/.ppk).
7. ☐ `sudo apt install -y git && sudo git clone https://github.com/synxeren2/zoink /opt/zoink`
8. ☐ Domain varsa DNS A kaydı → sonra tek komut:
   `cd /opt/zoink && sudo DOMAIN=<domain> EMAIL=<eposta> bash deploy/oracle-setup.sh`
9. ☐ Doğrula: `https://<domain>/api/health`, tarayıcıda site, küçük mp3 işi.
10. ☐ GitHub homepage alanını domain ile güncelle; telif iletişim adresini
    gerçek adresinizle değiştirin.
