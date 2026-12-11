"use strict";
/* zoink — YouTube indirme ön yüzü (vanilla JS)
   Backend sözleşmesi (aynı-köken API tabanı, bkz. API_BASE):
     GET  /api/health  -> { ok:true } ise sunucu hazır
     GET  /api/download?url=&format=mp4|mp3|webm&quality=1080|720|480|360&audioBitrate=320|128
   İndirme sırası: (0) "Önce sunucuyu dene" açıksa önce /api/health dene, hazırsa sunucu linkiyle indir;
   (1) tarayıcıdan doğrudan yöntem (Piped muxed sesli video / Invidious ses) — bkz. docs/alternatif-indirme.md;
   (2) kayıtlı Cobalt instance/anahtar varsa o instance, yoksa varsayılan https://api.cobalt.tools/;
   (3) olmazsa dürüst Türkçe uyarı göster. Sahte indirme yok. */

const $ = (s) => document.querySelector(s);
const els = {
  form: $("#url-form"), input: $("#url-input"), clearBtn: $("#clear-btn"), pasteBtn: $("#paste-btn"),
  submitBtn: $("#submit-btn"), urlError: $("#url-error"), loading: $("#loading"),
  result: $("#result-section"), thumb: $("#video-thumb"), thumbMode: $("#thumb-mode"),
  title: $("#video-title"), author: $("#video-author"), meta: $("#video-meta"),
  formatGrid: $("#format-grid"), selectedInfo: $("#selected-info"),
  downloadBtn: $("#download-btn"), downloadBtnText: $("#download-btn-text"), downloadNote: $("#download-note"),
  localToggle: $("#local-toggle"), changeBtn: $("#change-btn"), proxySelect: $("#proxy-select"),
  historyList: $("#history-list"), historyEmpty: $("#history-empty"), clearHistoryBtn: $("#clear-history-btn"),
  toasts: $("#toast-container"),
  queueSection: $("#queue-section"), queueList: $("#queue-list"), queueEmpty: $("#queue-empty"), queueNote: $("#queue-note"),
  bulkInput: $("#bulk-input"), bulkAddBtn: $("#bulk-add-btn"), queueStartBtn: $("#queue-start-btn"), queueAddBtn: $("#queue-add-btn"),
  playlistSection: $("#playlist-section"), playlistList: $("#playlist-list"), playlistTitle: $("#playlist-title"), playlistSummary: $("#playlist-summary"),
  playlistTruncatedNote: $("#playlist-truncated-note"), playlistSelectAllBtn: $("#playlist-select-all-btn"), playlistSelectNoneBtn: $("#playlist-select-none-btn"), playlistAddBtn: $("#playlist-add-btn"),
};

/* Not: Zoink rebrand'inde anahtarlar BİLEREK değiştirilmedi — kullanıcının kayıtlı
   ayarları/geçmişi kaybolmasın diye eski "ytindir_*" anahtarları aynen korunuyor
   (SETTINGS_KEY/HISTORY_KEY below). */
const SETTINGS_KEY = "ytindir_settings_v1";
const HISTORY_KEY = "ytindir_history_v1";
/* Aynı-köken API tabanı: sayfa http/https kökeninden servis ediliyorsa
   (backend'in kendi sunduğu sayfa ya da ters vekil arkasındaki domain)
   location.origin kullanılır; dosya:// önizlemesindeyse yerel geliştirme
   sunucusu yedeğine düşülür. Tüm istemci URL'leri bu tek sabitten türetilir. */
const API_BASE = (window.location.protocol === "http:" || window.location.protocol === "https:")
  ? window.location.origin
  : "http://localhost:8000";
const API_HEALTH = `${API_BASE}/api/health`;
const API_DOWNLOAD = `${API_BASE}/api/download`;
const API_JOBS = `${API_BASE}/api/jobs`;
const API_INFO = `${API_BASE}/api/info`;
const COBALT_API = "https://api.cobalt.tools/";
/* Tarayıcıdan doğrudan yöntem instance'ları (11 Ara 2026 canlı test; bkz. docs/alternatif-indirme.md).
   Piped: GET /streams/{videoId} -> videoStreams içinde yalnızca videoOnly===false (sesli/muxed) akımlar kullanılır.
   Invidious: GET /api/v1/videos/{videoId} -> ses için adaptiveFormats (audio/*), video için yalnızca formatStreams (muxed). */
const PIPED_DUCKS_HOST = "https://pipedapi.ducks.party";
const PIPED_COFFEE_HOST = "https://api.piped.private.coffee";
const PIPED_API_HOSTS = [PIPED_DUCKS_HOST, PIPED_COFFEE_HOST];
const INVIDIOUS_API_HOSTS = ["https://yt.chocolatemoo53.com"];
const DIRECT_TIMEOUT_MS = 15000;
/* Hız kapısı sabitleri: önce her host küçük Range isteğiyle ölçülür (probe),
   en hızlı hosttan başlanır; indirme sırasında pencere hızı eşiğin altına düşerse
   o host abort edilip sıradakine geçilir (yarım blob asla kaydedilmez). */
const DIRECT_PROBE_BYTES = 512 * 1024;
const DIRECT_PROBE_TIMEOUT_MS = 8000;
const SPEED_MIN_KBPS = 150;
const SPEED_CHECK_AFTER_BYTES = 512 * 1024;
const SPEED_WINDOW_MS = 1500;
const DEFAULT_SETTINGS = { quality: "1080", audioFormat: "mp3", audioBitrate: "320", filenamePattern: "{title}.{ext}", useLocal: false, cobaltApi: "", cobaltKey: "", proxyMethod: "auto", subtitleLang: "tr.*,en.*" };
/* Altyazı dili seçenekleri (sabit varsayılanlar; eski kayıtlar loadSettings'de birleştirilir). */
const SUBTITLE_LANGS = ["tr.*,en.*", "tr.*", "en.*"];
const SUBTITLE_LANG_LABELS = { "tr.*,en.*": "Türkçe+İngilizce", "tr.*": "Türkçe", "en.*": "İngilizce" };
function normalizeSubtitleLang(v) { return SUBTITLE_LANGS.includes(v) ? v : "tr.*,en.*"; }
function subtitleLangLabel(lang) { return SUBTITLE_LANG_LABELS[normalizeSubtitleLang(lang)] || "Türkçe+İngilizce"; }
/* İndirme yolu (proxy) seçici değerleri — tekil indirme içindir; kuyruk öğeleri ekleme anındaki seçimi
   snapshot'lar ve yalnızca provider snapshot'ı job'da etki eder (forceProvider), diğerleri normal sunucu job gider.
   auto: sunucu(toggle/health varsa) -> tarayıcı-doğrudan (probe ile en hızlı host) -> Cobalt instance -> varsayılan Cobalt.
   provider: sunucu üzerinden yalnızca alternatif sağlayıcı yolu (yt-dlp atlanır; yalnızca YouTube video/ses).
   Tekil değerler zincirdeki diğerlerine DÜŞMEZ; hata olursa nedenini + otomatik moda alma ipucunu gösterir. */
const PROXY_METHODS = {
  auto: { label: "Otomatik (hepsini dene)" },
  local: { label: "Sunucu (yt-dlp)" },
  provider: { label: "Alternatif sağlayıcı (yedek yol)" },
  "piped-ducks": { label: "Piped · ducks.party" },
  "piped-coffee": { label: "Piped · private.coffee" },
  invidious: { label: "Invidious (ses ağırlıklı)" },
  cobalt: { label: "Cobalt" },
};
function normalizeProxyMethod(v) { return Object.prototype.hasOwnProperty.call(PROXY_METHODS, v) ? v : "auto"; }
function proxyLabel(v) { return PROXY_METHODS[normalizeProxyMethod(v)].label; }

let settings = loadSettings();
let current = null; // { id, url, title, author, thumb }
let currentMode = "auto";
let selectedFormat = null;
let currentPlaylist = null; // { id, title, entries:[{id,title,duration,url}], truncated, url }

/* ---------------- Kayıtlı ayarlar & geçmiş (localStorage) ---------------- */
/* Ayarlar arayüzü kaldırıldı: değerler DEFAULT_SETTINGS'ten sabitlenir.
   loadSettings eski localStorage kayıtlarını MERGE etmeye devam eder —
   önceden girilmiş cobaltApi/cobaltKey (ve quality/useLocal/proxyMethod vb.)
   sessizce geçerli kalır; kod bunları settings üzerinden okur. */
function loadSettings() {
  try {
    const merged = { ...DEFAULT_SETTINGS, ...(JSON.parse(localStorage.getItem(SETTINGS_KEY)) || {}) };
    merged.subtitleLang = normalizeSubtitleLang(merged.subtitleLang);
    merged.proxyMethod = normalizeProxyMethod(merged.proxyMethod);
    return merged;
  }
  catch { return { ...DEFAULT_SETTINGS }; }
}
function saveSettings(s) { settings = s; try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); } catch {} }
function loadHistory() {
  try { const h = JSON.parse(localStorage.getItem(HISTORY_KEY)); return Array.isArray(h) ? h : []; } catch { return []; }
}
function saveHistory(h) { try { localStorage.setItem(HISTORY_KEY, JSON.stringify(h.slice(0, 30))); } catch {} renderHistory(); }
function addToHistory(item) {
  const h = loadHistory().filter((x) => x.id !== item.id);
  h.unshift({ ...item, ts: Date.now() });
  saveHistory(h);
}
function renderHistory() {
  const h = loadHistory();
  els.historyEmpty.hidden = h.length > 0;
  els.historyList.innerHTML = "";
  h.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button"; btn.className = "history-item";
    btn.setAttribute("aria-label", "Geçmişten aç: " + (item.title || item.id));
    const img = document.createElement("img");
    // Faz 3: kayıtta thumb varsa onu kullan (YouTube dışı siteler); eski
    // kayıtlar (thumb'sız) ytimg şablonuyla aynen çalışmaya devam eder.
    img.src = item.thumb ? item.thumb : `https://i.ytimg.com/vi/${item.id}/hqdefault.jpg`;
    img.alt = ""; img.loading = "lazy";
    img.onerror = () => { img.style.opacity = ".35"; };
    const mid = document.createElement("div");
    const t = document.createElement("div"); t.className = "h-title"; t.textContent = item.title || "Video bulundu";
    const s = document.createElement("div"); s.className = "h-sub";
    s.textContent = `${item.author || ""} · ${new Date(item.ts).toLocaleString("tr-TR")}`;
    mid.append(t, s); btn.append(img, mid);
    btn.addEventListener("click", () => { els.input.value = item.url; onAnalyze(item.url); });
    els.historyList.appendChild(btn);
  });
}

/* ---------------- Toast ---------------- */
function toast(msg, type = "ok", ms = 4200) {
  const el = document.createElement("div");
  el.className = "toast" + (type !== "ok" ? " " + type : "");
  el.innerHTML = `<span aria-hidden="true">${type === "err" ? "⛔" : type === "warn" ? "⚠️" : "✅"}</span>`;
  const span = document.createElement("span"); span.textContent = msg; el.appendChild(span);
  els.toasts.appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 320); }, ms);
}

