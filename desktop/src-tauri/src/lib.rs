//! Zoink masaüstü (Tauri v2) — Faz C iskeleti.
//!
//! Bu adımda yalnızca canlı kanıt komutu var: `tool_versions`.
//! Frontend'deki "Araçları kontrol et" butonu bu komutu çağırır; komut
//! önce gömülü sidecar'ı (yt-dlp / ffmpeg) dener, bulamazsa uygulama
//! yanındaki düz adlı binary'ye, sonra geliştirme klasöründeki
//! hedef-üçlüsü adlı binary'ye, en son PATH'e düşer. Tam indirme motoru
//! (iş yaşam döngüsü, olaylar, iptal) bir sonraki adımdadır — buraya
//! sahte indirme yazılmaz.

use serde::Serialize;
use std::path::PathBuf;
use std::process::Command as StdCommand;

use tauri_plugin_shell::process::CommandEvent;
use tauri_plugin_shell::ShellExt;

#[cfg(all(windows, target_arch = "x86_64"))]
const TARGET_TRIPLE: &str = "x86_64-pc-windows-msvc";
#[cfg(all(windows, target_arch = "aarch64"))]
const TARGET_TRIPLE: &str = "aarch64-pc-windows-msvc";
#[cfg(all(not(windows), target_arch = "x86_64"))]
const TARGET_TRIPLE: &str = "x86_64-unknown-linux-gnu";
#[cfg(all(not(windows), target_arch = "aarch64"))]
const TARGET_TRIPLE: &str = "aarch64-unknown-linux-gnu";

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct ToolResult {
    ok: bool,
    /// "sidecar" | "app-dir" | "dev-binaries" | "path"
    source: Option<String>,
    version_line: Option<String>,
    error: Option<String>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct ToolVersions {
    yt_dlp: ToolResult,
    ffmpeg: ToolResult,
}

fn exe_display_name(name: &str) -> String {
    if cfg!(windows) {
        format!("{name}.exe")
    } else {
        name.to_string()
    }
}

/// Sidecar üzerinden ilk stdout satırını al. Binary yoksa / spawn
/// başarısızsa None döner; çağıran yedek yollara düşer.
async fn sidecar_first_line(app: &tauri::AppHandle, name: &str, arg: &str) -> Option<String> {
    // Not: sidecar() çıplak adı ister ("yt-dlp"), externalBin'deki
    // "binaries/yt-dlp" yolunu değil (resmî Tauri v2 dokümanı).
    let (mut rx, _child) = app.shell().sidecar(name).ok()?.args([arg]).spawn().ok()?;
    let mut first: Option<String> = None;
    while let Some(event) = rx.recv().await {
        match event {
            CommandEvent::Stdout(bytes) => {
                if first.is_none() {
                    let line = String::from_utf8_lossy(&bytes).trim().to_string();
                    if !line.is_empty() {
                        first = Some(line);
                    }
                }
            }
            CommandEvent::Terminated(_) => break,
            _ => {}
        }
    }
    first
}

/// Standart process ile çalıştırıp ilk anlamlı satırı al (stdout,
/// boşsa stderr — bazı ffmpeg derlemeleri sürümü stderr'e yazar).
fn run_first_line<P: AsRef<std::path::Path>>(program: P, arg: &str) -> Option<String> {
    let output = StdCommand::new(program).arg(arg).output().ok()?;
    if !output.status.success() {
        return None;
    }
    for buf in [&output.stdout, &output.stderr] {
        let text = String::from_utf8_lossy(buf);
        if let Some(line) = text.lines().map(|l| l.trim()).find(|l| !l.is_empty()) {
            return Some(line.to_string());
        }
    }
    None
}

/// Sidecar dışındaki yedek adaylar: (kaynak etiketi, program yolu/adı).
fn fallback_candidates(name: &str) -> Vec<(String, PathBuf)> {
    let mut out: Vec<(String, PathBuf)> = Vec::new();

    // 1) Uygulama exe'sinin yanı (kurulum / portable düzen: yt-dlp.exe)
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            out.push(("app-dir".into(), dir.join(exe_display_name(name))));
        }
    }

    // 2) Geliştirme düzeni: src-tauri/binaries/<ad>-<üçlü>(.exe)
    out.push((
        "dev-binaries".into(),
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("binaries")
            .join(format!(
                "{}-{}{}",
                name,
                TARGET_TRIPLE,
                if cfg!(windows) { ".exe" } else { "" }
            )),
    ));

    // 3) PATH (önce .exe'li, sonra uzantısız)
    if cfg!(windows) {
        out.push(("path".into(), PathBuf::from(exe_display_name(name))));
    }
    out.push(("path".into(), PathBuf::from(name)));

    out
}

async fn check_tool(app: &tauri::AppHandle, name: &str, arg: &str) -> ToolResult {
    if let Some(line) = sidecar_first_line(app, name, arg).await {
        return ToolResult {
            ok: true,
            source: Some("sidecar".into()),
            version_line: Some(line),
            error: None,
        };
    }
    for (source, program) in fallback_candidates(name) {
        if let Some(line) = run_first_line(&program, arg) {
            return ToolResult {
                ok: true,
                source: Some(source),
                version_line: Some(line),
                error: None,
            };
        }
    }
    ToolResult {
        ok: false,
        source: None,
        version_line: None,
        error: Some(format!(
            "{name} bulunamadı: gömülü sidecar'a ulaşılamadı, uygulama yanında yok ve PATH'te de yok. Kurulumu onar ya da PATH'e {name} ekle."
        )),
    }
}

#[tauri::command]
async fn tool_versions(app: tauri::AppHandle) -> ToolVersions {
    let yt_dlp = check_tool(&app, "yt-dlp", "--version").await;
    let ffmpeg = check_tool(&app, "ffmpeg", "-version").await;
    ToolVersions { yt_dlp, ffmpeg }
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![tool_versions])
        .run(tauri::generate_context!())
        .expect("Zoink uygulaması başlatılamadı");
}
