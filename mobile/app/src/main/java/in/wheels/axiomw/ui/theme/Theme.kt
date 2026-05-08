package `in`.wheels.axiomw.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable

private val AxiomDarkScheme = darkColorScheme(
    primary = AxiomColors.Emerald500,
    onPrimary = AxiomColors.Slate900,
    secondary = AxiomColors.Emerald600,
    error = AxiomColors.Rose500,
    background = AxiomColors.Bg,
    onBackground = AxiomColors.Fg,
    surface = AxiomColors.Slate900,
    onSurface = AxiomColors.Fg,
    surfaceVariant = AxiomColors.Slate800,
    onSurfaceVariant = AxiomColors.Slate100,
)

@Composable
fun AxiomWTheme(
    content: @Composable () -> Unit,
) {
    // Single dark theme by design — see PLAN.md §2 (no light/dark toggle).
    MaterialTheme(
        colorScheme = AxiomDarkScheme,
        typography = AxiomTypography,
        content = content,
    )
}