/* ---------------- YouTube URL ayrıştırma ---------------- */
function parseYouTubeUrl(raw) {
  if (!raw || typeof raw !== "string") return null;
  const text = raw.trim();
  if (!text) return null;
  if (/^[A-Za-z0-9_-]{11}$/.test(text)) return { id: text, playlistId: null, url: `https://www.youtube.com/watch?v=${text}` };
  let u;
  try { u = new URL(/^https?:\/\//i.test(text) ? text : "https://" + text); } catch { return null; }
  const host = u.hostname.replace(/^www\./, "").replace(/^m\./, "").toLowerCase();
  const idRe = /^[A-Za-z0-9_-]{11}$/;
  // Faz 2: liste (playlist) tespiti — watch?v=..&list=.. ve salt playlist?list=.. URL'leri.
  const listRaw = u.searchParams.get("list");
  const playlistId = listRaw && /^[A-Za-z0-9_-]+$/.test(listRaw) ? listRaw : null;
  let id = null;
  if (host === "youtube.com" || host === "music.youtube.com" || host === "youtube-nocookie.com") {
    if (u.pathname === "/watch") { const v = u.searchParams.get("v"); if (v && idRe.test(v)) id = v; }
    else if (u.pathname === "/playlist") { /* salt playlist: video id yok, playlistId yeterli */ }
    else { const m = u.pathname.match(/^\/(shorts|live|embed|v)\/([A-Za-z0-9_-]{11})/); if (m) id = m[2]; }
  } else if (host === "youtu.be") {
    const m = u.pathname.match(/^\/([A-Za-z0-9_-]{11})/);
    if (m) id = m[1];
  }
  if (!id && !playlistId) return null;
  if (!id) return { id: null, playlistId, url: `https://www.youtube.com/playlist?list=${encodeURIComponent(playlistId)}` };
  return { id, playlistId, url: `https://www.youtube.com/watch?v=${id}` };
}
const isYouTube = (t) => !!parseYouTubeUrl(t);
/* Faz 3 çoklu site: YouTube dışı ama analiz edilebilecek URL mi?
   http/https şemalıysa aynen, şemasız host/yol ise https eklenmiş hâliyle
   backend /api/info'ya gönderilir (backend şema zorunlu ister). */
function genericCandidateUrl(raw) {
  if (!raw || typeof raw !== "string") return null;
  const text = raw.trim();
  if (!text || /\s/.test(text)) return null;
  if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(text) && !/^https?:\/\//i.test(text)) return null; // ftp: vb. desteklenmez
  try {
    const u = new URL(/^https?:\/\//i.test(text) ? text : "https://" + text.replace(/^\/\//, ""));
    if (!u.hostname || !u.hostname.includes(".")) return null;
    return u.href;
  } catch { return null; }
}
const looksLikeGenericUrl = (t) => !!genericCandidateUrl(t);
const isGenericSite = () => !!(current && current.isYouTube === false);
function jobKindWord(kind) {
  if (kind === "audio") return "SES";
  if (kind === "subtitle") return "ALTYAZI";
  if (kind === "thumbnail") return "KAPAK";
  return "VİDEO";
}

/* ---------------- Formatlar ---------------- */
function buildFormats() {
  const q = settings.quality || "1080";
  const af = settings.audioFormat || "mp3";
  const video = [
    { key: "mp4-1080", ext: "MP4", kind: "video", quality: "1080", label: "1080p · Full HD" },
    { key: "mp4-720", ext: "MP4", kind: "video", quality: "720", label: "720p · HD" },
    { key: "mp4-480", ext: "MP4", kind: "video", quality: "480", label: "480p" },
    { key: "mp4-360", ext: "MP4", kind: "video", quality: "360", label: "360p" },
    { key: "webm-1080", ext: "WEBM", kind: "video", quality: "1080", label: "1080p · WebM" },
    { key: "webm-720", ext: "WEBM", kind: "video", quality: "720", label: "720p · WebM" },
  ];
  const audio = [
    { key: `audio-${af}-320`, ext: af.toUpperCase(), kind: "audio", label: `${settings.audioBitrate} kbps ses`, bitrate: settings.audioBitrate, audioFormat: af },
    { key: `audio-${af}-128`, ext: af.toUpperCase(), kind: "audio", label: "128 kbps ses", bitrate: "128", audioFormat: af },
  ];
  const subtitle = [
    { key: "subtitle", ext: "SRT", kind: "subtitle", label: `Altyazı (${subtitleLangLabel(settings.subtitleLang)})`, subtitleLang: normalizeSubtitleLang(settings.subtitleLang) },
  ];
  const thumbnail = [
    { key: "thumbnail", ext: "JPG", kind: "thumbnail", label: "Kapak görseli" },
  ];
  const list = currentMode === "audio" ? audio
    : currentMode === "video" ? video
    : currentMode === "subtitle" ? subtitle
    : currentMode === "thumbnail" ? thumbnail
    : [...video, ...audio];
  let def;
  if (currentMode === "audio") def = list.find((f) => f.bitrate === settings.audioBitrate) || list[0];
  else if (currentMode === "subtitle" || currentMode === "thumbnail") def = list[0];
  else def = list.find((f) => f.kind === "video" && f.quality === q && f.ext === "MP4") || list[0];
  return { list, def };
}
function renderFormats() {
  const { list, def } = buildFormats();
  selectedFormat = def;
  els.formatGrid.innerHTML = "";
  list.forEach((f) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "format-card" + (f.kind === "audio" ? " audio" : f.kind === "subtitle" ? " subtitle" : f.kind === "thumbnail" ? " thumbnail" : "") + (f === def ? " selected" : "");
    card.setAttribute("role", "radio"); card.setAttribute("aria-checked", f === def ? "true" : "false");
    card.setAttribute("aria-label", `${f.ext} ${f.label}`);
    card.innerHTML = `<span class="fc-check" aria-hidden="true">✓</span>
      <span class="fc-top"><span class="fc-ext">${f.ext}</span><span class="fc-kind">${jobKindWord(f.kind)}</span></span>
      <span class="fc-quality">${f.label}</span>`;
    card.addEventListener("click", () => selectFormat(f, card));
    els.formatGrid.appendChild(card);
  });
  updateSelectedInfo();
}
function selectFormat(f, cardEl) {
  selectedFormat = f;
  els.formatGrid.querySelectorAll(".format-card").forEach((c) => { c.classList.remove("selected"); c.setAttribute("aria-checked", "false"); });
  if (cardEl) { cardEl.classList.add("selected"); cardEl.setAttribute("aria-checked", "true"); }
  updateSelectedInfo();
}
function updateSelectedInfo() {
  if (!selectedFormat) return;
  const f = selectedFormat;
  /* Kind'e göre dallan: subtitle/thumbnail kartlarında quality alanı YOK;
     f.quality+"p" bunlarda "undefinedp" üretirdi. */
  const kindWord = jobKindWord(f.kind);
  els.selectedInfo.textContent = `${kindWord} · ${f.ext} · ${f.label}`;
  if (f.kind === "subtitle") els.downloadBtnText.textContent = "İNDİR — SRT Altyazı";
  else if (f.kind === "thumbnail") els.downloadBtnText.textContent = "İNDİR — JPG Kapak";
  else if (f.kind === "audio") els.downloadBtnText.textContent = `İNDİR (${kindWord}) — ${f.ext} ${f.label}`;
  else els.downloadBtnText.textContent = `İNDİR (${kindWord}) — ${f.ext} ${f.quality + "p"}`;
  els.thumbMode.textContent = kindWord;
}

/* ---------------- Analiz ---------------- */
function showUrlError(msg) {
  els.urlError.textContent = msg; els.urlError.hidden = !msg;
  if (msg) els.input.focus();
}
async function fetchMeta(url) {
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 6000);
    const r = await fetch(`https://noembed.com/embed?url=${encodeURIComponent(url)}`, { signal: ctrl.signal });
    clearTimeout(t);
    if (!r.ok) throw new Error("noembed " + r.status);
    const j = await r.json();
    return { title: j.title || "Video bulundu", author: j.author_name || "" };
  } catch { return { title: "Video bulundu", author: "" }; }
}
/* Sonuç kartını `current` üzerinden boyar (YouTube + generic ortak yolu).
   YouTube'da maxres->hqdefault fallback korunur; generic'de thumb yoksa
   kırık görsel yerine soluk yer tutucu gösterilir. */
function presentCurrentResult(metaLine) {
  els.thumb.style.opacity = "";
  delete els.thumb.dataset.fallback;
  if (current && current.thumb) {
    if (current.isYouTube === false) {
      els.thumb.onerror = () => { els.thumb.onerror = null; els.thumb.style.opacity = ".35"; };
    } else {
      els.thumb.onerror = () => {
        if (!els.thumb.dataset.fallback) { els.thumb.dataset.fallback = "1"; els.thumb.src = `https://i.ytimg.com/vi/${current.id}/hqdefault.jpg`; }
        else { els.thumb.onerror = null; els.thumb.style.opacity = ".35"; }
      };
    }
    els.thumb.src = current.thumb;
  } else {
    els.thumb.onerror = null;
    els.thumb.removeAttribute("src");
    els.thumb.style.opacity = ".35";
  }
  els.title.textContent = current.title || "Video bulundu";
  els.author.textContent = current.author || "Kanal bilgisi alınamadı — video yine de indirilebilir";
  els.meta.textContent = metaLine || "";
  renderFormats();
  els.loading.hidden = true;
  els.result.hidden = false;
  els.submitBtn.disabled = false;
  els.downloadNote.textContent = ""; els.downloadNote.classList.remove("err");
  addToHistory({ id: current.id, url: current.url, title: current.title, author: current.author, thumb: current.thumb || "" });
  toast("Video bulundu. Format seçip İNDİR'e basın.");
  els.downloadBtn.focus({ preventScroll: true });
}
/* Faz 3: YouTube dışı URL backend /api/info ile analiz edilir (health + timeout).
   Başarıda true döner ve sonuç kartını açar; playlist ise seçim paneline gider. */
