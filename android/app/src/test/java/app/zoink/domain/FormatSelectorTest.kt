package app.zoink.domain

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class FormatSelectorTest {

    private fun videoOnly(
        height: Int,
        container: String = "mp4",
        codec: String? = "avc1",
        bitrateKbps: Int = 1000,
        fps: Int = 30,
        contentLength: Long = -1,
        url: String = "https://example.com/v$height-$container-$bitrateKbps-$fps",
    ) = StreamCandidate(
        url = url,
        kind = StreamKind.VIDEO_ONLY,
        container = container,
        codec = codec,
        height = height,
        fps = fps,
        bitrateKbps = bitrateKbps,
        contentLength = contentLength,
    )

    private fun progressive(
        height: Int?,
        container: String = "mp4",
        bitrateKbps: Int = 500,
        contentLength: Long = -1,
        url: String = "https://example.com/p-$container-${height ?: 0}",
    ) = StreamCandidate(
        url = url,
        kind = StreamKind.PROGRESSIVE,
        container = container,
        codec = if (container == "webm") "vp9" else "avc1",
        height = height,
        bitrateKbps = bitrateKbps,
        contentLength = contentLength,
    )

    private fun audio(
        container: String = "m4a",
        codec: String? = "mp4a",
        bitrateKbps: Int = 128,
        contentLength: Long = -1,
        url: String = "https://example.com/a-$container-$bitrateKbps",
    ) = StreamCandidate(
        url = url,
        kind = StreamKind.AUDIO_ONLY,
        container = container,
        codec = codec,
        bitrateKbps = bitrateKbps,
        contentLength = contentLength,
    )

    @Test
    fun allHeightsAreListedAsMergedOptions() {
        val heights = listOf(144, 240, 360, 608, 720, 1080, 2160)
        val videos = heights.map { videoOnly(it, bitrateKbps = it * 2) }
        val result = FormatSelector.build(
            progressives = emptyList(),
            videoOnly = videos,
            audios = listOf(audio(bitrateKbps = 128)),
            durationSec = 162,
        )
        val mergedHeights = result.options
            .filter { it.kind == OptionKind.MERGED_VIDEO }
            .map { it.height }
            .toSet()
        assertEquals(heights.toSet(), mergedHeights)
        assertTrue(
            result.options.filter { it.kind == OptionKind.MERGED_VIDEO }
                .all { it.label.contains("(birleştirilir)") }
        )
    }

    @Test
    fun bestCandidatePerHeightWins() {
        val low = videoOnly(720, bitrateKbps = 800, url = "low")
        val high = videoOnly(720, bitrateKbps = 2500, url = "high")
        val result = FormatSelector.build(emptyList(), listOf(low, high), listOf(audio()), 60)
        val merged = result.options.filter { it.kind == OptionKind.MERGED_VIDEO }
        assertEquals(1, merged.size)
        assertEquals("high", merged.single().video?.url)
    }

    @Test
    fun progressiveOptionsListedPerHeightAndContainerAsDirect() {
        val result = FormatSelector.build(
            progressives = listOf(
                progressive(360, container = "mp4"),
                progressive(360, container = "webm"),
                progressive(720, container = "mp4"),
            ),
            videoOnly = listOf(videoOnly(360)),
            audios = listOf(audio()),
            durationSec = 60,
        )
        val direct = result.options.filter { it.kind == OptionKind.PROGRESSIVE_VIDEO }
        assertEquals(3, direct.size)
        assertTrue(direct.all { it.label.contains("(doğrudan)") })
        // Aynı yükseklikte birleştirilir + doğrudan ikisi de satırda.
        val at360 = result.options.filter { it.height == 360 }
        assertEquals(3, at360.size) // merged mp4 + progressive mp4 + progressive webm
        assertTrue(at360.any { it.kind == OptionKind.MERGED_VIDEO })
    }

    @Test
    fun allAudioBitrateContainerCombosListed() {
        val audios = listOf(
            audio(container = "m4a", bitrateKbps = 128, url = "m128a"),
            audio(container = "m4a", bitrateKbps = 128, url = "m128b"),
            audio(container = "m4a", bitrateKbps = 64, url = "m64"),
            audio(container = "webm", codec = "opus", bitrateKbps = 160, url = "w160"),
            audio(container = "opus", codec = "opus", bitrateKbps = 128, url = "o128"),
            audio(container = "webm", codec = "opus", bitrateKbps = 70, url = "w70"),
        )
        val result = FormatSelector.build(emptyList(), emptyList(), audios, 100)
        val audioOptions = result.options.filter { it.kind == OptionKind.AUDIO_ONLY }
        assertEquals(5, audioOptions.size)
        assertEquals(
            listOf(160, 128, 128, 70, 64),
            audioOptions.map { it.audio!!.bitrateKbps },
        )
        assertTrue(audioOptions.any { it.label.startsWith("M4A 128 kbps") })
        assertTrue(audioOptions.any { it.label.startsWith("WebM (Opus) 160 kbps") })
        assertTrue(audioOptions.any { it.label.startsWith("Opus 128 kbps") })
    }

    @Test
    fun exactSizeWhenContentLengthsKnown() {
        val result = FormatSelector.build(
            progressives = emptyList(),
            videoOnly = listOf(videoOnly(720, contentLength = 18_000_000)),
            audios = listOf(audio(contentLength = 400_000)),
            durationSec = 100,
        )
        val merged = result.options.single { it.kind == OptionKind.MERGED_VIDEO }
        assertEquals(18_400_000L, merged.estimatedBytes)
        assertTrue(merged.sizeIsExact)
        assertEquals("17,5 MB", merged.sizeLabel)
    }

    @Test
    fun approximateSizeFromBitrateTimesDuration() {
        // Ses: 128 kbps × 100 sn / 8 = 1.600.000 bayt (yaklaşık).
        val result = FormatSelector.build(
            emptyList(),
            emptyList(),
            listOf(audio(bitrateKbps = 128, contentLength = -1)),
            durationSec = 100,
        )
        val opt = result.options.single { it.kind == OptionKind.AUDIO_ONLY }
        assertEquals(1_600_000L, opt.estimatedBytes)
        assertFalse(opt.sizeIsExact)
        assertTrue(opt.sizeLabel.startsWith("~"))
        assertEquals("~1,5 MB", opt.sizeLabel)
    }

    @Test
    fun mixedPairEstimateIsApproximate() {
        val result = FormatSelector.build(
            progressives = emptyList(),
            videoOnly = listOf(videoOnly(360, bitrateKbps = 400, contentLength = -1)),
            audios = listOf(audio(bitrateKbps = 128, contentLength = 2_000_000)),
            durationSec = 100,
        )
        val merged = result.options.single { it.kind == OptionKind.MERGED_VIDEO }
        // Video yaklaşık: 400×100×1000/8 = 5.000.000; ses kesin 2.000.000 → toplam yaklaşık.
        assertEquals(7_000_000L, merged.estimatedBytes)
        assertFalse(merged.sizeIsExact)
    }

    @Test
    fun unknownSizeIsNotFabricated() {
        val result = FormatSelector.build(
            emptyList(),
            emptyList(),
            listOf(audio(bitrateKbps = 0, contentLength = -1)),
            durationSec = 0,
        )
        val opt = result.options.single { it.kind == OptionKind.AUDIO_ONLY }
        assertNull(opt.estimatedBytes)
        assertEquals("boyut bilinmiyor", opt.sizeLabel)
    }

    @Test
    fun webmOnlyPairIsNeverOfferedAsSilentVideo() {
        val result = FormatSelector.build(
            progressives = emptyList(),
            videoOnly = listOf(videoOnly(720, container = "webm", codec = "vp9")),
            audios = listOf(audio(container = "webm", codec = "opus", bitrateKbps = 160)),
            durationSec = 60,
        )
        assertTrue(result.options.none { it.isVideo })
        assertTrue(result.notes.any { "WebM/Opus" in it })
        assertEquals(1, result.options.count { it.kind == OptionKind.AUDIO_ONLY })
    }

    @Test
    fun mp4VideoWithoutM4aAudioGetsNoteAndNoMergedOption() {
        val result = FormatSelector.build(
            progressives = emptyList(),
            videoOnly = listOf(videoOnly(720)),
            audios = listOf(audio(container = "webm", codec = "opus", bitrateKbps = 160)),
            durationSec = 60,
        )
        assertTrue(result.options.none { it.kind == OptionKind.MERGED_VIDEO })
        assertTrue(result.notes.any { "M4A" in it })
    }

    @Test
    fun defaultVideoSelectionPrefers720ThenAtMost720() {
        val with720 = FormatSelector.build(
            emptyList(),
            listOf(videoOnly(360), videoOnly(720), videoOnly(1080)),
            listOf(audio()),
            60,
        ).options
        assertEquals(720, FormatSelector.defaultOption(with720, preferAudio = false)?.height)

        val without720 = FormatSelector.build(
            emptyList(),
            listOf(videoOnly(360), videoOnly(1080)),
            listOf(audio()),
            60,
        ).options
        assertEquals(360, FormatSelector.defaultOption(without720, preferAudio = false)?.height)
    }

    @Test
    fun defaultAudioSelectionPrefersHighestM4a() {
        val options = FormatSelector.build(
            emptyList(),
            emptyList(),
            listOf(
                audio(container = "webm", codec = "opus", bitrateKbps = 256),
                audio(container = "m4a", bitrateKbps = 128),
                audio(container = "m4a", bitrateKbps = 64),
            ),
            60,
        ).options
        val chosen = FormatSelector.defaultOption(options, preferAudio = true)
        assertEquals("m4a", chosen?.containerSuffix)
        assertEquals(128, chosen?.audio?.bitrateKbps)
    }

    @Test
    fun sizeEstimationHelpers() {
        assertEquals(5000L, estimateSizeBytes(5000, 128, 100))
        assertEquals(1_600_000L, estimateSizeBytes(-1, 128, 100))
        assertNull(estimateSizeBytes(-1, 0, 100))
        assertNull(estimateSizeBytes(-1, 128, 0))
        assertNull(estimateSizeBytes(0, 0, 0))
    }

    @Test
    fun bitrateNormalization() {
        assertEquals(128, normalizeBitrateKbps(128_000))
        assertEquals(128, normalizeBitrateKbps(128))
        assertEquals(0, normalizeBitrateKbps(0))
        assertEquals(0, normalizeBitrateKbps(-1))
    }

    @Test
    fun formatBytesTurkishUnits() {
        assertEquals("512 B", formatBytes(512))
        assertEquals("1,0 KB", formatBytes(1024))
        assertEquals("1,5 MB", formatBytes(1_600_000))
        assertEquals("18,4 MB", formatBytes(19_293_798))
        assertEquals("1,0 GB", formatBytes(1_073_741_824))
    }

    @Test
    fun heightParsing() {
        assertEquals(720, parseHeight("1280x720"))
        assertEquals(720, parseHeight("720p"))
        assertEquals(720, parseHeight("720p60"))
        assertEquals(2160, parseHeight("3840x2160"))
        assertNull(parseHeight(""))
        assertNull(parseHeight(null))
        assertNull(parseHeight("abc"))
    }

    @Test
    fun fileNameSanitization() {
        assertEquals("Normal Başlık", FileNaming.sanitize("Normal Başlık"))
        // "/" ":" "*" gibi yasak karakterler boşluğa döner; ardışık boşluklar tekleşir.
        assertEquals("a b c d", FileNaming.sanitize("a/b:c*d"))
        assertEquals("zoink-video", FileNaming.sanitize("   "))
        assertEquals("Güzel Video - 720p.mp4", FileNaming.displayName("Güzel/Video", "720p", "mp4"))
        assertTrue(FileNaming.sanitize("x".repeat(100)).length <= 60)
    }

    @Test
    fun durationFormatting() {
        assertEquals("0:19", formatDuration(19))
        assertEquals("3:24", formatDuration(204))
        assertEquals("1:02:15", formatDuration(3735))
    }
}
