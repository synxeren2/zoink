package app.zoink.domain

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UserErrorTest {

    @Test
    fun botProtectionMapsToFriendlyTurkish() {
        val msg = UserError.fromMessage("Sign in to confirm you're not a bot")
        assertTrue("bot koruması" in msg)
    }

    @Test
    fun privateAndUnavailable() {
        assertTrue("gizli" in UserError.fromMessage("Private video"))
        assertTrue("bulunamadı" in UserError.fromMessage("Video unavailable"))
    }

    @Test
    fun timeoutAndForbidden() {
        assertTrue("zaman aşımı" in UserError.fromMessage("Timed out waiting 45000 ms"))
        assertTrue("403" in UserError.fromMessage("HTTP 403 Forbidden"))
    }

    @Test
    fun muxMessagePassesThrough() {
        val raw = "Bu format birleştirilemedi; ses (M4A) veya 360p seçeneğini dene."
        assertEquals(raw, UserError.fromMessage(raw))
    }

    @Test
    fun unknownErrorKeepsRawSnippet() {
        val msg = UserError.fromMessage("something odd happened xyz")
        assertTrue(msg.contains("something odd"))
    }
}