async function tryGenericAnalyze(raw) {
  const candidateUrl = genericCandidateUrl(raw);
  if (!candidateUrl) return false;
  if (!(await checkServer())) return false;
  const info = await fetchBackendInfo(candidateUrl, 20000);
  if (!info || typeof info !== "object") return false;
  if (info.type === "playlist" && Array.isArray(info.entries) && info.entries.length) {
    els.input.value = candidateUrl;
    els.clearBtn.hidden = false;
    els.result.hidden = true;
    current = null;
    showPlaylist(info, { playlistId: info.id || null, url: candidateUrl });
    toast(`Playlist bulundu: ${info.title || "Playlist"} (${info.entries.length} öğe). Seçim yapıp "Seçilenleri kuyruğa ekle"ye basın.`);
    els.playlistAddBtn.focus({ preventScroll: true });
    return true;
  }
  if (info.type && info.type !== "video") return false;
  if (!info.id && !info.title && !info.thumbnail) return false;
  current = { id: info.id, url: info.webpageUrl || candidateUrl, title: info.title || "Video bulundu", author: info.uploader || info.channel || "", thumb: info.thumbnail || "", isYouTube: false, duration: info.duration };
  els.input.value = candidateUrl;
  els.clearBtn.hidden = false;
  els.result.hidden = true;
  els.playlistSection.hidden = true;
  currentPlaylist = null;
  const dur = formatDuration(current.duration);
  presentCurrentResult(dur ? `Süre: ${dur}` : (current.id ? `Video ID: ${current.id}` : ""));
  return true;
}
async function onAnalyze(rawText) {
  const raw = (rawText ?? els.input.value).trim();
  showUrlError("");
  const parsed = parseYouTubeUrl(raw);
  if (!parsed) {
    // Faz 3: YouTube değilse önce sunucudan /api/info dene (çoklu site).
    els.result.hidden = true;
    els.playlistSection.hidden = true;
    els.loading.hidden = false;
    els.submitBtn.disabled = true;
    els.clearBtn.hidden = false;
    let genericOk = false;
    try { genericOk = await tryGenericAnalyze(raw); } catch { genericOk = false; }
    els.loading.hidden = true;
    els.submitBtn.disabled = false;
    if (genericOk) return;
    current = null;
    const baseMsg = raw && /^https?:\/\//i.test(raw)
      ? "Bu bir YouTube bağlantısı gibi görünmüyor. watch, youtu.be, Shorts veya music.youtube.com linki yapıştırın."
      : "Geçersiz YouTube linki. Örnek: https://www.youtube.com/watch?v=... veya https://youtu.be/...";
    showUrlError(baseMsg + " Not: YouTube dışı linkler sunucu üzerinden (yt-dlp) analiz edilir; sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin ya da site desteklenmiyor olabilir.");
    toast("Link analiz edilemedi. YouTube linkini kontrol edin; YouTube dışı siteler için sunucu şu an ulaşılamıyor olabilir, biraz sonra tekrar deneyin.", "err");
    return;
  }
  // Faz 2: URL'de list param varsa önce backend /api/info ile playlist mi bak.
  // Playlistse seçim paneli açılır; değilse/y sunucu yoksa v= varsa eski tekil akışa düşülür.
  if (parsed.playlistId) {
    const listUrl = parsed.id ? `https://www.youtube.com/watch?v=${parsed.id}&list=${parsed.playlistId}` : parsed.url;
    els.input.value = listUrl;
    els.clearBtn.hidden = false;
    els.result.hidden = true;
    els.playlistSection.hidden = true;
    els.loading.hidden = false;
    els.submitBtn.disabled = true;
    const info = await fetchBackendInfo(listUrl, 20000);
    if (info && info.type === "playlist" && Array.isArray(info.entries) && info.entries.length) {
      els.loading.hidden = true;
      els.submitBtn.disabled = false;
      showPlaylist(info, parsed);
      toast(`Playlist bulundu: ${info.title || "Playlist"} (${info.entries.length} öğe). Seçim yapıp "Seçilenleri kuyruğa ekle"ye basın.`);
      els.playlistAddBtn.focus({ preventScroll: true });
      return;
    }
    if (!parsed.id) {
      els.loading.hidden = true;
      els.submitBtn.disabled = false;
      const msg = "Playlist bilgisi alınamadı. Playlist/kuyruk sunucu üzerinden çalışır; sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin. Tek video linki de yapıştırabilirsiniz.";
      showUrlError(msg);
      toast(msg, "err", 9000);
      return;
    }
    // v= parametresi var: aşağıda eski tekil-video akışına düşülür.
  }
  els.input.value = parsed.url;
  els.clearBtn.hidden = false;
  els.result.hidden = true;
  els.playlistSection.hidden = true;
  currentPlaylist = null;
  els.loading.hidden = false;
  els.submitBtn.disabled = true;

  const meta = await fetchMeta(parsed.url);
  current = { id: parsed.id, url: parsed.url, title: meta.title, author: meta.author, thumb: `https://i.ytimg.com/vi/${parsed.id}/maxresdefault.jpg`, isYouTube: true, duration: null };
  presentCurrentResult(`Video ID: ${parsed.id}`);
}

