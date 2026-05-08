package `in`.wheels.axiomw.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.material3.Text
import `in`.wheels.axiomw.ui.theme.AxiomColors

/**
 * Mirrors frontend/src/components/FourCornerTyreCard.tsx visually so the
 * demo reads as one product across web + mobile.
 */
@Composable
fun CornerTyre(
    label: String,
    wearMg: Double,
    crr: Double,
    warnAboveMg: Double = 100.0,
    isLive: Boolean = true,
    modifier: Modifier = Modifier,
) {
    val bandColor = when {
        wearMg < warnAboveMg * 0.5 -> AxiomColors.Emerald500
        wearMg < warnAboveMg -> Color(0xFFF59E0B)
        else -> AxiomColors.Rose500
    }

    Card(
        modifier = modifier
            .fillMaxWidth()
            .border(1.dp, bandColor.copy(alpha = 0.30f), RoundedCornerShape(16.dp)),
        colors = CardDefaults.cardColors(containerColor = AxiomColors.Slate900),
        shape = RoundedCornerShape(16.dp),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = label,
                    fontWeight = FontWeight.SemiBold,
                    fontSize = 12.sp,
                    color = AxiomColors.Slate100,
                )
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .background(
                            if (isLive) bandColor else AxiomColors.Slate700,
                            shape = CircleShape,
                        ),
                )
            }

            // Top "tread" strip — colour band echo.
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(3.dp)
                    .background(bandColor.copy(alpha = 0.7f), RoundedCornerShape(2.dp)),
            )

            Row(verticalAlignment = Alignment.Bottom) {
                Text(
                    text = if (isLive) String.format("%.2f", wearMg) else "—",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 26.sp,
                    color = AxiomColors.Slate100,
                )
                Text(
                    text = " mg",
                    fontSize = 11.sp,
                    color = AxiomColors.Slate100.copy(alpha = 0.6f),
                    modifier = Modifier.padding(start = 4.dp, bottom = 4.dp),
                )
            }

            Text(
                text = if (isLive) String.format("Crr %.4f", crr) else "Crr —",
                fontFamily = FontFamily.Monospace,
                fontSize = 12.sp,
                color = AxiomColors.Slate100.copy(alpha = 0.7f),
            )
        }
    }
}


/**
 * 4-corner overhead grid layout.
 *
 *   FL   FR
 *   RL   RR
 */
@Composable
fun FourCornerTyreGrid(
    fl: Pair<Double, Double>,
    fr: Pair<Double, Double>,
    rl: Pair<Double, Double>,
    rr: Pair<Double, Double>,
    isLive: Boolean,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            CornerTyre("FL", wearMg = fl.first, crr = fl.second, isLive = isLive,
                       modifier = Modifier.weight(1f))
            CornerTyre("FR", wearMg = fr.first, crr = fr.second, isLive = isLive,
                       modifier = Modifier.weight(1f))
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            CornerTyre("RL", wearMg = rl.first, crr = rl.second, isLive = isLive,
                       modifier = Modifier.weight(1f))
            CornerTyre("RR", wearMg = rr.first, crr = rr.second, isLive = isLive,
                       modifier = Modifier.weight(1f))
        }
    }
}
