package app.zoink.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/**
 * Zoink tasarım sistemi (docs/zoink-uygulama-plani.md §4.2): dark-first.
 *
 * Kaynak palet (assets/logo.svg): zemin #0B101E, lime #BFFF2E, çerçeve #1E293B.
 * Web türevleri: yardımcı mavi #60A5FA, hata #FB7185, metin #F2F5F0 / #9AA3B2.
 */
val ZoinkBackground = Color(0xFF0B101E)
val ZoinkLime = Color(0xFFBFFF2E)

val ZoinkDarkColorScheme = darkColorScheme(
    primary = ZoinkLime,
    onPrimary = ZoinkBackground,
    secondary = Color(0xFF60A5FA),
    onSecondary = ZoinkBackground,
    tertiary = Color(0xFF60A5FA),
    onTertiary = ZoinkBackground,
    background = ZoinkBackground,
    onBackground = Color(0xFFF2F5F0),
    surface = ZoinkBackground,
    onSurface = Color(0xFFF2F5F0),
    surfaceVariant = Color(0xFF131B2E),
    onSurfaceVariant = Color(0xFF9AA3B2),
    outline = Color(0xFF2E3B54),
    error = Color(0xFFFB7185),
    onError = ZoinkBackground
)

/**
 * Light tema bu fazda sunulmaz (plan §4.2: ürün dark-first'tir).
 * Doğru lime türevi (açık zeminde kontrast) Faz D/v2 işidir; şimdilik
 * placeholder olarak dark şema kullanılır, arayüzde seçim sunulmaz.
 */
val ZoinkLightColorSchemePlaceholder = lightColorScheme(
    primary = ZoinkLime,
    onPrimary = ZoinkBackground,
    background = ZoinkBackground,
    onBackground = Color(0xFFF2F5F0),
    surface = ZoinkBackground,
    onSurface = Color(0xFFF2F5F0)
)

@Composable
fun ZoinkTheme(
    darkTheme: Boolean = true,
    content: @Composable () -> Unit
) {
    // NOT: darkTheme parametresi Faz A'da bilerek yok sayılır (tek tema dark).
    // Light şema yukarıda placeholder; v2'de burada gerçekten ayrılacak.
    val colorScheme = if (darkTheme) ZoinkDarkColorScheme else ZoinkLightColorSchemePlaceholder

    // Tipografi: Space Grotesk + Inter gömme işi Faz D cilasıdır (plan §4.3);
    // Faz A'da varsayılan M3 tip ölçeği kullanılır.
    val typography = Typography()

    val shapes = Shapes(
        small = RoundedCornerShape(8.dp),
        medium = RoundedCornerShape(16.dp),
        large = RoundedCornerShape(24.dp)
    )

    MaterialTheme(
        colorScheme = colorScheme,
        typography = typography,
        shapes = shapes,
        content = content
    )
}
