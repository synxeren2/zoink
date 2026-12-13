package app.zoink.domain

import java.util.Locale

/**
 * Ham extractor/ağ hatalarını anlaşılır Türkçe kullanıcı mesajına çevirir.
 * Saf mantık: birim test edilebilir, Android bağımlılığı yok.
 */
object UserError {

    fun fromThrowable(throwable: Throwable): String =
        fromMessage(throwable.message ?: throwable.javaClass.simpleName)

    fun fromMessage(raw: String?): String {
        val message = raw?.trim().orEmpty()
        val lower = message.lowercase(Locale.US)
        return when {
            // Bizim ürettiğimiz kullanıcı mesajları aynen geçer.
            lower.startsWith("bu format birleştirilemedi") ||
                lower.startsWith("bu videoda mp4") ||
                lower.startsWith("video akışı bulunamadı") ||
                lower.startsWith("ses akışı bulunamadı") -> message

            "sign in to confirm" in lower ||
                "please sign in" in lower ||
                "bot" in lower ||
                "captcha" in lower ||
                "too many requests" in lower ||
                (("429" in lower) && ("http" in lower || "too many" in lower)) ->
                "YouTube bu isteği engelledi (bot koruması olabilir). Bir süre sonra " +
                    "tekrar dene; sorun sürerse bu video bu ağdan açılamayabilir."

            "private video" in lower ->
                "Bu video gizli olduğu için indirilemez."

            "unavailable" in lower || "deleted" in lower || "removed" in lower ||
                "does not exist" in lower || "video unavailable" in lower ||
                (("404" in lower) && ("http" in lower || "not found" in lower)) ->
                "Video bulunamadı; kaldırılmış veya adresi değişmiş olabilir."

            "timed out" in lower || "timeout" in lower ->
                "Bağlantı zaman aşımına uğradı. İnternetini kontrol edip tekrar dene."

            "unable to resolve" in lower || "unknownhost" in lower ||
                "failed to connect" in lower || "network is unreachable" in lower ||
                "no address associated" in lower || "connection reset" in lower ->
                "İnternet bağlantısı yok ya da sunucuya ulaşılamadı. Bağlantını kontrol edip tekrar dene."

            (("403" in lower) && ("http" in lower || "forbidden" in lower)) ||
                "forbidden" in lower ->
                "YouTube akışa erişimi reddetti (403). Analizi yenileyip tekrar dene."

            "http 5" in lower || "internal server error" in lower ||
                "bad gateway" in lower || "service unavailable" in lower ->
                "YouTube sunucusu geçici bir sorun yaşıyor. Bir süre sonra tekrar dene."

            message.isBlank() -> "Beklenmedik bir hata oluştu. Tekrar dene."
            else -> "Bir hata oluştu: ${message.take(160)}"
        }
    }
}
