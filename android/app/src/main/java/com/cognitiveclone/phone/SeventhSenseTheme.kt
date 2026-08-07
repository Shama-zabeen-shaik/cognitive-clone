package com.cognitiveclone.phone

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

private val SeventhSenseColors = lightColorScheme(
    primary = Color(0xFF35695C),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDCE9E3),
    onPrimaryContainer = Color(0xFF245247),
    secondary = Color(0xFFB56B43),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFF3E5D8),
    onSecondaryContainer = Color(0xFF6E3C24),
    background = Color(0xFFF4F4EF),
    onBackground = Color(0xFF17221E),
    surface = Color(0xFFFBFBF7),
    onSurface = Color(0xFF17221E),
    surfaceVariant = Color(0xFFEEF0EA),
    onSurfaceVariant = Color(0xFF52605A),
    outline = Color(0xFFCDD3CA),
    outlineVariant = Color(0xFFDFE2DA),
)

private val SeventhSenseTypography = Typography(
    displayLarge = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Medium,
        fontSize = 56.sp,
        lineHeight = 58.sp,
        letterSpacing = (-1.5).sp,
    ),
    displayMedium = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Medium,
        fontSize = 42.sp,
        lineHeight = 45.sp,
    ),
    headlineLarge = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Medium,
        fontSize = 36.sp,
        lineHeight = 39.sp,
    ),
    headlineMedium = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Medium,
        fontSize = 30.sp,
        lineHeight = 34.sp,
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Medium,
        fontSize = 24.sp,
        lineHeight = 28.sp,
    ),
)

@Composable
fun SeventhSenseTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = SeventhSenseColors,
        typography = SeventhSenseTypography,
        content = content,
    )
}
