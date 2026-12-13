package app.zoink.domain

import java.util.Locale

/**
 * Faz B saf domain modeli: extractor'dan bağımsız kendi veri modelimiz.
 *
 * Seçim mantığı burada (ağ/Android/NewPipe bağımlılığı yok) yaşar ve birim
 * testlerle doğrulanır. NewPipe tipleri yalnızca data katmanında bu modele
 * çevrilir (bkz. NewPipeAnalyzer).
 *
 * Ürün kuralı (plan §3.2/§3.4): sessiz video asla sunulmaz. Video-only akım
 * yalnızca ses-only bir akımla MP4'e birleştirilebilecekse (avc1+mp4a ailesi)
 * seçenek olur; WebM/Opus çiftleri listelenmez, kullanıcıya not düşülür.
 *
 * Liste kuralı (kullanıcı isteği, Faz B): sınırlı kalite basamağı yok —
 * extractor verisindeki TÜM farklı yükseklikler ve TÜM farklı ses
 * bitrate/codec kombinasyonları, her satırda boyut tahmini ile listelenir.
 */

enum class StreamKind { PROGRESSIVE, VIDEO_ONLY, AUDIO_ONLY }

data class StreamCandidate(
    val url: String,
    val kind: StreamKind,
    /** Küçük harfli konteyner takısı: "mp4", "webm", "m4a", "opus", "3gp"... */
    val container: String,
    /** Küçük harfli codec ipucu: "avc1...", "vp9...", "av01...", "mp4a...", "opus". Yoksa null. */
    val codec: String? = null,
    val height: Int? = null,
    val fps: Int = 0,
    /** Kbps cinsinden bitrate; bilinmiyorsa 0. */
    val bitrateKbps: Int = 0,
    /** Bayt; bilinmiyorsa -1. */
    val contentLength: Long = -1,
) {
    val isMp4Container: Boolean get() = container == "mp4"

    /** MediaMuxer/MP4 ile birleştirilebilir video: MP4 konteyner + avc1 (veya codec bilinmiyor). */
    val isMergeableMp4Video: Boolean
        get() = kind == StreamKind.VIDEO_ONLY &&
            isMp4Container &&
            (codec == null || codec.startsWith("avc"))

    /** MP4 birleştirmesi için uygun ses: m4a konteyneri veya mp4a codec'i. */
    val isM4aAudio: Boolean
        get() = kind == StreamKind.AUDIO_ONLY &&
            (container == "m4a" || codec?.startsWith("mp4a") == true)
}

enum class OptionKind { PROGRESSIVE_VIDEO, MERGED_VIDEO, AUDIO_ONLY }

data class FormatOption(
    val id: String,
    val kind: OptionKind,
    /** "MP4 720p (birleştirilir)", "MP4 360p (doğrudan)", "M4A 128 kbps (ses)"... */
    val label: String,
    /** Dosya adına giden kısa kalite etiketi: "720p", "720p60", "128 kbps". */
    val qualityLabel: String,
    val containerSuffix: String,
    val mimeType: String,
    val video: StreamCandidate? = null,
    val audio: StreamCandidate? = null,
    val height: Int? = null,
    /** Tahmini toplam bayt; bilinmiyorsa null (uydurma sayı yazılmaz). */
    val estimatedBytes: Long? = null,
    /** true: contentLength'lerden kesin; false: bitrate×süre yaklaşık hesabı. */
    val sizeIsExact: Boolean = false,
) {
    val isVideo: Boolean get() = kind != OptionKind.AUDIO_ONLY

    val sizeLabel: String
        get() = estimatedBytes?.let { bytes ->
            (if (sizeIsExact) "" else "~") + formatBytes(bytes)
        } ?: "boyut bilinmiyor"

    /** Satır alt açıklaması için kısa özet: "720p · MP4 · avc1 · ~18,4 MB". */
    val detailLabel: String
        get() {
            val parts = mutableListOf<String>()
            parts += qualityLabel
            parts += containerLabel(containerSuffix)
            val codecText = (video?.codec ?: audio?.codec)?.takeIf { it.isNotBlank() }
            if (codecText != null) parts += codecText
            parts += sizeLabel
            return parts.joinToString(" · ")
        }
}

data class VideoInfo(
    val title: String,
    val uploader: String,
    val durationSec: Long,
    val options: List<FormatOption>,
    val notes: List<String> = emptyList(),
)

data class SelectionResult(
    val options: List<FormatOption>,
    val notes: List<String>,
)

