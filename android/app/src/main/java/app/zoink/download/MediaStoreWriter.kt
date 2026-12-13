package app.zoink.download

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import java.io.File
import java.io.IOException

/**
 * Bitmiş dosyayı MediaStore'a yazar: video Downloads/Zoink (video/*),
 * ses Music/Zoink (audio/*). Geniş depolama izni istenmez (plan §3.4).
 */
object MediaStoreWriter {

    fun write(
        context: Context,
        source: File,
        displayName: String,
        mimeType: String,
        isAudio: Boolean,
    ): Uri {
        return if (Build.VERSION.SDK_INT >= 29) {
            writeViaMediaStore(context, source, displayName, mimeType, isAudio)
        } else {
            writeLegacy(context, source, displayName, isAudio)
        }
    }

    private fun writeViaMediaStore(
        context: Context,
        source: File,
        displayName: String,
        mimeType: String,
        isAudio: Boolean,
    ): Uri {
        val collection = if (isAudio) {
            MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
        } else {
            MediaStore.Video.Media.EXTERNAL_CONTENT_URI
        }
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, displayName)
            put(MediaStore.MediaColumns.MIME_TYPE, mimeType)
            put(
                MediaStore.MediaColumns.RELATIVE_PATH,
                if (isAudio) "Music/Zoink" else "Download/Zoink",
            )
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val uri = context.contentResolver.insert(collection, values)
            ?: throw IOException("MediaStore kaydı oluşturulamadı")
        try {
            val out = context.contentResolver.openOutputStream(uri)
                ?: throw IOException("MediaStore çıktısı açılamadı")
            out.use { output ->
                source.inputStream().use { input -> input.copyTo(output) }
            }
            val done = ContentValues().apply {
                put(MediaStore.MediaColumns.IS_PENDING, 0)
            }
            context.contentResolver.update(uri, done, null, null)
            return uri
        } catch (e: Exception) {
            runCatching { context.contentResolver.delete(uri, null, null) }
            throw e
        }
    }

    // API 26–28: RELATIVE_PATH yok; uygulama dışı görünür klasöre yazılamaz,
    // bu yüzden uygulama harici dosyalar alanına düşülür (MVP yedeği).
    private fun writeLegacy(
        context: Context,
        source: File,
        displayName: String,
        isAudio: Boolean,
    ): Uri {
        val type = if (isAudio) Environment.DIRECTORY_MUSIC else Environment.DIRECTORY_DOWNLOADS
        val dir = File(context.getExternalFilesDir(type), "Zoink").apply { mkdirs() }
        val dest = File(dir, displayName)
        source.copyTo(dest, overwrite = true)
        return Uri.fromFile(dest)
    }
}
