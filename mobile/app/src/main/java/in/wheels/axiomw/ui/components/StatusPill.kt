package `in`.wheels.axiomw.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.layout.Box
import `in`.wheels.axiomw.ui.theme.AxiomColors

/**
 * Small status pill matching frontend/src/components/StatusPill.tsx.
 *
 * "live" → emerald, "stub" → slate.
 */
@Composable
fun StatusPill(isLive: Boolean, modifier: Modifier = Modifier) {
    val (label, color) = if (isLive) {
        "live" to AxiomColors.Emerald500
    } else {
        "stub" to AxiomColors.Slate100.copy(alpha = 0.4f)
    }

    Row(
        modifier = modifier
            .border(1.dp, color.copy(alpha = 0.4f), RoundedCornerShape(999.dp))
            .background(color.copy(alpha = 0.10f), RoundedCornerShape(999.dp))
            .padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(
            modifier = Modifier
                .size(6.dp)
                .background(color, CircleShape),
        )
        Text(
            text = label,
            color = color,
            fontWeight = FontWeight.Medium,
            fontSize = 11.sp,
        )
    }
}