/* ---------------- İndirme (backend sözleşmesi) ---------------- */
function setDownloading(on) {
  els.downloadBtn.disabled = on;
  if (on) els.downloadBtnText.textContent = "İNDİRİLİYOR...";
  else if (selectedFormat) updateSelectedInfo();
}
async function checkServer() {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 2500);
  try {
    const r = await fetch(API_HEALTH, { signal: ctrl.signal });
    if (!r.ok) return false;
    const j = await r.json().catch(() => ({}));
    return j.ok === true;
  } catch { return false; } finally { clearTimeout(t); }
}
function backendDownloadUrl(f, opts) {
  const params = new URLSearchParams({
    url: current.url,
    format: f.kind === "audio" ? (f.audioFormat === "mp3" ? "mp3" : f.audioFormat) : f.ext.toLowerCase(),
    quality: f.kind === "audio" ? (settings.quality || "1080") : f.quality,
    audioBitrate: f.kind === "audio" ? (f.bitrate || "320") : (settings.audioBitrate || "320"),
  });
  // Geriye uyumlu genişleme: opts verilmezse mevcut URL aynen korunur.
  if (opts && opts.onlyProvider) params.set("onlyProvider", "1");
  return `${API_DOWNLOAD}?${params.toString()}`;
}
async function downloadViaBackend(f, opts) {
  const link = backendDownloadUrl(f, opts);
  const res = await fetch(link);
  if (!res.ok) {
    let msg = `Sunucu hata döndü (${res.status}).`;
    try { const j = await res.json(); if (j.error) msg = j.error; } catch {}
    throw new Error(msg);
  }
  const blob = await res.blob();
  const a = document.createElement("a");
  const objectUrl = URL.createObjectURL(blob);
  let filename = `${(current.title || current.id).replace(/[\\/:*?"<>|]/g, " ").trim() || current.id}.${f.kind === "audio" ? (f.audioFormat || "mp3") : f.ext.toLowerCase()}`;
  const cd = res.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename\*?=(?:UTF-8''|")?([^";]+)/i);
  if (m) { try { filename = decodeURIComponent(m[1].replace(/"/g, "")); } catch {} }
  a.href = objectUrl; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 4000);
}
/* Faz 3: format + url -> POST /api/jobs gövdesi (tekil indirme + kuyruk paylaşır). */
function jobPayloadForFormat(f, url) {
  const fmt = f || {};
  if (fmt.kind === "subtitle") {
    return { url, kind: "subtitle", subtitleLang: fmt.subtitleLang || settings.subtitleLang || "tr.*,en.*" };
  }
  if (fmt.kind === "thumbnail") {
    return { url, kind: "thumbnail" };
  }
  if (fmt.kind === "audio") {
    return { url, kind: "audio", format: "mp3", quality: String(fmt.quality || settings.quality || "720"), audioBitrate: String(fmt.bitrate || settings.audioBitrate || "320") };
  }
  return { url, kind: "video", format: String(fmt.ext || "mp4").toLowerCase(), quality: String(fmt.quality || settings.quality || "720"), audioBitrate: String(fmt.bitrate || settings.audioBitrate || "320") };
}
/* Faz 3: tekil job indirme — POST /api/jobs, polling ile ready olunca
   job download linkini tetikler. Kuyruk polling mantığının tekil sürümü. */
async function downloadViaJob(payload, onProgress) {
  const ctrl = new AbortController();
  const tPost = setTimeout(() => ctrl.abort(), 15000);
  let created;
  try {
    const r = await fetch(API_JOBS, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(payload),
      signal: ctrl.signal,
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error((j && j.error) || `Sunucu hata döndü (${r.status}).`);
    created = j;
  } catch (e) {
    if (e.name === "AbortError") throw new Error("Sunucuya iş gönderilirken zaman aşımı oldu.");
    throw e;
  } finally { clearTimeout(tPost); }
  if (!created.id) throw new Error("Sunucu iş kimliği döndürmedi.");
  const jobId = created.id;
  const deadline = Date.now() + 15 * 60 * 1000;
  for (;;) {
    const ctrl2 = new AbortController();
    const tGet = setTimeout(() => ctrl2.abort(), 5000);
    let job;
    try {
      const r = await fetch(`${API_JOBS}/${encodeURIComponent(jobId)}`, { signal: ctrl2.signal, headers: { "Accept": "application/json" } });
      const j = await r.json().catch(() => ({}));
      if (r.status === 404) throw new Error("İş sunucuda bulunamadı (süresi dolmuş olabilir). Tekrar deneyin.");
      if (!r.ok) throw new Error((j && j.error) || `Sunucu hata döndü (${r.status}).`);
      job = j;
    } catch (e) {
      if (e.name === "AbortError") { job = null; } else throw e;
    } finally { clearTimeout(tGet); }
    if (job) {
      if (typeof onProgress === "function") { try { onProgress(job); } catch {} }
      if (job.status === "ready") {
        const a = document.createElement("a");
        a.href = `${API_JOBS}/${encodeURIComponent(jobId)}/download`;
        if (job.filename) a.download = job.filename;
        document.body.appendChild(a); a.click(); a.remove();
        return { jobId, filename: job.filename || null, title: job.title || null };
      }
      if (job.status === "error") throw new Error(job.error || "Sunucu işi hata verdi.");
      if (job.status === "cancelled") throw new Error("İş iptal edildi.");
    }
    if (Date.now() > deadline) throw new Error("İndirme zaman aşımına uğradı (sunucu işi 15 dakika içinde bitmedi).");
    await new Promise((resolve) => setTimeout(resolve, 800));
  }
}
function failBackendJobPath(prefixNote, detail) {
  setDownloading(false);
  const msg = `${prefixNote} ${detail}`;
  els.downloadNote.textContent = msg;
  els.downloadNote.classList.add("err");
  toast(msg, "err", 9000);
}
async function downloadViaCobalt(f) {
  // Güncel Cobalt şeması (docs/cobalt-api.md): downloadMode auto|audio|mute — burada yalnızca auto/audio gönderilir, "mute" (sessiz video) ASLA gönderilmez.
  // videoQuality/audioBitrate string olmalı, şema strict olduğu için yalnızca geçerli alanlar gönderilir.
  const apiRaw = (settings.cobaltApi || "").trim() || COBALT_API;
  const apiBase = apiRaw.endsWith("/") ? apiRaw : apiRaw + "/";
  const body = {
    url: current.url,
    downloadMode: f.kind === "audio" ? "audio" : "auto",
    videoQuality: String(f.kind === "video" ? f.quality : (settings.quality || "1080")),
    youtubeVideoCodec: "h264",
    youtubeVideoContainer: (f.ext || "").toLowerCase() === "webm" ? "webm" : "auto",
    filenameStyle: "basic",
  };
  if (f.kind === "audio") {
    const af = f.audioFormat || settings.audioFormat || "mp3";
    body.audioFormat = ["mp3", "ogg", "wav", "opus", "best"].includes(af) ? af : "best";
    body.audioBitrate = String(f.bitrate || settings.audioBitrate || "320");
  }
  const headers = { "Accept": "application/json", "Content-Type": "application/json" };
  if (settings.cobaltKey && settings.cobaltKey.trim()) headers["Authorization"] = "Api-Key " + settings.cobaltKey.trim();
  const res = await fetch(apiBase, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  const j = await res.json().catch(() => ({}));
  if (j.status === "tunnel" || j.status === "redirect") {
    if (!j.url) throw new Error("Cobalt yanıt verdi ama indirilecek URL içermiyordu.");
    window.open(j.url, "_blank", "noopener");
    return;
  }
  if (j.status === "picker") {
    const items = Array.isArray(j.picker) ? j.picker : [];
    const target = (items.find((p) => p.type === "video") || items[0] || {}).url;
    if (!target) throw new Error("Cobalt birden fazla öğe döndürdü ama açılacak öğe bulunamadı; sunucuyu deneyin.");
    window.open(target, "_blank", "noopener");
    return;
  }
  if (j.status === "local-processing") {
    throw new Error("Cobalt bu isteği tarayıcıda birleştirme (local-processing) modunda döndürdü; bu sitede yalnızca sunucu (yt-dlp) yolu destekleniyor.");
  }
  if (j.status === "error" || j.error) {
    const code = String((j.error && (j.error.code || j.error)) || j.text || "");
    if (code.includes("auth")) throw new Error(`Cobalt instance'ı kimlik doğrulama istiyor (Turnstile/API-Key, kod: ${code}). Sunucu yolunu deneyin.`);
    throw new Error(`Cobalt API reddetti (${code || res.status}). API anahtarı gereksinimi veya hız sınırı olabilir; sunucu yolunu deneyin.`);
  }
  throw new Error("Cobalt API beklenmeyen bir yanıt döndü.");
}
/* ---------------- Tarayıcıdan doğrudan indirme (Piped / Invidious) ----------------
   SESSİZ VİDEO ÖNLEMİ: Video isteğinde ASLA video-only (sessiz) akım seçilmez.
   - Piped: yalnızca videoOnly===false + mimeType=video/* + itag!==-1 ve LBRY/HLS olmayan akımlar (ör. itag 18, 360p muxed).
   - Invidious: video yalnızca formatStreams (progressive/muxed) alanından ve yalnızca type içinde hem video hem ses codec'i
     (ör. avc1 + mp4a) varsa alınır; adaptiveFormats içindeki video/* akımlar video-only olduğu için video indirmesinde KULLANILMAZ.
   - Ses isteğinde yalnızca audio/* akımlar kullanılır.
   Katı koruma: seçilen adayın MIME türü istenen kind ile uyuşmazsa o host hata sayılır (assertKindMatches).
   Video için muxed bulunamazsa ses dosyası indirilip başarı gösterilmez; hata verilir.
   İstenen kalitede muxed yoksa en yüksek muxed kalite seçilir ve kullanıcıya toast ile bildirilir.
   Hız: hostlar önce Range probe ile ölçülür (en hızlıdan başlanır), indirme sırasında hız kapısı
   (SPEED_MIN_KBPS) altına düşen host abort edilir ve sıradaki denenir; ilerleme downloadNote'a yazılır.
   window.open fallback'i yalnızca tüm hostlar tükendiğinde tek seferlik en son adayla yapılır. */
async function fetchJsonTimeout(url, ms = DIRECT_TIMEOUT_MS) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), ms);
  try {
    const r = await fetch(url, { signal: ctrl.signal, headers: { "Accept": "application/json" } });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } finally { clearTimeout(t); }
}
function directBaseName(ext) {
  const base = (current.title || current.id).replace(/[\\/:*?"<>|]/g, " ").trim() || current.id;
  return `${base}.${ext}`;
}
function streamHeight(s) {
  const m = String((s && (s.quality || s.resolution)) || "").match(/^(\d{3,4})p/);
  if (m) return parseInt(m[1], 10);
  const h = parseInt(s && s.height, 10);
  return Number.isFinite(h) && h > 0 ? h : 0;
}
function pickByHeight(list, wanted) {
  const sorted = [...list].sort((a, b) => streamHeight(b) - streamHeight(a));
  return sorted.find((x) => streamHeight(x) === wanted) || sorted[0] || null;
}
function bitrateKbps(s) {
  // Bazı API'ler bitrate'i kbps (örn. 128), bazıları bps (örn. 130677) verir; karşılaştırma öncesi kbps'e normalize et.
  const b = parseInt(s && s.bitrate, 10) || 0;
  return b > 10000 ? Math.round(b / 1000) : b;
}
function pickClosestBitrate(list, wanted) {
  const pool = [...list];
  pool.sort((a, b) => Math.abs(bitrateKbps(a) - wanted) - Math.abs(bitrateKbps(b) - wanted));
  return pool[0] || null;
}
function assertKindMatches(mime, kind) {
  // Katı koruma: video isteğinde audio/*, ses isteğinde video/* aday o host için hata sayılır.
  const m = String(mime || "").toLowerCase();
  const prefix = kind === "audio" ? "audio/" : "video/";
  if (!m.startsWith(prefix)) throw new Error(`tür uyuşmazlığı (istenen ${kind}, gelen MIME: ${m || "yok"})`);
}
const shortHost = (h) => String(h || "").replace("https://", "");
function isPipedMuxedVideo(s) {
  if (!s || !s.url || s.videoOnly !== false) return false;
  if (!/^video\//.test(s.mimeType || "")) return false;
  if (s.format === "HLS" || String(s.quality || "").startsWith("LBRY")) return false;
  if (s.itag === -1 || s.itag === "-1") return false;
  return true;
}
function isInvidiousMuxedVideo(s) {
  if (!s || !s.url) return false;
  const t = String(s.type || "");
  // Progressive (muxed) formatta hem görüntü hem ses codec'i tek type içinde yer alır (ör. avc1... + mp4a...).
  return /^video\//.test(t) && /(avc1|vp09|vp9|av01)/.test(t) && /(mp4a|opus)/.test(t);
}
async function probeStreamSpeed(url, hostLabel, mimePrefix) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), DIRECT_PROBE_TIMEOUT_MS);
  const started = performance.now();
  let received = 0;
  try {
    const res = await fetch(url, { signal: ctrl.signal, headers: { "Range": `bytes=0-${DIRECT_PROBE_BYTES - 1}` } });
    if (!res.ok && res.status !== 206) throw new Error(`probe HTTP ${res.status}`);
    const ct = (res.headers.get("content-type") || "").toLowerCase();
    if (mimePrefix && ct && !ct.startsWith(mimePrefix)) throw new Error(`probe tür uyuşmazlığı: ${ct}`);
    const reader = res.body && res.body.getReader ? res.body.getReader() : null;
    if (!reader) {
      const buf = await res.arrayBuffer();
      received = buf.byteLength;
    } else {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        received += value.length;
        if (received >= DIRECT_PROBE_BYTES) break;
      }
      try { await reader.cancel(); } catch {}
    }
    clearTimeout(t);
    const secs = Math.max((performance.now() - started) / 1000, 0.001);
    return { hostLabel, ok: received > 0, kbps: Math.round((received / 1024) / secs), bytes: received };
  } catch (e) {
    clearTimeout(t);
    return { hostLabel, ok: false, kbps: 0, bytes: received, error: e.name === "AbortError" ? "probe zaman aşımı" : e.message };
  }
}
async function saveStreamViaBlob(url, filename, mimePrefix, hostLabel) {
  const ctrl = new AbortController();
  let gateAborted = false;
  const res = await fetch(url, { signal: ctrl.signal });
  if (!res.ok) throw new Error(`stream HTTP ${res.status}`);
  const ct = (res.headers.get("content-type") || "").toLowerCase();
  // Katı kapı: içerik tipi doğrulanamıyor veya beklenen türle uyuşmuyorsa bu host hata sayılır, dosya kaydedilmez.
  if (mimePrefix && (!ct || !ct.startsWith(mimePrefix))) throw new Error(`tür uyuşmazlığı: beklenen ${mimePrefix}*, gelen ${ct || "yok"}`);
  if (!res.body || !res.body.getReader) {
    const blob = await res.blob();
    if (!blob.size) throw new Error("boş dosya döndü");
    if (mimePrefix && !String(blob.type || "").toLowerCase().startsWith(mimePrefix)) throw new Error(`tür uyuşmazlığı: ${blob.type || "yok"}`);
    const a = document.createElement("a");
    const objectUrl = URL.createObjectURL(blob);
    a.href = objectUrl; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 4000);
    return { via: "blob", bytes: blob.size, kbps: null };
  }
  const total = parseInt(res.headers.get("content-length"), 10) || 0;
  const reader = res.body.getReader();
  const chunks = [];
  let received = 0;
  const started = performance.now();
  let winStart = started, winBytes = 0, lastUi = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value); received += value.length; winBytes += value.length;
      const now = performance.now();
      if (received >= SPEED_CHECK_AFTER_BYTES && now - winStart >= SPEED_WINDOW_MS) {
        const winKbps = (winBytes / 1024) / Math.max((now - winStart) / 1000, 0.001);
        if (winKbps < SPEED_MIN_KBPS) {
          gateAborted = true;
          ctrl.abort();
          throw new Error(`hız kapısı: ~${Math.round(winKbps)} KB/s < ${SPEED_MIN_KBPS} KB/s (${hostLabel} yavaş, sıradaki host deneniyor)`);
        }
        winStart = now; winBytes = 0;
      }
      if (now - lastUi >= 300) {
        lastUi = now;
        const secs = Math.max((now - started) / 1000, 0.001);
        const kbps = Math.round((received / 1024) / secs);
        const pct = total ? Math.round((received / total) * 100) : null;
        els.downloadNote.textContent = `İndiriliyor${pct !== null ? ` (%${pct})` : ""}: ${(received / 1048576).toFixed(1)} MB · ~${kbps} KB/s (${hostLabel})`;
      }
    }
  } catch (e) {
    try { await reader.cancel(); } catch {}
    throw e; // yarım blob asla kaydedilmez
  }
  if (!received) throw new Error("boş dosya döndü");
  const blob = new Blob(chunks, { type: (ct.split(";")[0] || "").trim() });
  const a = document.createElement("a");
  const objectUrl = URL.createObjectURL(blob);
  a.href = objectUrl; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 4000);
  const avgKbps = Math.round((received / 1024) / Math.max((performance.now() - started) / 1000, 0.001));
  return { via: "blob", bytes: received, kbps: avgKbps };
}
async function downloadViaPipedDirect(f, ctx, hosts = PIPED_API_HOSTS) {
  const errors = [];
  const candidates = [];
  for (const host of hosts) {
    try {
      const j = await fetchJsonTimeout(`${host}/streams/${encodeURIComponent(current.id)}`);
      let pick, ext, mimePrefix, meta;
      if (f.kind === "audio") {
        const cands = (j.audioStreams || []).filter((s) => s && s.url && /^audio\//.test(s.mimeType || ""));
        if (!cands.length) throw new Error("ses akımı (audioStreams) yok");
        const wanted = parseInt(f.bitrate || settings.audioBitrate, 10) || 128;
        const mp4Pool = cands.filter((s) => /mp4|m4a/i.test(`${s.mimeType || ""} ${s.format || ""}`));
        pick = pickClosestBitrate(mp4Pool.length ? mp4Pool : cands, wanted);
        assertKindMatches(pick.mimeType, "audio");
        ext = /webm/i.test(`${pick.mimeType || ""} ${pick.format || ""}`) ? "webm" : "m4a";
        mimePrefix = "audio/";
        meta = { kbps: bitrateKbps(pick) };
      } else {
        const cands = (j.videoStreams || []).filter(isPipedMuxedVideo);
        if (!cands.length) throw new Error("sesli (muxed) video formatı yok");
        const wanted = parseInt(f.quality, 10) || 360;
        pick = pickByHeight(cands, wanted);
        assertKindMatches(pick.mimeType, "video");
        const actual = streamHeight(pick);
        ext = /webm/i.test(pick.mimeType || "") ? "webm" : "mp4";
        mimePrefix = "video/";
        meta = { actual, wanted };
      }
      ctx.lastUrl = pick.url; ctx.lastExt = ext; ctx.lastMeta = meta;
      const probe = await probeStreamSpeed(pick.url, shortHost(host), mimePrefix);
      if (!probe.ok) errors.push(`${shortHost(host)}: probe başarısız (${probe.error || "hız ölçülemedi"})`);
      candidates.push({ host, pick, ext, mimePrefix, meta, probe });
    } catch (e) { errors.push(`${shortHost(host)}: ${e.message}`); }
  }
  const live = candidates.filter((c) => c.probe.ok).sort((a, b) => b.probe.kbps - a.probe.kbps);
  for (const c of live) {
    ctx.lastUrl = c.pick.url; ctx.lastExt = c.ext; ctx.lastMeta = c.meta;
    try {
      const r = await saveStreamViaBlob(c.pick.url, directBaseName(c.ext), c.mimePrefix, shortHost(c.host));
      const speedTxt = r.kbps ? ` (${r.kbps} KB/s ile)` : "";
      if (f.kind === "audio") {
        return {
          ext: c.ext, via: r.via, host: c.host,
          note: `Ses indirildi: ${c.ext.toUpperCase()}${c.meta.kbps ? ` (~${c.meta.kbps} kbps)` : ""}${speedTxt} (Piped, tarayıcıdan doğrudan).`,
          toastMsg: `Not: MP3 yerine orijinal ses formatı indirildi (${c.ext.toUpperCase()}${c.meta.kbps ? `, ~${c.meta.kbps} kbps` : ""}).`, toastType: "warn",
        };
      }
      const { actual, wanted } = c.meta;
      return {
        ext: c.ext, via: r.via, host: c.host, actual, wanted,
        note: `Dosya indirildi — sesli (muxed) ${actual || "?"}p ${c.ext.toUpperCase()}${speedTxt} (tarayıcıdan doğrudan).`,
        toastMsg: actual && actual !== wanted ? `Not: ${wanted}p sesli (muxed) format bulunamadığı için en yüksek sesli format (${actual}p) indirildi.` : `Sesli (muxed) ${actual || wanted}p ${c.ext.toUpperCase()} indirildi — ses kanalı dahil.`,
        toastType: actual && actual !== wanted ? "warn" : "ok",
      };
    } catch (e) { errors.push(`${shortHost(c.host)}: ${e.message}`); }
  }
  throw new Error("Piped ile olmadı (" + errors.join("; ") + ")");
}
async function downloadViaInvidiousDirect(f, ctx, hosts = INVIDIOUS_API_HOSTS) {
  const errors = [];
  const candidates = [];
  for (const host of hosts) {
    try {
      const j = await fetchJsonTimeout(`${host}/api/v1/videos/${encodeURIComponent(current.id)}`);
      let pick, ext, mimePrefix, meta;
      if (f.kind === "audio") {
        const cands = (j.adaptiveFormats || []).filter((s) => s && s.url && /^audio\//.test(s.type || ""));
        if (!cands.length) throw new Error("ses akımı (adaptiveFormats audio/*) yok");
        const wanted = parseInt(f.bitrate || settings.audioBitrate, 10) || 128;
        const mp4Pool = cands.filter((s) => /^audio\/mp4/i.test(s.type || ""));
        pick = pickClosestBitrate(mp4Pool.length ? mp4Pool : cands, wanted);
        assertKindMatches(String(pick.type || "").split(";")[0], "audio");
        const isWebm = /^audio\/webm/i.test(pick.type || "");
        ext = isWebm ? "webm" : "m4a";
        mimePrefix = "audio/";
        meta = { kbps: bitrateKbps(pick) };
      } else {
        // Video: SADECE formatStreams (muxed). adaptiveFormats video-only olduğu için burada ASLA kullanılmaz.
        const cands = (j.formatStreams || []).filter(isInvidiousMuxedVideo);
        if (!cands.length) throw new Error("muxed video (formatStreams) yok; sessiz adaptive video kullanılmaz");
        const wanted = parseInt(f.quality, 10) || 360;
        pick = pickByHeight(cands, wanted);
        assertKindMatches(String(pick.type || "").split(";")[0], "video");
        const actual = streamHeight(pick);
        ext = /webm/i.test(pick.type || "") ? "webm" : "mp4";
        mimePrefix = "video/";
        meta = { actual, wanted };
      }
      ctx.lastUrl = pick.url; ctx.lastExt = ext; ctx.lastMeta = meta;
      const probe = await probeStreamSpeed(pick.url, shortHost(host), mimePrefix);
      if (!probe.ok) errors.push(`${shortHost(host)}: probe başarısız (${probe.error || "hız ölçülemedi"})`);
      candidates.push({ host, pick, ext, mimePrefix, meta, probe });
    } catch (e) { errors.push(`${shortHost(host)}: ${e.message}`); }
  }
  const live = candidates.filter((c) => c.probe.ok).sort((a, b) => b.probe.kbps - a.probe.kbps);
  for (const c of live) {
    ctx.lastUrl = c.pick.url; ctx.lastExt = c.ext; ctx.lastMeta = c.meta;
    try {
      const r = await saveStreamViaBlob(c.pick.url, directBaseName(c.ext), c.mimePrefix, shortHost(c.host));
      const speedTxt = r.kbps ? ` (${r.kbps} KB/s ile)` : "";
      if (f.kind === "audio") {
        return {
          ext: c.ext, via: r.via, host: c.host,
          note: `Ses indirildi: ${c.ext.toUpperCase()}${c.meta.kbps ? ` (~${c.meta.kbps} kbps)` : ""}${speedTxt} (Invidious, tarayıcıdan doğrudan).`,
          toastMsg: `Not: MP3 yerine orijinal ses indirildi (${c.ext.toUpperCase()}${c.meta.kbps ? `, ~${c.meta.kbps} kbps` : ""}).`, toastType: "warn",
        };
      }
      const { actual, wanted } = c.meta;
      return {
        ext: c.ext, via: r.via, host: c.host, actual, wanted,
        note: `Dosya indirildi — sesli (muxed) ${actual || "?"}p ${c.ext.toUpperCase()}${speedTxt} (Invidious, tarayıcıdan doğrudan).`,
        toastMsg: actual && actual !== wanted ? `Not: ${wanted}p sesli (muxed) format bulunamadığı için en yüksek sesli format (${actual}p) indirildi.` : `Sesli (muxed) ${actual || wanted}p ${c.ext.toUpperCase()} indirildi — ses kanalı dahil.`,
        toastType: actual && actual !== wanted ? "warn" : "ok",
      };
    } catch (e) { errors.push(`${shortHost(c.host)}: ${e.message}`); }
  }
  throw new Error("Invidious ile olmadı (" + errors.join("; ") + ")");
}
async function downloadViaBrowserDirect(f, ctx = {}) {
  ctx.lastUrl = ctx.lastUrl || null; ctx.lastExt = ctx.lastExt || null; ctx.lastMeta = ctx.lastMeta || null;
  const errors = [];
  for (const fn of [downloadViaPipedDirect, downloadViaInvidiousDirect]) {
    try { return await fn(f, ctx); } catch (e) { errors.push(e.message); }
  }
  // window.open fallback'i yalnızca tüm hostlar/methodlar tükendiğinde, tek seferlik (en son aday URL ile) yapılır.
  if (ctx.lastUrl) {
    const w = window.open(ctx.lastUrl, "_blank", "noopener");
    if (w) {
      const isVideo = f.kind === "video";
      return {
        via: "open", ext: ctx.lastExt,
        note: isVideo ? "Sesli (muxed) bağlantı yeni sekmede açıldı; tarayıcı indirmesini bekleyin veya gerekirse sağ tıklayıp kaydedin." : "Ses bağlantısı yeni sekmede açıldı; açılan sayfadan kaydedin.",
        toastMsg: isVideo ? `Doğrudan indirme olmadı; sesli (muxed) format yeni sekmede açıldı${ctx.lastMeta && ctx.lastMeta.actual ? ` (${ctx.lastMeta.actual}p)` : ""} — oradan kaydedin.` : "Doğrudan indirme olmadı; ses yeni sekmede açıldı, oradan kaydedin.",
        toastType: "warn",
      };
    }
    errors.push("son aday yeni sekmede açılamadı (tarayıcı engellemiş olabilir)");
  }
  const extra = f.kind === "video" ? " Video için ses dosyası indirilmedi; sesli (muxed) video bulunamazsa en güvenilir yol sunucudur (yt-dlp arka planda sesi görüntüyü birleştirir)." : "";
  throw new Error("Doğrudan yöntemler tükendi — " + errors.join(" | ") + extra);
}
/* Tek host seçiliyse SADECE o hostun dalı denenir (probe + hız kapısı + assertKindMatches aynen çalışır;
   hız kapısı abort ederse veya probe başarısızsa HATA verilir, başka hosta/methoda geçilmez, window.open fallback'i de yok). */
async function downloadViaSingleBrowserDirect(f, method) {
  const ctx = {};
  if (method === "piped-ducks") return downloadViaPipedDirect(f, ctx, [PIPED_DUCKS_HOST]);
  if (method === "piped-coffee") return downloadViaPipedDirect(f, ctx, [PIPED_COFFEE_HOST]);
  return downloadViaInvidiousDirect(f, ctx, INVIDIOUS_API_HOSTS); // invidious: tek host listesi
}
function failSinglePath(method, detail) {
  setDownloading(false);
  const msg = `${proxyLabel(method)} yolu başarısız oldu: ${detail} Bu yol seçili olduğu için diğer yöntemler denenmedi. İsterseniz "İndirme yolu (proxy)" seçicisini "Otomatik (hepsini dene)" moduna alıp tekrar deneyin.`;
  els.downloadNote.textContent = msg;
  els.downloadNote.classList.add("err");
  toast(msg, "err", 9000);
}
async function onDownload() {
  if (!current || !selectedFormat) { toast("Önce bir video analiz edin.", "warn"); return; }
  const f = selectedFormat;
  setDownloading(true);
  els.downloadNote.classList.remove("err");
  els.downloadNote.textContent = "İndirme başlatılıyor...";

  /* Faz 3: altyazı/kapak HER ZAMAN sunucu job akışıyla iner; proxy
     seçici bu türlerde yok sayılır. Backend yoksa net hata verilir. */
  if (f.kind === "subtitle" || f.kind === "thumbnail") {
    const kindNote = f.kind === "subtitle" ? "Altyazı/kapak sunucu üzerinden indirilir — altyazı işi başlatılıyor..." : "Altyazı/kapak sunucu üzerinden indirilir — kapak işi başlatılıyor...";
    els.downloadNote.textContent = kindNote;
    if (!(await checkServer())) {
      failBackendJobPath("Altyazı/kapak sunucu üzerinden indirilir. Sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin.", "");
      return;
    }
    try {
      const done = await downloadViaJob(jobPayloadForFormat(f, current.url), (job) => {
        const pct = job.progress != null ? ` %${Math.round(job.progress)}` : "";
        els.downloadNote.textContent = `İndirme yolu: Sunucu (job) — Altyazı/kapak sunucuyla indirilir; durum: ${job.status || "-"}${pct}${job.speed ? ` · Hız: ${job.speed}` : ""}${job.eta ? ` · ETA: ${job.eta}` : ""}`;
      });
      setDownloading(false);
      els.downloadNote.textContent = `Dosya indirildi (sunucu job)${done.filename ? `: ${done.filename}` : "."}`;
      toast("İndirme tamamlandı — sunucu (job) kullanıldı.");
    } catch (e) {
      failBackendJobPath("Altyazı/kapak sunucuyla indirilir. Sunucu işi başarısız oldu:", e.message);
    }
    return;
  }
  /* Faz 3: YouTube dışı (generic) videoda tarayıcı-doğrudan ve Cobalt dalları
     ÇALIŞMAZ (onlar YouTube'a özel); proxy ne seçili olursa olsun yalnızca
     sunucu job yolu kullanılır. */
  if (isGenericSite()) {
    els.downloadNote.textContent = "İndirme yolu: Sunucu (job) — YouTube dışı site yalnızca sunucuyla indirilir (tarayıcı/Cobalt yolları YouTube'a özeldir).";
    if (!(await checkServer())) {
      failBackendJobPath("Bu site yalnızca sunucu üzerinden indirilir. Sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin.", "");
      return;
    }
    try {
      const done = await downloadViaJob(jobPayloadForFormat(f, current.url), (job) => {
        const pct = job.progress != null ? ` %${Math.round(job.progress)}` : "";
        els.downloadNote.textContent = `İndirme yolu: Sunucu (job) — durum: ${job.status || "-"}${pct}${job.speed ? ` · Hız: ${job.speed}` : ""}${job.eta ? ` · ETA: ${job.eta}` : ""}`;
      });
      setDownloading(false);
      els.downloadNote.textContent = `Dosya indirildi (sunucu job)${done.filename ? `: ${done.filename}` : "."}`;
      toast("İndirme tamamlandı — sunucu (job) kullanıldı.");
    } catch (e) {
      failBackendJobPath("Yalnızca sunucu yolu denenir. Sunucu işi başarısız oldu:", e.message);
    }
    return;
  }

  /* İndirme yolu (proxy) seçimi: auto değilse SADECE seçili yol denenir, zincirdeki diğerlerine düşülmez. */
  const method = normalizeProxyMethod(els.proxySelect.value);
  if (method === "local") {
    els.downloadNote.textContent = `İndirme yolu: ${proxyLabel(method)} — sunucu kontrol ediliyor...`;
    if (!(await checkServer())) {
      failSinglePath(method, 'Sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin.');
      return;
    }
    try {
      await downloadViaBackend(f);
      setDownloading(false);
      els.downloadNote.textContent = "Dosya indirildi (sunucu).";
      toast("İndirme tamamlandı — sunucu kullanıldı.");
    } catch (e) { failSinglePath(method, e.message); }
    return;
  }
  if (method === "provider") {
    // Yalnızca sunucu üzerinden (legacy onlyProvider=1): yt-dlp hiç denenmez,
    // backend doğrudan alternatif sağlayıcı dalına gider (yalnızca YouTube video/ses).
    els.downloadNote.textContent = `İndirme yolu: ${proxyLabel(method)} — alternatif sağlayıcı deneniyor...`;
    if (!(await checkServer())) {
      failSinglePath(method, 'Sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin. Bu yol sunucu üzerinden çalışır.');
      return;
    }
    try {
      await downloadViaBackend(f, { onlyProvider: true });
      setDownloading(false);
      els.downloadNote.textContent = "Dosya indirildi (alternatif sağlayıcı yolu).";
      toast("İndirme tamamlandı — alternatif sağlayıcı yolu kullanıldı.");
    } catch (e) { failSinglePath(method, e.message); }
    return;
  }
  if (method === "cobalt") {
    els.downloadNote.textContent = `İndirme yolu: ${proxyLabel(method)} — Cobalt ile başlatılıyor...`;
    try {
      await downloadViaCobalt(f);
      setDownloading(false);
      els.downloadNote.textContent = "İndirme başlatıldı (Cobalt). Açılan sekmeyi kontrol edin.";
      toast("İndirme başlatıldı. Dosya açılamazsa sunucu yolunu deneyin.");
    } catch (e) { failSinglePath(method, e.message); }
    return;
  }
  if (method === "piped-ducks" || method === "piped-coffee" || method === "invidious") {
    els.downloadNote.textContent = `İndirme yolu: ${proxyLabel(method)} — tarayıcıdan doğrudan deneniyor (probe/hız kapısı aktif)...`;
    try {
      const info = await downloadViaSingleBrowserDirect(f, method);
      setDownloading(false);
      els.downloadNote.textContent = `${proxyLabel(method)} — ${info.note}`;
      toast(info.toastMsg || "İndirme tamamlandı — doğrudan tarayıcı yöntemi kullanıldı.", info.toastType || "ok", 7000);
    } catch (e) { failSinglePath(method, e.message); }
    return;
  }
  // method === "auto": mevcut zincir aynen (sunucu -> tarayıcı-doğrudan probe'lu -> Cobalt instance -> varsayılan Cobalt).
  els.downloadNote.textContent = `İndirme yolu: ${proxyLabel(method)} — başlatılıyor...`;

  const wantLocal = els.localToggle.checked || settings.useLocal;
  if (wantLocal) {
    els.downloadNote.textContent = "Sunucu kontrol ediliyor...";
    if (await checkServer()) {
      try {
        await downloadViaBackend(f);
        setDownloading(false);
        els.downloadNote.textContent = "Dosya indirildi (sunucu).";
        toast("İndirme tamamlandı — sunucu kullanıldı.");
        return;
      } catch (e) {
        toast(`Sunucu indirmesi başarısız: ${e.message} Cobalt API deneniyor...`, "warn", 6000);
      }
    } else {
      toast("Sunucu bulunamadı. Cobalt API deneniyor...", "warn", 6000);
    }
  }
  // (2) Tarayıcıdan doğrudan yöntem (Piped muxed sesli video / Invidious ses) — sunucu kapalıysa da denenir.
  try {
    els.downloadNote.textContent = "Tarayıcıdan doğrudan indirme deneniyor (sesli format aranıyor)...";
    const info = await downloadViaBrowserDirect(f);
    setDownloading(false);
    els.downloadNote.textContent = info.note;
    toast(info.toastMsg || "İndirme tamamlandı — doğrudan tarayıcı yöntemi kullanıldı.", info.toastType || "ok", 7000);
    return;
  } catch (e) {
    toast(`Tarayıcıdan doğrudan indirme olmadı: ${e.message} Cobalt API deneniyor...`, "warn", 7000);
  }
  // (3) Cobalt: ayarda instance/anahtar girildiyse o; yoksa varsayılan api.cobalt.tools (son çare).
  try {
    await downloadViaCobalt(f);
    setDownloading(false);
    els.downloadNote.textContent = "İndirme başlatıldı (Cobalt). Açılan sekmeyi kontrol edin.";
    toast("İndirme başlatıldı. Dosya açılamazsa sunucu yolunu deneyin.");
  } catch (e) {
    setDownloading(false);
    const msg = `Doğrudan tarayıcıdan indirme tamamlanamadı. ${e.message} Sunucu yolunu denemek için "Önce sunucuyu dene" seçeneğini açıp tekrar deneyin.`;
    els.downloadNote.textContent = msg; els.downloadNote.classList.add("err");
    toast(msg, "err", 9000);
  }
}

/* ---------------- Faz 2: playlist seçimi + toplu indirme kuyruğu ----------------
   Kuyruk yalnızca sunucu (job sistemi, /api/jobs) ile çalışır; ekleme anındaki
   proxyMethod öğeye snapshot'lanır, yalnızca "provider" snapshot'ı (video/audio) job'a
   forceProvider:true olarak gider, diğerleri normal job'dır. Tarayıcıdan doğrudan
   yöntem yalnızca tekil indirmede kullanılır. Backend yoksa kuyruk öğeleri kaybolmaz. */
let lastRateLimitToastAt = 0;
async function fetchBackendInfo(url, timeoutMs = 15000) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(`${API_INFO}?url=${encodeURIComponent(url)}`, { signal: ctrl.signal, headers: { "Accept": "application/json" } });
    if (r.status === 429) {
      // Faz 4: backend'in 429 metnini aynen göster (paralel çağrılarda spam olmasın diye 10 sn kıs).
      const j = await r.json().catch(() => ({}));
      if (j && j.error && Date.now() - lastRateLimitToastAt > 10000) {
        lastRateLimitToastAt = Date.now();
        toast(j.error, "warn", 9000);
      }
      return null;
    }
    if (!r.ok) return null;
    return await r.json();
  } catch { return null; } finally { clearTimeout(t); }
}
function formatDuration(sec) {
  const s = Math.round(Number(sec));
  if (!Number.isFinite(s) || s < 0) return "";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  const ss = String(r).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}

