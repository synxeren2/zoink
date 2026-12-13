package app.zoink.ui

import java.util.Locale

/**
 * Basit YouTube URL doğrulama: yalnızca video kimliği çıkarır.
 * Saf Kotlin ile yazıldı (android.net.Uri yok) — böylece JVM birim
 * testlerinde de doğrulanabilir. Ağ çağrısı yoktur.
 */
object YoutubeUrl {

    private val videoIdPattern = Regex("^[A-Za-z0-9_-]{11}$")

    /**
     * Desteklenen biçimler:
     * - watch:  youtube.com/watch?v=<id> (m. / music. alt alanları dahil)
     * - shorts: youtube.com/shorts/<id>
     * - embed/live/v: youtube.com/embed/<id> vb.
     * - kısa:   youtu.be/<id>
     * - çıplak: <id> (tek başına 11 karakter)
     * Geçersizse null döner.
     */
    fun extractVideoId(raw: String): String? {
        val text = raw.trim()
        if (text.isEmpty()) return null
        if (videoIdPattern.matches(text)) return text

        // Şema (varsa) ve baştaki "//" atılır; kalan "host/yol?kuyruk" biçiminde işlenir.
        var rest = text
        val schemeIdx = rest.indexOf("://")
        if (schemeIdx >= 0) {
            rest = rest.substring(schemeIdx + 3)
        } else if (rest.startsWith("//")) {
            rest = rest.substring(2)
        }

        val slashIdx = rest.indexOf('/')
        if (slashIdx < 0) return null

        val host = rest.substring(0, slashIdx)
            .substringBefore(':')
            .lowercase(Locale.US)
        val afterHost = rest.substring(slashIdx) // "/watch?v=<id>&..." veya "/shorts/<id>?..."
        val pathPart = afterHost.substringBefore('?').substringBefore('#')
        val queryPart = afterHost.substringAfter('?', "").substringBefore('#')
        val segments = pathPart.split('/').filter { it.isNotBlank() }

        fun queryParam(name: String): String? =
            queryPart.split('&').firstNotNullOfOrNull { pair ->
                val kv = pair.split('=', limit = 2)
                if (kv.size == 2 && kv[0] == name) kv[1] else null
            }

        val candidate: String? = when {
            host == "youtu.be" || host.endsWith(".youtu.be") -> segments.firstOrNull()
            host == "youtube.com" ||
                host.endsWith(".youtube.com") ||
                host == "youtube-nocookie.com" ||
                host.endsWith(".youtube-nocookie.com") -> {
                when {
                    pathPart == "/watch" -> queryParam("v")
                    segments.size >= 2 && segments[0] in setOf("shorts", "embed", "live", "v") ->
                        segments[1]
                    else -> null
                }
            }
            else -> null
        }

        return candidate?.takeIf { videoIdPattern.matches(it) }
    }
}
