package app.zoink

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import app.zoink.ui.YoutubeUrl
import app.zoink.ui.ZoinkApp
import app.zoink.ui.ZoinkTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Paylaş-intent ile gelen metni ilk açılışta link alanına taşı (varsa).
        // Geçerli bir YouTube linkine benzeyen ilk kelimeyi alır; motor Faz B'de bağlanacak.
        val sharedUrl = extractSharedUrl(intent)

        setContent {
            ZoinkTheme {
                ZoinkApp(initialUrl = sharedUrl)
            }
        }
    }

    private fun extractSharedUrl(intent: Intent?): String {
        if (intent?.action != Intent.ACTION_SEND) return ""
        val text = intent.getStringExtra(Intent.EXTRA_TEXT)?.trim().orEmpty()
        if (text.isEmpty()) return ""
        // Metin içinde link geçen paylaşımları da kabul et: ilk URL-benzeri kelime.
        val firstToken = text.split(Regex("\\s+")).firstOrNull { token ->
            token.contains("youtube.com", ignoreCase = true) ||
                token.contains("youtu.be", ignoreCase = true) ||
                YoutubeUrl.extractVideoId(token) != null
        }
        return firstToken ?: text
    }
}