/* ---- Playlist paneli ---- */
function updatePlaylistSummary() {
  if (!currentPlaylist) return;
  const boxes = [...els.playlistList.querySelectorAll('input[type="checkbox"]')];
  const checked = boxes.filter((b) => b.checked).length;
  els.playlistSummary.textContent = `${currentPlaylist.entries.length} öğe${currentPlaylist.truncated ? " listelendi (liste kırpıldı)" : ""} · ${checked} seçili`;
  els.playlistAddBtn.disabled = checked === 0;
}
function showPlaylist(info, parsed) {
  currentPlaylist = {
    id: info.id || parsed.playlistId || null,
    title: info.title || "Playlist",
    entries: Array.isArray(info.entries) ? info.entries : [],
    truncated: !!info.truncated,
    url: parsed.url,
  };
  els.result.hidden = true;
  els.playlistTitle.textContent = currentPlaylist.title;
  els.playlistList.innerHTML = "";
  currentPlaylist.entries.forEach((entry, idx) => {
    const fromEntry = entry && entry.url ? parseYouTubeUrl(entry.url) : null;
    const vid = (entry && entry.id) || (fromEntry && fromEntry.id) || null;
    const row = document.createElement("label");
    row.className = "playlist-item";
    const cb = document.createElement("input");
    cb.type = "checkbox"; cb.checked = true;
    cb.dataset.videoId = vid || ""; cb.dataset.index = String(idx);
    cb.setAttribute("aria-label", `Seç: ${entry.title || vid || "öğe"}`);
    cb.addEventListener("change", updatePlaylistSummary);
    const img = document.createElement("img");
    img.className = "playlist-thumb";
    img.alt = ""; img.loading = "lazy";
    // Faz 3: öğenin kendi thumb'ı varsa o; yoksa yalnızca YouTube öğesinde
    // ytimg şablonu. Generic öğede src verilmez, kart yer tutucuyla durur
    // (onerror yine de soluklaştırır, kart çökmez).
    const entryThumb = entry && (entry.thumbnail || entry.thumb);
    if (entryThumb) img.src = entryThumb;
    else if (fromEntry && fromEntry.id) img.src = `https://i.ytimg.com/vi/${fromEntry.id}/hqdefault.jpg`;
    else if (!entryThumb && vid && !fromEntry && entry && !entry.url) img.src = `https://i.ytimg.com/vi/${vid}/hqdefault.jpg`;
    img.onerror = () => { img.style.opacity = ".35"; };
    const main = document.createElement("div");
    main.className = "playlist-main";
    const t = document.createElement("div");
    t.className = "pl-title";
    t.textContent = entry.title || (vid ? `Video ${vid}` : "Başlıksız öğe");
    const s = document.createElement("div");
    s.className = "pl-sub";
    const dur = formatDuration(entry.duration);
    s.textContent = dur ? `Süre: ${dur}` : "Süre bilgisi yok";
    main.append(t, s);
    row.append(cb, img, main);
    els.playlistList.appendChild(row);
  });
  els.playlistTruncatedNote.hidden = !currentPlaylist.truncated;
  if (currentPlaylist.truncated) {
    els.playlistTruncatedNote.textContent = `⚠️ Bu playlist uzun olduğu için yalnızca ilk ${currentPlaylist.entries.length} öğe gösteriliyor (sunucu sınırı). Kalan öğeler için playlisti bölerek deneyin.`;
  }
  updatePlaylistSummary();
  els.playlistSection.hidden = false;
  els.playlistSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/* ---- Kuyruk durumu ---- */
let queueItems = []; // {uid, videoId, url, title, titlePlaceholder, thumb, format:{kind,ext,quality,bitrate,audioFormat,proxyMethod}, proxyMethod, status, progress, speed, eta, error, jobId, filename, notifiedReady}
let queueSeq = 0;
let queuePollTimer = null;
let queuePollBusy = false;
let queueStarting = false;

function snapshotFormat(f) {
  const proxySnap = normalizeProxyMethod(els.proxySelect ? els.proxySelect.value : settings.proxyMethod);
  if (!f) return { kind: "video", ext: "MP4", quality: settings.quality || "1080", bitrate: null, audioFormat: null, label: "", key: "", subtitleLang: null, proxyMethod: proxySnap };
  return {
    kind: f.kind,
    ext: f.ext,
    quality: f.quality || null,
    bitrate: f.bitrate ? String(f.bitrate) : null,
    audioFormat: f.audioFormat || null,
    label: f.label || "",
    key: f.key || "",
    subtitleLang: f.kind === "subtitle" ? normalizeSubtitleLang(f.subtitleLang || settings.subtitleLang) : (f.subtitleLang || null),
    proxyMethod: proxySnap,
  };
}
function defaultFormatSnapshot() {
  // buildFormats def mantığı: mod (video/audio/auto) + ayarlara göre varsayılan format.
  const { def } = buildFormats();
  return snapshotFormat(def);
}
function queueFormatLabel(item) {
  const f = item.format || {};
  if (f.kind === "audio") return `SES MP3 ${f.bitrate || settings.audioBitrate || "320"} kbps`;
  if (f.kind === "subtitle") return f.label ? `ALTYAZI SRT ${f.label}` : "ALTYAZI SRT";
  if (f.kind === "thumbnail") return "KAPAK JPG";
  return `VİDEO ${String(f.ext || "MP4").toUpperCase()} ${f.quality ? f.quality + "p" : ""}`.trim();
}
function queueJobPayload(item) {
  // Kind'e göre doğru gövde: subtitle -> subtitleLang, thumbnail -> kind only.
  // Kuyruğa ekleme anında snapshot'lanan proxyMethod yalnızca "provider" ise
  // (ve iş video/audio ise) forceProvider:true eklenir; diğer öğeler mevcut
  // davranışla (yt-dlp job) gider. Subtitle/thumbnail'da proxy yok sayılır.
  const payload = jobPayloadForFormat(item.format || {}, item.url);
  const method = item.proxyMethod || (item.format && item.format.proxyMethod);
  if (method === "provider" && (payload.kind === "video" || payload.kind === "audio")) {
    payload.forceProvider = true;
  }
  return payload;
}
function createQueueItem(fields) {
  return {
    uid: `q-${++queueSeq}-${Date.now().toString(36)}`,
    videoId: fields.videoId,
    url: fields.url,
    title: fields.title || `Video ${fields.videoId}`,
    titlePlaceholder: !!fields.titlePlaceholder,
    thumb: fields.thumb !== undefined && fields.thumb !== null ? fields.thumb : `https://i.ytimg.com/vi/${fields.videoId}/hqdefault.jpg`,
    format: { ...(fields.format || {}) },
    proxyMethod: fields.proxyMethod
      ? normalizeProxyMethod(fields.proxyMethod)
      : ((fields.format && fields.format.proxyMethod) ? normalizeProxyMethod(fields.format.proxyMethod) : normalizeProxyMethod(settings.proxyMethod)),
    status: "pending", progress: null, speed: null, eta: null, error: null,
    jobId: null, filename: null, notifiedReady: false,
  };
}
function tryAddToQueue(fields) {
  if (!fields.videoId || queueItems.some((q) => q.videoId === fields.videoId || (fields.url && q.url === fields.url))) return null;
  const item = createQueueItem(fields);
  queueItems.push(item);
  return item;
}
function showQueueNote(msg, isErr = false) {
  els.queueNote.textContent = msg;
  els.queueNote.hidden = !msg;
  els.queueNote.classList.toggle("err", !!msg && isErr);
}
function scrollToQueue() {
  els.queueSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
function updateQueueStartBtn() {
  els.queueStartBtn.disabled = queueStarting || !queueItems.some((i) => i.status === "pending");
  els.queueStartBtn.textContent = queueStarting ? "Başlatılıyor..." : "Kuyruğu başlat";
}
function queueStatusText(item) {
  switch (item.status) {
    case "starting": return "Sunucuya gönderiliyor...";
    case "queued": return "Sırada bekliyor (sunucu kuyruğu)";
    case "downloading": return "İndiriliyor";
    case "processing": return "İşleniyor (birleştirme/çıkarım)";
    case "ready": return "Hazır — İndir'e basarak indirebilirsiniz";
    case "error": return "Hata";
    case "cancelled": return "İptal edildi";
    default: return "Bekliyor — henüz başlatılmadı";
  }
}

/* ---- Kuyruk kartları ---- */
function paintQueueCard(card, item) {
  const titleEl = card.querySelector(".queue-title");
  if (titleEl) titleEl.textContent = item.title;
  const fmtEl = card.querySelector(".queue-format");
  if (fmtEl) fmtEl.textContent = queueFormatLabel(item);
  const statusEl = card.querySelector(".queue-status");
  if (statusEl) {
    statusEl.textContent = queueStatusText(item);
    statusEl.className = "queue-status" + (item.status === "error" ? " err" : item.status === "ready" ? " ready" : "");
  }
  const fill = card.querySelector(".queue-bar-fill");
  if (fill) {
    const pct = item.status === "ready" ? 100 : (item.progress == null ? 0 : Math.min(100, Math.max(0, item.progress)));
    fill.style.width = pct + "%";
    fill.className = "queue-bar-fill" + (item.status === "ready" ? " ready" : item.status === "error" ? " error" : "");
  }
  const metaEl = card.querySelector(".queue-meta");
  if (metaEl) {
    let meta = "";
    if (item.status === "error") meta = item.error || "";
    else if (item.status === "ready") meta = item.filename ? `Dosya: ${item.filename}` : "İndirmeye hazır.";
    else if (item.status === "cancelled") meta = "Tekrar dene ile yeniden başlatabilirsiniz.";
    else {
      const parts = [];
      if (item.progress != null) parts.push(`%${Math.round(item.progress)}`);
      if (item.speed) parts.push(`Hız: ${item.speed}`);
      if (item.eta) parts.push(`ETA: ${item.eta}`);
      meta = parts.join(" · ");
    }
    metaEl.textContent = meta;
  }
  const downloadBtn = card.querySelector(".q-download");
  if (downloadBtn) downloadBtn.disabled = !(item.status === "ready" && item.jobId);
  const cancelBtn = card.querySelector(".q-cancel");
  if (cancelBtn) cancelBtn.hidden = !["pending", "starting", "queued", "downloading", "processing"].includes(item.status);
  const retryBtn = card.querySelector(".q-retry");
  if (retryBtn) retryBtn.hidden = !(item.status === "error" || item.status === "cancelled");
}
function refreshQueueCard(item) {
  const card = els.queueList.querySelector(`[data-uid="${item.uid}"]`);
  if (card) paintQueueCard(card, item);
}
function buildQueueCard(item) {
  const card = document.createElement("article");
  card.className = "queue-card";
  card.dataset.uid = item.uid;
  const img = document.createElement("img");
  img.className = "queue-thumb";
  if (item.thumb) img.src = item.thumb;
  else img.style.opacity = ".35";
  img.alt = ""; img.loading = "lazy";
  img.onerror = () => { img.style.opacity = ".35"; };
  const main = document.createElement("div");
  main.className = "queue-main";
  const top = document.createElement("div");
  top.className = "queue-top";
  const title = document.createElement("h3");
  title.className = "queue-title";
  const fmt = document.createElement("span");
  fmt.className = "queue-format";
  top.append(title, fmt);
  const status = document.createElement("p");
  status.className = "queue-status";
  const bar = document.createElement("div");
  bar.className = "queue-bar";
  bar.setAttribute("aria-hidden", "true");
  const fill = document.createElement("div");
  fill.className = "queue-bar-fill";
  bar.appendChild(fill);
  const meta = document.createElement("p");
  meta.className = "queue-meta";
  main.append(top, status, bar, meta);
  const actions = document.createElement("div");
  actions.className = "queue-actions";
  const downloadBtn = document.createElement("button");
  downloadBtn.type = "button";
  downloadBtn.className = "queue-btn q-download";
  downloadBtn.textContent = "İndir";
  downloadBtn.addEventListener("click", () => {
    if (item.status !== "ready" || !item.jobId) return;
    const a = document.createElement("a");
    a.href = `${API_JOBS}/${encodeURIComponent(item.jobId)}/download`;
    if (item.filename) a.download = item.filename;
    document.body.appendChild(a); a.click(); a.remove();
  });
  const cancelBtn = document.createElement("button");
  cancelBtn.type = "button";
  cancelBtn.className = "queue-btn q-cancel";
  cancelBtn.textContent = "İptal";
  cancelBtn.addEventListener("click", () => { void cancelQueueItem(item); });
  const retryBtn = document.createElement("button");
  retryBtn.type = "button";
  retryBtn.className = "queue-btn q-retry";
  retryBtn.textContent = "Tekrar dene";
  retryBtn.addEventListener("click", () => { void retryQueueItem(item); });
  const removeBtn = document.createElement("button");
  removeBtn.type = "button";
  removeBtn.className = "queue-btn q-remove";
  removeBtn.textContent = "Kaldır";
  removeBtn.addEventListener("click", () => removeQueueItem(item));
  actions.append(downloadBtn, cancelBtn, retryBtn, removeBtn);
  card.append(img, main, actions);
  paintQueueCard(card, item);
  return card;
}
function renderQueue() {
  els.queueEmpty.hidden = queueItems.length > 0;
  els.queueList.innerHTML = "";
  queueItems.forEach((item) => els.queueList.appendChild(buildQueueCard(item)));
  updateQueueStartBtn();
}

/* ---- Kuyruk işlemleri ---- */
async function deleteQueueJob(item) {
  if (!item.jobId) return;
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 8000);
  try {
    await fetch(`${API_JOBS}/${encodeURIComponent(item.jobId)}`, { method: "DELETE", signal: ctrl.signal });
  } catch { /* yerel durum zaten cancelled/kaldırıldı; sunucu tarafı TTL ile temizlenir */ } finally { clearTimeout(t); }
}
function removeQueueItem(item) {
  const idx = queueItems.indexOf(item);
  if (idx < 0) return;
  const wasActive = !!(item.jobId && ["queued", "downloading", "processing"].includes(item.status));
  queueItems.splice(idx, 1);
  renderQueue();
  if (wasActive) void deleteQueueJob(item);
  maybeStopQueuePolling();
}
async function cancelQueueItem(item) {
  if (item.jobId && ["queued", "downloading", "processing"].includes(item.status)) {
    item.status = "cancelled"; item.speed = null; item.eta = null;
    refreshQueueCard(item);
    await deleteQueueJob(item);
    maybeStopQueuePolling();
    toast(`İptal edildi: ${item.title}`, "warn");
    return;
  }
  // Başlamamış işte iptal = yerel kaldırma.
  removeQueueItem(item);
  toast("Öğe kuyruktan kaldırıldı.", "warn");
}
async function retryQueueItem(item) {
  if (!queueItems.includes(item)) return;
  item.status = "pending"; item.jobId = null; item.progress = null;
  item.speed = null; item.eta = null; item.error = null; item.filename = null; item.notifiedReady = false;
  renderQueue();
  await startQueue();
}
async function enrichQueueTitles(items) {
  const valid = items.filter((i) => queueItems.includes(i) && i.titlePlaceholder);
  if (!valid.length) return;
  if (!(await checkServer())) return; // sunucu yoksa yer tutucular kalır
  await Promise.allSettled(valid.map(async (item) => {
    const info = await fetchBackendInfo(item.url, 8000);
    if (info && info.type === "video" && info.title && queueItems.includes(item)) {
      item.title = info.title; item.titlePlaceholder = false;
      if (info.thumbnail && !item.thumb) item.thumb = info.thumbnail;
      refreshQueueCard(item);
      const cardImg = els.queueList.querySelector(`[data-uid="${item.uid}"] .queue-thumb`);
      if (cardImg && item.thumb && !cardImg.getAttribute("src")) { cardImg.src = item.thumb; cardImg.style.opacity = ""; }
    }
  }));
}
function onBulkAdd() {
  const lines = els.bulkInput.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (!lines.length) { toast("Önce her satıra bir YouTube linki yazın.", "warn"); els.bulkInput.focus(); return; }
  const snap = defaultFormatSnapshot();
  const proxySnap = normalizeProxyMethod(els.proxySelect.value);
  let invalid = 0, duplicates = 0;
  const added = [];
  const seen = new Set();
  for (const line of lines) {
    const parsed = parseYouTubeUrl(line);
    if (parsed && parsed.id) {
      if (seen.has(parsed.id)) { duplicates++; continue; }
      seen.add(parsed.id);
      const item = tryAddToQueue({
        videoId: parsed.id, url: parsed.url,
        title: `Video ${parsed.id}`, titlePlaceholder: true,
        thumb: `https://i.ytimg.com/vi/${parsed.id}/hqdefault.jpg`,
        format: snap,
        proxyMethod: proxySnap,
      });
      if (!item) { duplicates++; continue; }
      added.push(item);
      continue;
    }
    // Faz 3: YouTube dışı satır da kuyruğa girer; anahtar olarak URL kullanılır,
    // başlık/kapak sunucu varsa /api/info ile sonradan tamamlanır.
    const genericUrl = genericCandidateUrl(line);
    if (!genericUrl) { invalid++; continue; }
    if (seen.has(genericUrl)) { duplicates++; continue; }
    seen.add(genericUrl);
    const gItem = tryAddToQueue({
      videoId: genericUrl, url: genericUrl,
      title: "Video yükleniyor...", titlePlaceholder: true,
      thumb: "",
      format: snap,
      proxyMethod: proxySnap,
    });
    if (!gItem) { duplicates++; continue; }
    added.push(gItem);
  }
  if (added.length) renderQueue();
  const parts = [];
  if (added.length) parts.push(`${added.length} öğe kuyruğa eklendi.`);
  if (invalid) parts.push(`${invalid} satır geçersiz sayıldı.`);
  if (duplicates) parts.push(`${duplicates} yinelenen öğe atlandı.`);
  toast(parts.join(" ") || "Liste işlendi.", (invalid || duplicates) ? "warn" : "ok", 6000);
  if (added.length) { scrollToQueue(); void enrichQueueTitles(added); }
}
function onResultAddToQueue() {
  if (!current || !selectedFormat) { toast("Önce bir video analiz edin.", "warn"); return; }
  const item = tryAddToQueue({
    videoId: current.id || current.url, url: current.url,
    title: current.title || `Video ${current.id || ""}`, titlePlaceholder: false,
    thumb: current.thumb || (current.isYouTube === false ? "" : `https://i.ytimg.com/vi/${current.id}/hqdefault.jpg`),
    format: snapshotFormat(selectedFormat),
    proxyMethod: normalizeProxyMethod(els.proxySelect.value),
  });
  if (!item) { toast("Bu video zaten kuyrukta.", "warn"); scrollToQueue(); return; }
  renderQueue();
  toast(`Kuyruğa eklendi: ${item.title}`);
  scrollToQueue();
}
function onPlaylistAddToQueue() {
  if (!currentPlaylist) { toast("Önce bir playlist analiz edin.", "warn"); return; }
  const boxes = [...els.playlistList.querySelectorAll('input[type="checkbox"]:checked')];
  if (!boxes.length) { toast("Kuyruğa eklenecek seçili öğe yok.", "warn"); return; }
  const snap = defaultFormatSnapshot();
  const proxySnap = normalizeProxyMethod(els.proxySelect.value);
  let added = 0, duplicates = 0, invalid = 0;
  for (const box of boxes) {
    const entry = currentPlaylist.entries[Number(box.dataset.index)];
    const fromEntry = entry && entry.url ? parseYouTubeUrl(entry.url) : null;
    const entryUrl = fromEntry ? fromEntry.url : (entry && (entry.url || genericCandidateUrl(entry.url || "")) || null);
    const vid = (entry && entry.id) || (fromEntry && fromEntry.id) || box.dataset.videoId || entryUrl || null;
    if (!entry || !vid) { invalid++; continue; }
    const entryThumb = entry.thumbnail || entry.thumb || "";
    const item = tryAddToQueue({
      videoId: vid,
      url: entryUrl || `https://www.youtube.com/watch?v=${vid}`,
      title: entry.title || `Video ${vid}`, titlePlaceholder: false,
      thumb: entryThumb || (fromEntry && fromEntry.id ? `https://i.ytimg.com/vi/${fromEntry.id}/hqdefault.jpg` : ""),
      format: snap,
      proxyMethod: proxySnap,
    });
    if (!item) { duplicates++; continue; }
    added++;
  }
  if (added) renderQueue();
  const parts = [];
  if (added) parts.push(`${added} öğe kuyruğa eklendi.`);
  if (duplicates) parts.push(`${duplicates} öğe zaten kuyrukta olduğu için atlandı.`);
  if (invalid) parts.push(`${invalid} öğe okunamadı.`);
  toast(parts.join(" ") || "Seçili öğe eklenemedi.", (duplicates || invalid) ? "warn" : "ok", 6000);
  if (added) scrollToQueue();
}
async function submitQueueItem(item) {
  item.status = "starting";
  refreshQueueCard(item);
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 15000);
  try {
    const r = await fetch(API_JOBS, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(queueJobPayload(item)),
      signal: ctrl.signal,
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) {
      const msg = (j && j.error) || `Sunucu hata döndü (${r.status}).`;
      if (r.status === 429) {
        // 429 (kuyruk dolu veya Faz 4 hız limiti): öğe beklemede kalsın;
        // backend metni aynen gösterilir (kuyruk/hız ayrımı mesaja göre).
        item.status = "pending"; item.error = null;
        showQueueNote(`${msg} Öğeler kuyrukta bekliyor; biraz sonra tekrar "Kuyruğu başlat"a basın.`, true);
      } else {
        item.status = "error"; item.error = msg;
      }
      return;
    }
    item.jobId = j.id;
    item.status = j.status || "queued";
    item.progress = (j.progress !== undefined ? j.progress : null);
    item.speed = j.speed || null;
    item.eta = j.eta || null;
    item.error = j.error || null;
    item.filename = j.filename || null;
  } catch (e) {
    item.status = "error";
    item.error = `Sunucuya ulaşılamadı (${e.name === "AbortError" ? "zaman aşımı" : e.message}).`;
  } finally {
    clearTimeout(t);
    refreshQueueCard(item);
  }
}
async function startQueue() {
  if (queueStarting) return;
  const pending = queueItems.filter((i) => i.status === "pending");
  if (!pending.length) { toast("Kuyrukta başlatılacak bekleyen öğe yok.", "warn"); return; }
  queueStarting = true;
  updateQueueStartBtn();
  try {
    if (!(await checkServer())) {
      const msg = 'Sunucu şu an ulaşılamıyor, biraz sonra tekrar deneyin. Kuyruk sunucu üzerinden çalışır. Öğeleriniz kuyrukta kaldı.';
      showQueueNote(msg, true);
      toast(msg, "err", 9000);
      return;
    }
    showQueueNote("");
    // Backend kuyruğu MAX_CONCURRENT ile yönetiyor; bekleyenlerin hepsi gönderilebilir.
    await Promise.allSettled(pending.map((item) => submitQueueItem(item)));
    renderQueue();
    const sent = pending.filter((i) => i.jobId).length;
    if (sent) toast(`${sent} öğe sunucuya gönderildi; ilerleme kuyrukta izleniyor.`);
    ensureQueuePolling();
  } finally {
    queueStarting = false;
    updateQueueStartBtn();
  }
}
const queueIsActive = (i) => !!(i.jobId && ["queued", "downloading", "processing"].includes(i.status));
function stopQueuePolling() {
  if (queuePollTimer) { clearInterval(queuePollTimer); queuePollTimer = null; }
}
function maybeStopQueuePolling() {
  if (!queueItems.some(queueIsActive)) stopQueuePolling();
}
function ensureQueuePolling() {
  if (!queueItems.some(queueIsActive)) return;
  if (queuePollTimer) return;
  queuePollTimer = setInterval(() => { void pollQueueJobs(); }, 800);
  void pollQueueJobs();
}
async function pollQueueJobs() {
  if (queuePollBusy) return;
  const active = queueItems.filter(queueIsActive);
  if (!active.length) { stopQueuePolling(); return; }
  queuePollBusy = true;
  try {
    await Promise.allSettled(active.map(async (item) => {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 5000);
      try {
        const r = await fetch(`${API_JOBS}/${encodeURIComponent(item.jobId)}`, { signal: ctrl.signal, headers: { "Accept": "application/json" } });
        if (r.status === 404) {
          item.status = "error"; item.error = "İş sunucuda bulunamadı (süresi dolmuş olabilir). Tekrar deneyin.";
          return;
        }
        if (!r.ok) return; // geçici hata: durumu koru, sonraki turda tekrar dene
        const j = await r.json();
        item.status = j.status || item.status;
        item.progress = (j.progress !== undefined ? j.progress : item.progress);
        item.speed = j.speed || null;
        item.eta = j.eta || null;
        item.error = j.error || null;
        item.filename = j.filename || item.filename;
        if (j.title && item.titlePlaceholder) { item.title = j.title; item.titlePlaceholder = false; }
        if (item.status === "cancelled") { item.speed = null; item.eta = null; }
        if (item.status === "ready" && !item.notifiedReady) {
          item.notifiedReady = true;
          toast(`Hazır: ${item.title} — "İndir" butonuyla indirebilirsiniz.`);
        }
      } catch { /* geçici ağ hatası: sonraki turda tekrar denenir */ }
      finally {
        clearTimeout(t);
        if (queueItems.includes(item)) refreshQueueCard(item);
      }
    }));
  } finally {
    queuePollBusy = false;
    maybeStopQueuePolling();
  }
}

