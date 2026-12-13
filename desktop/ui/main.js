// Zoink masaüstü iskeleti (Faz C) — tek iş: Rust tarafındaki
// `tool_versions` komutunu çağırıp sidecar sürümlerini göstermek.
// Tam indirme motoru (analiz/indirme/ilerleme) sonraki adımdadır;
// bu dosya bilinçli olarak daha fazlasını yapmaz.
//
// Tauri API kullanımı: bundler olmadığı için `withGlobalTauri` ile
// gelen köprü kullanılır (@tauri-apps/api paketi package.json'da
// pinli durur; ileride bundler'lı yapıya geçişte import'a çevrilir).

var SOURCE_LABELS = {
  sidecar: "gömülü sidecar",
  "app-dir": "uygulama yanı",
  "dev-binaries": "geliştirme binaries/",
  path: "PATH"
};

function $(id) { return document.getElementById(id); }

function toast(msg, kind) {
  var box = $("toast-container");
  if (!box) return;
  var el = document.createElement("div");
  el.className = "toast" + (kind ? " " + kind : "");
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(function () {
    el.classList.add("out");
    setTimeout(function () { el.remove(); }, 350);
  }, 4200);
}

function renderTool(elId, label, tool) {
  var el = $(elId);
  if (!el) return;
  if (tool && tool.ok) {
    var src = SOURCE_LABELS[tool.source] || tool.source || "?";
    el.className = "tool-status ok";
    el.textContent = tool.versionLine + " · " + src;
  } else {
    el.className = "tool-status err";
    el.textContent = (tool && tool.error) || (label + " bulunamadı.");
  }
}

async function checkTools() {
  var btn = $("check-btn");
  var section = $("tools-section");
  var summary = $("tools-summary");
  var note = $("tools-note");

  section.hidden = false;
  $("tool-ytdlp").className = "tool-status";
  $("tool-ytdlp").textContent = "Soruluyor...";
  $("tool-ffmpeg").className = "tool-status";
  $("tool-ffmpeg").textContent = "Soruluyor...";
  summary.textContent = "";
  note.textContent = "";
  btn.disabled = true;

  try {
    var tauri = window.__TAURI__;
    if (!tauri || !tauri.core || typeof tauri.core.invoke !== "function") {
      // Tarayıcıda önizleme: Tauri komutu yoktur, dürüstçe söyle.
      $("tool-ytdlp").className = "tool-status err";
      $("tool-ytdlp").textContent = "Tauri köprüsü yok (bu sayfa uygulamanın dışında, tarayıcıda açıldı).";
      $("tool-ffmpeg").className = "tool-status err";
      $("tool-ffmpeg").textContent = "Araç sürümleri yalnızca masaüstü uygulamasında sorulabilir.";
      summary.textContent = "köprü yok";
      return;
    }

    var res = await tauri.core.invoke("tool_versions");
    renderTool("tool-ytdlp", "yt-dlp", res.ytDlp);
    renderTool("tool-ffmpeg", "ffmpeg", res.ffmpeg);

    var okCount = (res.ytDlp && res.ytDlp.ok ? 1 : 0) + (res.ffmpeg && res.ffmpeg.ok ? 1 : 0);
    summary.textContent = okCount + "/2 araç hazır";
    if (okCount === 2) {
      note.textContent = "İki araç da çalışıyor. İndirme motoru bir sonraki adımda bu komutların üstüne kurulacak.";
      toast("yt-dlp ve ffmpeg bulundu.");
    } else {
      note.textContent = "Bazı araçlar bulunamadı. Kurulumu onarın ya da araçları PATH'e ekleyip yeniden deneyin.";
      toast("Bazı araçlar bulunamadı.", "err");
    }
  } catch (err) {
    $("tool-ytdlp").className = "tool-status err";
    $("tool-ytdlp").textContent = "Sorgu başarısız: " + err;
    $("tool-ffmpeg").className = "tool-status err";
    $("tool-ffmpeg").textContent = "Sorgu başarısız: " + err;
    summary.textContent = "hata";
  } finally {
    btn.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", function () {
  var form = $("url-form");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      checkTools();
    });
  }
  var btn = $("check-btn");
  if (btn) {
    // Form submit zaten buton tıklamasını kapsar; yine de doğrudan
    // tıklama için (focus vb.) submit akışına bırakıyoruz.
    btn.addEventListener("click", function () {
      if (form && !form.checkValidity()) return;
    });
  }
});