/**
 * Ham bitrate değerini kbps'e normalize eder. Extractor kimi zaman bps
 * (örn. 128000) kimi zaman kbps (örn. 128) verir; ses bitrate'leri 10000
 * kbps'in altında olduğu için eşik güvenlidir. Bilinmeyen (≤0) 0 döner.
 */
fun normalizeBitrateKbps(raw: Int): Int = when {
    raw <= 0 -> 0
    raw >= 10_000 -> raw / 1000
    else -> raw
}

/**
 * Boyut tahmini: contentLength biliniyorsa kesin değer; yoksa
 * bitrate (kbps) × süre (sn) / 8 formülüyle yaklaşık değer; ikisi de
 * yoksa null ("boyut bilinmiyor" gösterilir, sayı uydurulmaz).
 */
fun estimateSizeBytes(contentLength: Long, bitrateKbps: Int, durationSec: Long): Long? {
    if (contentLength > 0) return contentLength
    if (bitrateKbps > 0 && durationSec > 0) {
        return bitrateKbps * 1000L * durationSec / 8L
    }
    return null
}

private data class SizeEstimate(val bytes: Long?, val exact: Boolean)

private fun singleEstimate(candidate: StreamCandidate, durationSec: Long): SizeEstimate {
    val bytes = estimateSizeBytes(candidate.contentLength, candidate.bitrateKbps, durationSec)
    return SizeEstimate(bytes, exact = bytes != null && candidate.contentLength > 0)
}

/** Çift (video+ses) boyut tahmini: ikisi de kesin ise kesin, biri yaklaşık ise yaklaşık. */
private fun pairEstimate(
    video: StreamCandidate,
    audio: StreamCandidate,
    durationSec: Long,
): SizeEstimate {
    val v = singleEstimate(video, durationSec)
    val a = singleEstimate(audio, durationSec)
    if (v.bytes == null && a.bytes == null) return SizeEstimate(null, exact = false)
    val total = (v.bytes ?: 0L) + (a.bytes ?: 0L)
    return SizeEstimate(total, exact = v.exact && a.exact)
}

fun containerLabel(container: String): String = when (container.lowercase(Locale.US)) {
    "mp4" -> "MP4"
    "webm" -> "Webm"
    "3gp" -> "3GP"
    "m4a" -> "M4A"
    "opus" -> "Opus"
    else -> container.uppercase(Locale.US).ifBlank { "MP4" }
}

object FormatSelector {

