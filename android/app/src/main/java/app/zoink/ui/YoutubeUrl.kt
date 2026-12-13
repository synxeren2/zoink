package app.zoink.ui

import android.net.Uri
import java.util.Locale

/**
 * Basit YouTube URL doğrulama (Faz A): yalnızca video kimliği çıkarır.
 * Gerçek analiz motoru Faz B'de bağlanacaktır; burada ağ çağrısı yoktur.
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

        // Şemasız yazılan linklerde Uri host'u göremediği için https:// ekle.
        val withScheme =
            if (text.contains("://")) text else "https://$text"

        val uri = try {
            Uri.parse(withScheme)
        } catch (_: Exception) {
            return null
        }
        val host = uri.host?.lowercase(Locale.US) ?: return null
        val segments = uri.pathSegments.orEmpty().filter { it.isNotBlank() }

        val candidate: String? = when {
            host == "youtu.be" || host.endsWith(".youtu.be") -> segments.firstOrNull()
            host == "youtube.com" ||
                host.endsWith(".youtube.com") ||
                host == "youtube-nocookie.com" ||
                host.endsWith(".youtube-nocookie.com") -> {
                when {
                    uri.path == "/watch" -> uri.getQueryParameter("v")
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
