package app.zoink.download

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import app.zoink.MainActivity
import app.zoink.R
import app.zoink.domain.FileNaming
import app.zoink.domain.FormatOption
import app.zoink.domain.OptionKind
import app.zoink.domain.UserError
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.launch
import java.io.File
import java.util.concurrent.CancellationException
import java.util.concurrent.atomic.AtomicLong

/**
 * Tek işlik indirme servisi (MVP eşzamanlılık = 1, plan §3.4): foreground
 * service (dataSync) olarak kullanıcı butonu ile başlatılır, ilerlemeyi
 * bildirime ve DownloadBus üzerinden UI'a yazar. İşlem bitince dosyayı
 * MediaStore'a (Downloads/Zoink veya Music/Zoink) teslim eder.
 */
class DownloadService : Service() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var job: Job? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ensureChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_CANCEL) {
            if (job?.isActive != true) stopSelf()
            job?.cancel()
            return START_NOT_STICKY
        }
        val params = intent?.let { parseParams(it) } ?: run {
            stopSelf()
            return START_NOT_STICKY
        }
        startForegroundCompat(buildProgressNotification(params.fileLabel, percent = null, status = "İndirme başlıyor"))
        job?.cancel()
        job = scope.launch { runDownload(params) }
        return START_STICKY
    }

    override fun onDestroy() {
        job?.cancel()
        scope.cancel()
        super.onDestroy()
    }

    // ------------------------------------------------------------------ iş

    private suspend fun runDownload(params: DownloadParams) {
        val selfJob = currentCoroutineContext()[Job]
        val isCancelled: () -> Boolean = { selfJob?.isActive != true }
        val workDir = File(cacheDir, "zoink_dl").apply { mkdirs() }
        val videoFile = File(workDir, "stream_video.bin")
        val audioFile = File(workDir, "stream_audio.bin")
        val mergedFile = File(workDir, "merged.mp4")
        val displayName = FileNaming.displayName(params.title, params.qualityLabel, params.suffix)
        val videoBytes = AtomicLong(0)
        val audioBytes = AtomicLong(0)
        val totalBytes = listOf(params.videoLength, params.audioLength)
            .filter { it > 0 }
            .sum()
            .takeIf { it > 0 } ?: -1L
        var lastNotifyNs = 0L

        fun reportProgress() {
            val now = System.nanoTime()
            if (now - lastNotifyNs < NOTIFY_THROTTLE_NS) return
            lastNotifyNs = now
            val done = videoBytes.get() + audioBytes.get()
            val percent = if (totalBytes > 0) {
                ((done * 100) / totalBytes).toInt().coerceIn(0, 100)
            } else {
                null
            }
            val status = if (percent != null) "İndiriliyor · %$percent" else "İndiriliyor"
            DownloadBus.state.value = DownloadState.Running(percent, status, displayName)
            val manager = getSystemService(NotificationManager::class.java)
            manager.notify(NOTIFICATION_ID, buildProgressNotification(displayName, percent, status))
        }

        try {
            DownloadBus.state.value = DownloadState.Running(null, "İndiriliyor", displayName)
            lastNotifyNs = 0L
            reportProgress()

            when (params.kind) {
                OptionKind.AUDIO_ONLY -> {
                    val audioUrl = params.audioUrl
                    if (audioUrl.isNullOrBlank()) throw IllegalStateException("Ses adresi yok")
                    FileDownloader.download(audioUrl, audioFile, isCancelled) { downloaded ->
                        audioBytes.set(downloaded)
                        reportProgress()
                    }
                    MediaStoreWriter.write(this, audioFile, displayName, params.mimeType, isAudio = true)
                }
                OptionKind.PROGRESSIVE_VIDEO -> {
                    val videoUrl = params.videoUrl
                    if (videoUrl.isNullOrBlank()) throw IllegalStateException("Video adresi yok")
                    FileDownloader.download(videoUrl, videoFile, isCancelled) { downloaded ->
                        videoBytes.set(downloaded)
                        reportProgress()
                    }
                    MediaStoreWriter.write(this, videoFile, displayName, params.mimeType, isAudio = false)
                }
                OptionKind.MERGED_VIDEO -> {
                    val videoUrl = params.videoUrl
                    val audioUrl = params.audioUrl
                    if (videoUrl.isNullOrBlank() || audioUrl.isNullOrBlank()) {
                        throw IllegalStateException("Birleştirme adresleri eksik")
                    }
                    FileDownloader.download(videoUrl, videoFile, isCancelled) { downloaded ->
                        videoBytes.set(downloaded)
                        reportProgress()
                    }
                    if (isCancelled()) throw CancellationException("cancelled")
                    FileDownloader.download(audioUrl, audioFile, isCancelled) { downloaded ->
                        audioBytes.set(downloaded)
                        reportProgress()
                    }
                    DownloadBus.state.value =
                        DownloadState.Running(100, "Birleştiriliyor", displayName)
                    notifyProgress(displayName, 100, "Birleştiriliyor")
                    Remuxer.mux(videoFile, audioFile, mergedFile, isCancelled)
                    if (!Remuxer.hasAudioAndVideo(mergedFile)) {
                        throw Remuxer.MuxException(
                            "Bu format birleştirilemedi (ses/video izi doğrulanamadı); " +
                                "ses (M4A) veya 360p seçeneğini dene."
                        )
                    }
                    MediaStoreWriter.write(this, mergedFile, displayName, params.mimeType, isAudio = false)
                }
            }

            deleteQuietly(mergedFile)
            deleteQuietly(videoFile)
            deleteQuietly(audioFile)
            DownloadBus.state.value = DownloadState.Done("İndirildi: $displayName")
            notifyFinal(
                title = "İndirildi",
                text = displayName,
            )
        } catch (e: CancellationException) {
            deleteQuietly(mergedFile)
            deleteQuietly(videoFile)
            deleteQuietly(audioFile)
            DownloadBus.state.value = DownloadState.Cancelled
            notifyFinal(title = "İndirme iptal edildi", text = displayName)
        } catch (e: Remuxer.MuxException) {
            deleteQuietly(mergedFile)
            deleteQuietly(videoFile)
            deleteQuietly(audioFile)
            val message = e.message ?: "Bu format birleştirilemedi; ses (M4A) veya 360p seçeneğini dene."
            DownloadBus.state.value = DownloadState.Failed(message)
            notifyFinal(title = "Birleştirilemedi", text = message)
        } catch (e: Exception) {
            deleteQuietly(mergedFile)
            deleteQuietly(videoFile)
            deleteQuietly(audioFile)
            val message = UserError.fromThrowable(e)
            DownloadBus.state.value = DownloadState.Failed(message)
            notifyFinal(title = "İndirme başarısız", text = message)
        } finally {
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
        }
    }

    private fun notifyProgress(fileLabel: String, percent: Int?, status: String) {
        val manager = getSystemService(NotificationManager::class.java)
        manager.notify(NOTIFICATION_ID, buildProgressNotification(fileLabel, percent, status))
    }

    // ------------------------------------------------------------- bildirim

    private fun ensureChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val manager = getSystemService(NotificationManager::class.java)
            if (manager.getNotificationChannel(CHANNEL_ID) == null) {
                val channel = NotificationChannel(
                    CHANNEL_ID,
                    "İndirmeler",
                    NotificationManager.IMPORTANCE_LOW,
                ).apply { description = "Zoink indirme ilerlemesi" }
                manager.createNotificationChannel(channel)
            }
        }
    }

    private fun openAppIntent(): PendingIntent {
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        return PendingIntent.getActivity(
            this,
            REQUEST_OPEN_APP,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    private fun cancelIntent(): PendingIntent {
        val intent = Intent(this, DownloadService::class.java).setAction(ACTION_CANCEL)
        return PendingIntent.getService(
            this,
            REQUEST_CANCEL,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    private fun buildProgressNotification(
        fileLabel: String,
        percent: Int?,
        status: String,
    ): Notification {
        val builder = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_stat_zoink)
            .setContentTitle("Zoink indiriyor")
            .setContentText(status)
            .setSubText(fileLabel)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setContentIntent(openAppIntent())
            .addAction(android.R.drawable.ic_menu_delete, "İptal et", cancelIntent())
        if (percent != null) {
            builder.setProgress(100, percent, false)
        } else {
            builder.setProgress(0, 0, true)
        }
        return builder.build()
    }

    private fun notifyFinal(title: String, text: String) {
        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_stat_zoink)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setAutoCancel(true)
            .setContentIntent(openAppIntent())
            .build()
        val manager = getSystemService(NotificationManager::class.java)
        manager.notify(FINAL_NOTIFICATION_ID, notification)
    }

    private fun startForegroundCompat(notification: Notification) {
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC,
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun deleteQuietly(file: File) {
        runCatching { if (file.exists()) file.delete() }
    }

    // ------------------------------------------------------------- parametre

    private data class DownloadParams(
        val kind: OptionKind,
        val videoUrl: String?,
        val audioUrl: String?,
        val title: String,
        val qualityLabel: String,
        val suffix: String,
        val mimeType: String,
        val videoLength: Long,
        val audioLength: Long,
        val fileLabel: String,
    )

    private fun parseParams(intent: Intent): DownloadParams? {
        val kind = runCatching {
            OptionKind.valueOf(intent.getStringExtra(EXTRA_KIND) ?: return null)
        }.getOrNull() ?: return null
        val title = intent.getStringExtra(EXTRA_TITLE).orEmpty()
        val quality = intent.getStringExtra(EXTRA_QUALITY).orEmpty()
        val suffix = intent.getStringExtra(EXTRA_SUFFIX)?.ifBlank { "mp4" } ?: "mp4"
        return DownloadParams(
            kind = kind,
            videoUrl = intent.getStringExtra(EXTRA_VIDEO_URL),
            audioUrl = intent.getStringExtra(EXTRA_AUDIO_URL),
            title = title,
            qualityLabel = quality,
            suffix = suffix,
            mimeType = intent.getStringExtra(EXTRA_MIME)?.ifBlank { "video/mp4" } ?: "video/mp4",
            videoLength = intent.getLongExtra(EXTRA_VIDEO_LEN, -1),
            audioLength = intent.getLongExtra(EXTRA_AUDIO_LEN, -1),
            fileLabel = FileNaming.displayName(title, quality, suffix),
        )
    }

    companion object {
        const val ACTION_CANCEL = "app.zoink.download.CANCEL"

        private const val CHANNEL_ID = "zoink_downloads"
        private const val NOTIFICATION_ID = 1001
        private const val FINAL_NOTIFICATION_ID = 1002
        private const val REQUEST_OPEN_APP = 2001
        private const val REQUEST_CANCEL = 2002
        private const val NOTIFY_THROTTLE_NS = 300_000_000L

        private const val EXTRA_KIND = "kind"
        private const val EXTRA_VIDEO_URL = "videoUrl"
        private const val EXTRA_AUDIO_URL = "audioUrl"
        private const val EXTRA_TITLE = "title"
        private const val EXTRA_QUALITY = "quality"
        private const val EXTRA_SUFFIX = "suffix"
        private const val EXTRA_MIME = "mime"
        private const val EXTRA_VIDEO_LEN = "videoLen"
        private const val EXTRA_AUDIO_LEN = "audioLen"

        /** UI'ın bir FormatOption için servisi başlatma intent'i. */
        fun newIntent(context: Context, option: FormatOption, title: String): Intent =
            Intent(context, DownloadService::class.java).apply {
                putExtra(EXTRA_KIND, option.kind.name)
                putExtra(EXTRA_VIDEO_URL, option.video?.url)
                putExtra(EXTRA_AUDIO_URL, option.audio?.url)
                putExtra(EXTRA_TITLE, title)
                putExtra(EXTRA_QUALITY, option.qualityLabel)
                putExtra(EXTRA_SUFFIX, option.containerSuffix)
                putExtra(EXTRA_MIME, option.mimeType)
                putExtra(EXTRA_VIDEO_LEN, option.video?.contentLength ?: -1L)
                putExtra(EXTRA_AUDIO_LEN, option.audio?.contentLength ?: -1L)
            }

        fun cancelIntent(context: Context): Intent =
            Intent(context, DownloadService::class.java).setAction(ACTION_CANCEL)
    }
}
