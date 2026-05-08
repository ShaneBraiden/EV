package `in`.wheels.axiomw.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Inter for body, JetBrains Mono for numerics.
// Mobile uses system-default Inter via fontFamily fallback at the call site;
// numerics opt in to the monospace override (see CornerTyre.kt and friends).

private val InterLike = FontFamily.SansSerif
internal val Mono = FontFamily.Monospace

val AxiomTypography = Typography(
    displayLarge = TextStyle(
        fontFamily = InterLike,
        fontWeight = FontWeight.SemiBold,
        fontSize = 30.sp,
    ),
    titleLarge = TextStyle(
        fontFamily = InterLike,
        fontWeight = FontWeight.SemiBold,
        fontSize = 22.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = InterLike,
        fontWeight = FontWeight.Normal,
        fontSize = 16.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = InterLike,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = InterLike,
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
    ),
)
