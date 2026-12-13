package app.zoink.data

import app.zoink.domain.FormatSelector
import app.zoink.domain.StreamCandidate
import app.zoink.domain.StreamKind
import app.zoink.domain.VideoInfo
import app.zoink.domain.normalizeBitrateKbps
import app.zoink.domain.parseHeight
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout
import org.schabi.newpipe.extractor.NewPipe
import org.schabi.newpipe.extractor.stream.AudioStream
import org.schabi.newpipe.extractor.stream.StreamInfo
import org.schabi.newpipe.extractor.stream.VideoStream
import java.util.Locale

/**
 * YouTube analizini NewPipeExtractor üzerinden yapar ve sonucu kendi domain
 * modeline (VideoInfo + FormatOption) çevirir. Ağ çağrısı Dispatchers.IO'da,
 * 45 saniye zaman aşımlı koşar; hata durumunda ham istisna yukarı çıkar ve
 * UI katmanı UserError ile Türkçeye çevirir.
 */
class NewPipeAnalyzer {

    suspend fun analyze(canonicalYoutubeUrl: String): VideoInfo = withContext(Dispatchers.IO) {
        NewPipeInit.init()
        withTimeout(ANALYZE_TIMEOUT_MS) {
            val info = NewPipe.getService(0).getStreamInfo(canonicalYoutubeUrl)
            info.toDomain()
        }
    }

    private fun StreamInfo.toDomain(): VideoInfo {
        val progressives = videoStreams.map { it.toCandidate(StreamKind.PROGRESSIVE) }
        val videoOnly = videoOnlyStreams.map { it.toCandidate(StreamKind.VIDEO_ONLY) }
        val audios = audioStreams.map { it.toCandidate() }
        val selection = FormatSelector.build(
            progressives = progressives,
            videoOnly = videoOnly,
            audios = audios,
            durationSec = duration.coerceAtLeast(0),
        )
        return VideoInfo(
            title = name?.trim().orEmpty().ifBlank { "Başlıksız video" },
            uploader = uploaderName?.trim().orEmpty(),
            durationSec = duration.coerceAtLeast(0),
            options = selection.options,
            notes = selection.notes,
        )
    }

    private fun VideoStream.toCandidate(kind: StreamKind): StreamCandidate {
        val item = itagItem
        val codecText = runCatching { codec }.getOrNull()
            ?: item?.codec
        return StreamCandidate(
            url = url.orEmpty(),
            kind = kind,
            container = format?.suffix?.lowercase(Locale.US).orEmpty(),
            codec = codecText?.lowercase(Locale.US)?.substringBefore('.')?.trim(),
            height = item?.height?.takeIf { it > 0 }
                ?: parseHeight(resolution)
                ?: parseHeight(item?.resolutionString),
            fps = runCatching { fps }.getOrDefault(0),
            bitrateKbps = normalizeBitrateKbps(runCatching { bitrate }.getOrDefault(-1)),
            contentLength = item?.contentLength ?: -1,
        )
    }

    private fun AudioStream.toCandidate(): StreamCandidate {
        val item = itagItem
        val normalizedBitrate = normalizeBitrateKbps(
            averageBitrate.takeIf { it > 0 } ?: runCatching { bitrate }.getOrDefault(0)
        )
        val codecText = runCatching { codec }.getOrNull()
            ?: item?.codec
        return StreamCandidate(
            url = url.orEmpty(),
            kind = StreamKind.AUDIO_ONLY,
            container = format?.suffix?.lowercase(Locale.US).orEmpty(),
            codec = codecText?.lowercase(Locale.US)?.substringBefore('.')?.trim(),
            height = null,
            fps = 0,
            bitrateKbps = normalizedBitrate,
            contentLength = item?.contentLength ?: -1,
        )
    }

    companion object {
        private const val ANALYZE_TIMEOUT_MS = 45_000L
    }
}
