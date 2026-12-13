package app.zoink.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class YoutubeUrlTest {

    private val id = "dQw4w9WgXcQ"

    @Test
    fun watchUrls() {
        assertEquals(id, YoutubeUrl.extractVideoId("https://www.youtube.com/watch?v=$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://www.youtube.com/watch?v=$id&t=42s"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://m.youtube.com/watch?v=$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://music.youtube.com/watch?v=$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("www.youtube.com/watch?v=$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("youtube.com/watch?v=$id"))
    }

    @Test
    fun shortsEmbedLiveAndShortLinks() {
        assertEquals(id, YoutubeUrl.extractVideoId("https://www.youtube.com/shorts/$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://www.youtube.com/embed/$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://www.youtube.com/live/$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://youtu.be/$id"))
        assertEquals(id, YoutubeUrl.extractVideoId("https://youtu.be/$id?si=abcdef"))
    }

    @Test
    fun bareIdAndKnownIds() {
        assertEquals(id, YoutubeUrl.extractVideoId(id))
        assertEquals("cECD87asNEo", YoutubeUrl.extractVideoId("https://youtu.be/cECD87asNEo"))
    }

    @Test
    fun invalidInputsReturnNull() {
        assertNull(YoutubeUrl.extractVideoId(""))
        assertNull(YoutubeUrl.extractVideoId("   "))
        assertNull(YoutubeUrl.extractVideoId("https://vimeo.com/$id"))
        assertNull(YoutubeUrl.extractVideoId("https://www.youtube.com/watch"))
        assertNull(YoutubeUrl.extractVideoId("https://www.youtube.com/watch?v=short"))
        assertNull(YoutubeUrl.extractVideoId("https://www.youtube.com/feed/subscriptions"))
        assertNull(YoutubeUrl.extractVideoId("not a url at all"))
        assertNull(YoutubeUrl.extractVideoId("https://example.com/watch?v=$id"))
    }
}