/* Faz 2 olayları */
els.queueAddBtn.addEventListener("click", onResultAddToQueue);
els.bulkAddBtn.addEventListener("click", onBulkAdd);
els.queueStartBtn.addEventListener("click", () => { void startQueue(); });
els.playlistSelectAllBtn.addEventListener("click", () => {
  els.playlistList.querySelectorAll('input[type="checkbox"]').forEach((b) => { b.checked = true; });
  updatePlaylistSummary();
});
els.playlistSelectNoneBtn.addEventListener("click", () => {
  els.playlistList.querySelectorAll('input[type="checkbox"]').forEach((b) => { b.checked = false; });
  updatePlaylistSummary();
});
els.playlistAddBtn.addEventListener("click", onPlaylistAddToQueue);
renderQueue();

/* ---------------- Olaylar ---------------- */
els.form.addEventListener("submit", (e) => { e.preventDefault(); onAnalyze(); });
els.input.addEventListener("input", () => { els.clearBtn.hidden = !els.input.value; if (els.input.value) showUrlError(""); });
els.clearBtn.addEventListener("click", () => { els.input.value = ""; els.clearBtn.hidden = true; els.input.focus(); });
els.changeBtn.addEventListener("click", () => { els.result.hidden = true; els.playlistSection.hidden = true; currentPlaylist = null; els.input.value = ""; els.clearBtn.hidden = true; els.input.focus(); });
els.pasteBtn.addEventListener("click", async () => {
  try {
    const t = await navigator.clipboard.readText();
    if (!t) { toast("Pano boş görünüyor.", "warn"); return; }
    els.input.value = t.trim(); els.clearBtn.hidden = false;
    if (isYouTube(t) || looksLikeGenericUrl(t)) onAnalyze(t); else toast("Panodaki metin bir video linki değil, yine de kutuya alındı.", "warn");
  } catch { toast("Tarayıcı pano erişimini engelledi. Ctrl+V ile yapıştırmayı deneyin.", "warn"); els.input.focus(); }
});
document.querySelectorAll(".mode").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".mode").forEach((x) => { x.classList.remove("active"); x.setAttribute("aria-selected", "false"); });
  b.classList.add("active"); b.setAttribute("aria-selected", "true");
  currentMode = b.dataset.mode;
  if (!els.result.hidden) renderFormats();
}));
els.downloadBtn.addEventListener("click", onDownload);
els.proxySelect.addEventListener("change", () => { settings.proxyMethod = normalizeProxyMethod(els.proxySelect.value); els.proxySelect.value = settings.proxyMethod; saveSettings(settings); });
els.localToggle.addEventListener("change", () => { settings.useLocal = els.localToggle.checked; saveSettings(settings); });
document.addEventListener("paste", (e) => {
  const text = (e.clipboardData || window.clipboardData)?.getData("text") || "";
  if (document.activeElement === els.input) return;
  if (isYouTube(text) || looksLikeGenericUrl(text)) { els.input.value = text.trim(); els.clearBtn.hidden = false; onAnalyze(text); }
});

els.clearHistoryBtn.addEventListener("click", () => { saveHistory([]); toast("Geçmiş temizlendi."); });

/* ---------------- Başlangıç ---------------- */
els.proxySelect.value = normalizeProxyMethod(settings.proxyMethod);
els.localToggle.checked = !!settings.useLocal;
renderHistory();