    /**
     * Gerçek akış listelerinden kullanıcı seçeneklerini TÜM yükseklikler ve
     * TÜM ses kombinasyonlarıyla türetir (uydurma yok):
     * - Her farklı yükseklik için en iyi avc1/MP4 video-only + en iyi m4a
     *   sesi çifti: "MP4 <h>p (birleştirilir)".
     * - Her farklı yükseklikte progressive muxed: "MP4 <h>p (doğrudan)".
     * - Her farklı (konteyner, bitrate) ses kombinasyonu: "M4A 128 kbps (ses)".
     * WebM video-only çiftleri MP4'e giremez: listelenmez, not düşülür.
     */
    fun build(
        progressives: List<StreamCandidate>,
        videoOnly: List<StreamCandidate>,
        audios: List<StreamCandidate>,
        durationSec: Long = 0,
    ): SelectionResult {
        val notes = mutableListOf<String>()

        val mergeAudio = audios
            .filter { it.isM4aAudio && it.url.isNotBlank() }
            .maxWithOrNull(
                compareBy<StreamCandidate> { it.bitrateKbps }.thenBy { it.contentLength }
            )

        val mergedOptions = mutableListOf<FormatOption>()
        if (mergeAudio != null) {
            val bestByHeight = videoOnly
                .filter { it.isMergeableMp4Video && it.height != null && it.url.isNotBlank() }
                .groupBy { it.height!! }
                .mapValues { (_, group) ->
                    group.maxWithOrNull(
                        compareBy<StreamCandidate> { it.bitrateKbps }
                            .thenBy { it.fps }
                            .thenBy { it.contentLength }
                    )!!
                }
            for ((height, video) in bestByHeight) {
                val estimate = pairEstimate(video, mergeAudio, durationSec)
                val quality = qualityLabelFor(height, video.fps)
                mergedOptions += FormatOption(
                    id = "merged-$height-${video.url.hashCode()}",
                    kind = OptionKind.MERGED_VIDEO,
                    label = "MP4 $quality (birleştirilir)",
                    qualityLabel = quality,
                    containerSuffix = "mp4",
                    mimeType = "video/mp4",
                    video = video,
                    audio = mergeAudio,
                    height = height,
                    estimatedBytes = estimate.bytes,
                    sizeIsExact = estimate.exact,
                )
            }
        }
        if (mergedOptions.isEmpty()) {
            val hasMp4Video = videoOnly.any { it.isMergeableMp4Video && it.url.isNotBlank() }
            val hasWebmOnly = videoOnly.any { it.container == "webm" && it.url.isNotBlank() }
            when {
                hasMp4Video && mergeAudio == null ->
                    notes += "Bu videoda MP4 ile birleştirilebilecek eşleşen ses akışı (M4A) " +
                        "bulunamadı; ses seçeneğini veya aşağıdaki hazır seçenekleri dene."
                hasWebmOnly ->
                    notes += "Bu videonun akışları WebM/Opus; MP4'e birleştirilemiyor ve " +
                        "sessiz video sunulmuyor. Ses seçeneğini deneyebilirsin."
            }
        }

        // Aynı yükseklikte farklı konteynerler (örn. MP4 360p + Webm 360p) ayrı satırlar olur.
        val progressiveOptions = progressives
            .filter { it.url.isNotBlank() }
            .groupBy { it.height to it.container.lowercase(Locale.US) }
            .map { (height, group) ->
                group.maxWithOrNull(
                    compareBy<StreamCandidate> { it.bitrateKbps }
                        .thenBy { it.fps }
                        .thenBy { it.contentLength }
                )!!
            }
            .map { candidate ->
                val estimate = singleEstimate(candidate, durationSec)
                val contLabel = containerLabel(candidate.container)
                val quality = candidate.height?.let { qualityLabelFor(it, candidate.fps) }
                    ?: contLabel
                FormatOption(
                    id = "progressive-${candidate.container}-${candidate.height ?: 0}-${candidate.url.hashCode()}",
                    kind = OptionKind.PROGRESSIVE_VIDEO,
                    label = "$contLabel $quality (doğrudan)",
                    qualityLabel = quality,
                    containerSuffix = candidate.container.ifBlank { "mp4" },
                    mimeType = mimeFor(candidate.container, isAudio = false),
                    video = candidate,
                    height = candidate.height,
                    estimatedBytes = estimate.bytes,
                    sizeIsExact = estimate.exact,
                )
            }

        val audioOptionsList = audioOptions(audios, durationSec)

        val videoOptions = (mergedOptions + progressiveOptions).sortedWith(
            compareByDescending<FormatOption> { it.height ?: -1 }
                .thenBy { if (it.kind == OptionKind.MERGED_VIDEO) 0 else 1 }
                .thenBy { it.label }
        )
        val options = videoOptions + audioOptionsList

        if (options.isEmpty()) {
            notes += "Bu video için indirilebilir format bulunamadı."
        }
        return SelectionResult(options, notes)
    }

    /**
     * Varsayılan seçim: videoda 720p çifti (yoksa ≤720 en yüksek, yoksa en
     * yüksek video); seste en yüksek bitrateli m4a (yoksa en yüksek ses).
     */
    fun defaultOption(options: List<FormatOption>, preferAudio: Boolean): FormatOption? {
        if (options.isEmpty()) return null
        if (preferAudio) {
            return options.firstOrNull { it.kind == OptionKind.AUDIO_ONLY && it.containerSuffix == "m4a" }
                ?: options.firstOrNull { it.kind == OptionKind.AUDIO_ONLY }
                ?: options.firstOrNull()
        }
        val merged = options.filter { it.kind == OptionKind.MERGED_VIDEO }
        return merged.firstOrNull { it.height == 720 }
            ?: merged.filter { (it.height ?: 0) <= 720 }.maxByOrNull { it.height ?: 0 }
            ?: merged.maxByOrNull { it.height ?: 0 }
            ?: options.firstOrNull { it.isVideo }
            ?: options.firstOrNull()
    }

    private fun qualityLabelFor(height: Int, fps: Int): String =
        if (fps > 30) "${height}p$fps" else "${height}p"

