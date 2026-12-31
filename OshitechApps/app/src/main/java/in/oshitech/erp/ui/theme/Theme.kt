package `in`.oshitech.erp.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Oshitech Premium Design Tokens — cohesive Royal Indigo, Iris & Jewel-Tone palette.
 * Tuned for effortless readability in both Soft Pearl (Light) and Obsidian Midnight (Dark).
 */
object BrandColors {
    val Primary = Color(0xFF4338CA)       // Royal Indigo
    val PrimaryDark = Color(0xFF312E81)   // Deep Midnight Indigo
    val PrimaryDeep = Color(0xFF1E1B4B)   // Velvet Navy-Indigo
    val PrimaryLight = Color(0xFF818CF8)  // Luminous Iris
    val Violet = Color(0xFF6D28D9)        // Royal Violet
    val AccentIndigoBg = Color(0xFFEEF2FF)
    val AccentIndigoBorder = Color(0xFFE0E5F7)

    // Soft Pearl Light Surfaces
    val BackgroundLight = Color(0xFFF6F7FC)
    val SurfaceLight = Color(0xFFFFFFFF)
    val BorderLight = Color(0xFFE8EBF5)
    val TextLight = Color(0xFF0F172A)
    val TextMutedLight = Color(0xFF64748B)

    // Obsidian Midnight Dark Surfaces
    val BackgroundDark = Color(0xFF090E1A)
    val SurfaceDark = Color(0xFF11182C)
    val SurfaceVariantDark = Color(0xFF1A233D)
    val BorderDark = Color(0xFF232F4F)
    val TextDark = Color(0xFFF1F5F9)
    val TextMutedDark = Color(0xFF94A3B8)

    // Semantic Jewel Tones
    val Success = Color(0xFF059669)
    val SuccessBg = Color(0xFFECFDF5)
    val SuccessBgDark = Color(0xFF0A2A21)
    val Danger = Color(0xFFBE123C)
    val DangerBg = Color(0xFFFFF1F2)
    val DangerBgDark = Color(0xFF38121E)
    val DangerBorder = Color(0xFFFECDD3)
    val Warning = Color(0xFFB45309)
    val WarningBg = Color(0xFFFFFBEB)
    val WarningBgDark = Color(0xFF332109)
    val Gold = Color(0xFFD97706)

    // Harmonized Portal & Tile Jewel Accents
    val PortalBlue = Color(0xFF1D4ED8)
    val PortalEmerald = Color(0xFF047857)
    val PortalViolet = Color(0xFF6D28D9)
    val PortalAmber = Color(0xFFB45309)
    val PortalRose = Color(0xFFBE123C)
    val PortalIndigo = Color(0xFF4338CA)
    val PortalSlate = Color(0xFF334155)
    val PortalTeal = Color(0xFF0F766E)
    val PortalCyan = Color(0xFF0369A1)

    val BrandGradient = Brush.linearGradient(
        colors = listOf(Color(0xFF1E1B4B), Color(0xFF3730A3), Color(0xFF5B4FE8))
    )
    val BrandGradientDark = Brush.linearGradient(
        colors = listOf(Color(0xFF090E1A), Color(0xFF1E1B4B), Color(0xFF3730A3))
    )
}

private val LightColorScheme = lightColorScheme(
    primary = BrandColors.Primary,
    onPrimary = Color.White,
    primaryContainer = BrandColors.AccentIndigoBg,
    onPrimaryContainer = BrandColors.PrimaryDark,
    secondary = BrandColors.Violet,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFF3E8FF),
    onSecondaryContainer = BrandColors.Violet,
    tertiary = BrandColors.Success,
    onTertiary = Color.White,
    background = BrandColors.BackgroundLight,
    onBackground = BrandColors.TextLight,
    surface = BrandColors.SurfaceLight,
    onSurface = BrandColors.TextLight,
    surfaceVariant = Color(0xFFEDF0F9),
    onSurfaceVariant = BrandColors.TextMutedLight,
    outline = BrandColors.BorderLight,
    outlineVariant = Color(0xFFF0F2FA),
    error = BrandColors.Danger,
    onError = Color.White,
    errorContainer = BrandColors.DangerBg,
    onErrorContainer = BrandColors.Danger,
)

private val DarkColorScheme = darkColorScheme(
    primary = BrandColors.PrimaryLight,
    onPrimary = Color(0xFF090E1A),
    primaryContainer = Color(0xFF1F2752),
    onPrimaryContainer = Color(0xFFE0E7FF),
    secondary = Color(0xFFA78BFA),
    onSecondary = Color(0xFF1E1B4B),
    secondaryContainer = BrandColors.SurfaceVariantDark,
    onSecondaryContainer = Color(0xFFEDE9FE),
    tertiary = Color(0xFF34D399),
    onTertiary = Color(0xFF052E16),
    background = BrandColors.BackgroundDark,
    onBackground = BrandColors.TextDark,
    surface = BrandColors.SurfaceDark,
    onSurface = BrandColors.TextDark,
    surfaceVariant = BrandColors.SurfaceVariantDark,
    onSurfaceVariant = BrandColors.TextMutedDark,
    outline = BrandColors.BorderDark,
    outlineVariant = Color(0xFF1D2642),
    error = Color(0xFFFB7185),
    onError = Color(0xFF4C0519),
    errorContainer = BrandColors.DangerBgDark,
    onErrorContainer = Color(0xFFFECDD3),
)

private val OshitechTypography = Typography(
    displaySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.ExtraBold,
        fontSize = 27.sp,
        lineHeight = 33.sp,
        letterSpacing = (-0.5).sp
    ),
    headlineSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.ExtraBold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        letterSpacing = (-0.35).sp
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 18.sp,
        lineHeight = 24.sp,
        letterSpacing = (-0.2).sp
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 15.sp,
        lineHeight = 20.sp,
        letterSpacing = (-0.15).sp
    ),
    titleSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 13.5.sp,
        lineHeight = 18.sp
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 15.sp,
        lineHeight = 22.sp
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 13.5.sp,
        lineHeight = 19.sp
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 12.sp,
        lineHeight = 16.sp
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 14.5.sp,
        lineHeight = 20.sp
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 12.sp,
        lineHeight = 16.sp
    ),
    labelSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 11.sp,
        lineHeight = 14.sp,
        letterSpacing = 0.6.sp
    ),
)

@Composable
fun OshitechTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme
    MaterialTheme(
        colorScheme = colorScheme,
        typography = OshitechTypography,
        content = content
    )
}
