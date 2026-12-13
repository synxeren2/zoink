package app.zoink.download

import app.zoink.data.HttpClients
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.util.concurrent.CancellationException

/** Tek akışı OkHttp ile cache dosyasına parça parça indirir, bayt sayısını raporlar. */
object FileDownloader {

    fun download(
        url: String,
        dest: File,
        isCancelled: () -> Boolean,
        onBytesDownloaded: (Long) -> Unit,
    ) {
        if (url.isBlank()) throw IOException("İndirme adresi boş")
        val request = Request.Builder().url(url).build()
        HttpClients.okHttp.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                throw IOException("HTTP ${response.code} ${response.message}")
            }
            val body = response.body ?: throw IOException("Boş yanıt gövdesi")
            dest.parentFile?.mkdirs()
            if (dest.exists()) dest.delete()
            body.byteStream().use { input ->
                dest.outputStream().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    var total = 0L
                    while (true) {
                        if (isCancelled()) throw CancellationException("download cancelled")
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        total += read
                        onBytesDownloaded(total)
                    }
                }
            }
        }
    }
}