    private fun audioOptions(
        audios: List<StreamCandidate>,
        durationSec: Long,
    ): List<FormatOption> {
        val usable = audios.filter { it.url.isNotBlank() }
        if (usable.isEmpty()) return emptyList()

        // Tüm farklı (konteyner, bitrate) kombinasyonları; aynı gruptan en uzun olanı al.
        val bestByGroup = usable
            .groupBy { it.container.lowercase(Locale.US) to it.bitrateKbps }
            .values
            .mapNotNull { group -> group.maxByOrNull { it.contentLength } }
            .sortedWith(
                compareByDescending<StreamCandidate> { it.bitrateKbps }
                    .thenBy { if (it.isM4aAudio) 0 else 1 }
                    .thenBy { it.container }
            )

        return bestByGroup.map { candidate ->
            val estimate = singleEstimate(candidate, durationSec)
            val contLabel = audioContainerLabel(candidate)
            FormatOption(
                id = "audio-${candidate.container}-${candidate.bitrateKbps}-${candidate.url.hashCode()}",
                kind = OptionKind.AUDIO_ONLY,
                label = if (candidate.bitrateKbps > 0) {
                    "$contLabel ${candidate.bitrateKbps} kbps (ses)"
                } else {
                    "$contLabel (ses)"
                },
                qualityLabel = if (candidate.bitrateKbps > 0) {
                    "${candidate.bitrateKbps} kbps"
                } else {
                    contLabel
                },
                containerSuffix = candidate.container.ifBlank { if (candidate.isM4aAudio) "m4a" else "webm" },
                mimeType = mimeFor(candidate.container, isAudio = true),
                audio = candidate,
                height = null,
                estimatedBytes = estimate.bytes,
                sizeIsExact = estimate.exact,
            )
        }
    }

    private fun audioContainerLabel(candidate: StreamCandidate): String =
        when (candidate.container.lowercase(Locale.US)) {
            "m4a" -> "M4A"
            "opus" -> "Opus"
            "webm" -> if (candidate.codec?.startsWith("opus") == true) "WebM (Opus)" else "Webm"
            else -> containerLabel(candidate.container)
        }

    private fun mimeFor(container: String, isAudio: Boolean): String =
        when (container.lowercase(Locale.US)) {
            "mp4" -> if (isAudio) "audio/mp4" else "video/mp4"
            "m4a" -> "audio/mp4"
            "webm" -> if (isAudio) "audio/webm" else "video/webm"
            "opus" -> "audio/webm"
            "3gp" -> "video/3gpp"
            else -> if (isAudio) "audio/mp4" else "video/mp4"
        }
}

/** "1280x720", "720p", "720p60" gibi çözünürlük metinlerinden yüksekliği çıkarır. */
fun parseHeight(resolution: String?): Int? {
    val text = resolution?.trim()?.lowercase(Locale.US) ?: return null
    if (text.isEmpty()) return null
    val candidate = if ('x' in text) text.substringAfter('x') else text
    val digits = candidate.takeWhile { it.isDigit() }
    val value = digits.toIntOrNull() ?: return null
    return value.takeIf { it in 16..8640 }
}

/** Saniye cinsinden süreyi "3:24" / "1:02:15" biçimine çevirir. */
fun formatDuration(durationSec: Long): String {
    if (durationSec <= 0) return "0:00"
    val hours = durationSec / 3600
    val minutes = (durationSec % 3600) / 60
    val seconds = durationSec % 60
    return if (hours > 0) {
        String.format(Locale.US, "%d:%02d:%02d", hours, minutes, seconds)
    } else {
        String.format(Locale.US, "%d:%02d", minutes, seconds)
    }
}

/** Bayt sayısını B/KB/MB/GB kısa biçimine çevirir (Türkçe ondalık virgül). */
fun formatBytes(bytes: Long): String {
    if (bytes <= 0) return "0 B"
    val kb = bytes / 1024.0
    val mb = kb / 1024.0
    val gb = mb / 1024.0
    val tr = Locale("tr", "TR")
    return when {
        gb >= 1 -> String.format(tr, "%.1f GB", gb)
        mb >= 1 -> String.format(tr, "%.1f MB", mb)
        kb >= 1 -> String.format(tr, "%.1f KB", kb)
        else -> "$bytes B"
    }
}

object FileNaming {

    private val illegalChars = "\\/:*?\"<>|".toSet()

    /** MediaStore/Dosya adı için güvenli başlık: yasak karakterler boşluğa, en fazla 60 karakter. */
    fun sanitize(title: String, fallback: String = "zoink-video"): String {
        val cleaned = title
            .map { ch -> if (ch.isISOControl() || ch in illegalChars) ' ' else ch }
            .joinToString("")
            .replace(Regex("\\s+"), " ")
            .trim()
            .trim('.', ' ')
            .take(60)
            .trim()
        return cleaned.ifBlank { fallback }
    }

    fun displayName(title: String, qualityLabel: String, suffix: String): String {
        val safeTitle = sanitize(title)
        val suffixClean = suffix.lowercase(Locale.US).trimStart('.').ifBlank { "mp4" }
        return "$safeTitle - $qualityLabel.$suffixClean"
    }
}
