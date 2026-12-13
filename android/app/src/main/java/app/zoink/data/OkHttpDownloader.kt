package app.zoink.data

import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import org.schabi.newpipe.extractor.NewPipe
import org.schabi.newpipe.extractor.downloader.Downloader
import org.schabi.newpipe.extractor.downloader.Request
import org.schabi.newpipe.extractor.downloader.Response
import org.schabi.newpipe.extractor.exceptions.ReCaptchaException
import java.util.concurrent.TimeUnit

/** Uygulama genelinde paylaşılan OkHttp istemcisi (analiz + dosya indirme). */
object HttpClients {
    val okHttp: OkHttpClient by lazy(LazyThreadSafetyMode.SYNCHRONIZED) {
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .followRedirects(true)
            .followSslRedirects(true)
            .build()
    }
}

/**
 * NewPipeExtractor'ın Downloader soyutlamasının OkHttp uygulaması.
 * NewPipe yalnızca execute(Request) -> Response ister; geri kalanı (get/post
 * yardımcıları) bu temel metottan türetir.
 */
class OkHttpDownloader(
    private val client: OkHttpClient = HttpClients.okHttp,
) : Downloader() {

    override fun execute(request: Request): Response {
        val builder = okhttp3.Request.Builder().url(request.url())

        request.headers().forEach { (name, values) ->
            values.forEach { value -> builder.addHeader(name, value) }
        }

        val method = request.httpMethod().uppercase()
        val data = request.dataToSend()
        if (data != null && method != "GET" && method != "HEAD") {
            val contentType = request.headers()["Content-Type"]?.firstOrNull()
                ?: "application/octet-stream"
            val body = data.toRequestBody(contentType.toMediaTypeOrNull())
            builder.method(method, body)
        } else {
            builder.method(method, null)
        }

        client.newCall(builder.build()).execute().use { response ->
            val bodyText = response.body?.string().orEmpty()
            // OkHttp Headers -> Map<String, List<String>> (NewPipe Response biçimi).
            val headersMap: Map<String, List<String>> = response.headers
                .groupBy({ it.first }, { it.second })
            return Response(
                response.code,
                response.message,
                headersMap,
                bodyText,
                request.url(),
            )
        }
    }
}

/** NewPipeExtractor'ı bir kez init eder (uygulama açılışı + ilk analizde). */
object NewPipeInit {
    @Volatile
    private var initialized = false

    @Synchronized
    fun init() {
        if (!initialized) {
            NewPipe.init(OkHttpDownloader())
            initialized = true
        }
    }
}
