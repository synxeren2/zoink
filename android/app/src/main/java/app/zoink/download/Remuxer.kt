package app.zoink.download

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import java.io.File
import java.nio.ByteBuffer
import java.util.concurrent.CancellationException

/**
 * MediaExtractor + MediaMuxer kopyalama (remux) birleştirme: yeniden kodlama
 * yok, paketler zaman damgalarıyla tek MP4'e yazılır. Yalnızca uyumlu çiftler
 * desteklenir (avc1 video + mp4a ses); uyumsuzlukta sessiz dosya yerine
 * anlaşılır Türkçe hatayla MuxException fırlatılır.
 */
object Remuxer {

    class MuxException(message: String) : Exception(message)

    private const val MUX_ERROR_MESSAGE =
        "Bu format birleştirilemedi; ses (M4A) veya 360p seçeneğini dene."

    fun mux(videoFile: File, audioFile: File, outputFile: File, isCancelled: () -> Boolean) {
        val videoExtractor = MediaExtractor()
        val audioExtractor = MediaExtractor()
        var muxer: MediaMuxer? = null
        try {
            videoExtractor.setDataSource(videoFile.absolutePath)
            audioExtractor.setDataSource(audioFile.absolutePath)

            val videoTrack = findTrack(videoExtractor, wantVideo = true)
                ?: throw MuxException("Video akışı bulunamadı; $MUX_ERROR_MESSAGE")
            val audioTrack = findTrack(audioExtractor, wantVideo = false)
                ?: throw MuxException("Ses akışı bulunamadı; $MUX_ERROR_MESSAGE")

            if (outputFile.exists()) outputFile.delete()
            outputFile.parentFile?.mkdirs()

            muxer = MediaMuxer(outputFile.absolutePath, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
            val muxVideoTrack = muxer.addTrack(videoExtractor.getTrackFormat(videoTrack))
            val muxAudioTrack = muxer.addTrack(audioExtractor.getTrackFormat(audioTrack))
            muxer.start()

            videoExtractor.selectTrack(videoTrack)
            audioExtractor.selectTrack(audioTrack)

            val buffer = ByteBuffer.allocate(1024 * 1024)
            val info = MediaCodec.BufferInfo()
            var videoDone = false
            var audioDone = false
            var videoBase: Long? = null
            var audioBase: Long? = null
            var videoLastWritten = 0L
            var audioLastWritten = 0L

            while (!videoDone || !audioDone) {
                if (isCancelled()) throw CancellationException("mux cancelled")

                val videoTime = if (videoDone) Long.MAX_VALUE else videoExtractor.sampleTime
                val audioTime = if (audioDone) Long.MAX_VALUE else audioExtractor.sampleTime
                if (videoTime < 0) {
                    videoDone = true
                    continue
                }
                if (audioTime < 0) {
                    audioDone = true
                    continue
                }

                val useVideo = videoTime <= audioTime
                val extractor = if (useVideo) videoExtractor else audioExtractor
                val trackIndex = if (useVideo) muxVideoTrack else muxAudioTrack

                // Her track kendi ilk zaman damgasından başlatılır; yazılan
                // zamanlar track içinde azalmayan tutulur (MediaMuxer şartı).
                val base = if (useVideo) {
                    videoBase ?: extractor.sampleTime.also { videoBase = it }
                } else {
                    audioBase ?: extractor.sampleTime.also { audioBase = it }
                }
                var presentationTime = extractor.sampleTime - base
                if (presentationTime < 0) presentationTime = 0
                val lastWritten = if (useVideo) videoLastWritten else audioLastWritten
                if (presentationTime < lastWritten) presentationTime = lastWritten

                val size = extractor.readSampleData(buffer, 0)
                if (size < 0) {
                    if (useVideo) videoDone = true else audioDone = true
                    continue
                }
                info.set(0, size, presentationTime, extractor.sampleFlags)
                muxer.writeSampleData(trackIndex, buffer, info)
                if (useVideo) videoLastWritten = presentationTime else audioLastWritten = presentationTime
                extractor.advance()
            }
        } catch (e: MuxException) {
            throw e
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            throw MuxException(MUX_ERROR_MESSAGE)
        } finally {
            try {
                muxer?.stop()
            } catch (_: Exception) {
                // Kapatma sırasında zaten durmuş olabilir.
            }
            muxer?.release()
            videoExtractor.release()
            audioExtractor.release()
        }
    }

    /** Çıktının hem video hem ses track'i içerdiğini doğrular (sessiz-video kapısı). */
    fun hasAudioAndVideo(file: File): Boolean {
        val extractor = MediaExtractor()
        return try {
            extractor.setDataSource(file.absolutePath)
            var hasVideo = false
            var hasAudio = false
            for (i in 0 until extractor.trackCount) {
                val mime = extractor.getTrackFormat(i).getString(MediaFormat.KEY_MIME) ?: continue
                if (mime.startsWith("video/")) hasVideo = true
                if (mime.startsWith("audio/")) hasAudio = true
            }
            hasVideo && hasAudio
        } catch (_: Exception) {
            false
        } finally {
            extractor.release()
        }
    }

    private fun findTrack(extractor: MediaExtractor, wantVideo: Boolean): Int? {
        for (i in 0 until extractor.trackCount) {
            val mime = extractor.getTrackFormat(i).getString(MediaFormat.KEY_MIME) ?: continue
            val matches = if (wantVideo) mime.startsWith("video/") else mime.startsWith("audio/")
            if (matches) return i
        }
        return null
    }
}
