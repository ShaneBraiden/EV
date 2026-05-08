package `in`.wheels.axiomw.feature.range

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import `in`.wheels.axiomw.data.RangeUiState
import `in`.wheels.axiomw.data.SupabaseClient
import `in`.wheels.axiomw.ui.components.StatusPill
import `in`.wheels.axiomw.ui.theme.AxiomColors
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.stateIn

@Composable
fun RangeScreen() {
    val repo = remember { SupabaseClient.provideRepository() }
    val s by remember {
        repo.rangeFlow().stateIn(
            scope = GlobalScope,
            started = SharingStarted.WhileSubscribed(2_000L),
            initialValue = RangeUiState(),
        )
    }.collectAsState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Range", style = MaterialTheme.typography.titleLarge)
            StatusPill(isLive = s.isLive)
        }
        Text(
            "Per-tyre rolling resistance projected forward over the loaded cycle.",
            style = MaterialTheme.typography.bodyMedium,
        )

        Text(
            text = if (s.isLive) String.format("%.1f km", s.rangeRemainingKm) else "— km",
            fontFamily = FontFamily.Monospace,
            fontSize = 56.sp,
            color = AxiomColors.Slate100,
            modifier = Modifier.padding(top = 16.dp),
        )

        Text(
            text =
                if (s.isLive) {
                    "band ${"%.1f".format(s.rangeBandLowKm)} – ${"%.1f".format(s.rangeBandHighKm)} km"
                } else {
                    "band — km"
                },
            color = AxiomColors.Slate100.copy(alpha = 0.6f),
            fontSize = 13.sp,
        )

        // Visual band bar.
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .background(AxiomColors.Slate900, RoundedCornerShape(4.dp))
                .border(1.dp, AxiomColors.Slate700, RoundedCornerShape(4.dp)),
        ) {
            if (s.isLive) {
                val total = (s.rangeBandHighKm + 50).coerceAtLeast(1.0)
                val low = (s.rangeBandLowKm / total).toFloat()
                val high = (s.rangeBandHighKm / total).toFloat()
                Box(
                    modifier = Modifier
                        .fillMaxWidth(high)
                        .height(8.dp)
                        .background(
                            AxiomColors.Emerald500.copy(alpha = 0.20f),
                            RoundedCornerShape(4.dp),
                        ),
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth(low)
                        .height(8.dp)
                        .background(
                            AxiomColors.Emerald500.copy(alpha = 0.45f),
                            RoundedCornerShape(4.dp),
                        ),
                )
            }
        }

        Text(
            text =
                if (s.isLive) "Mean Crr ${"%.4f".format(s.meanCrr)}"
                else "Mean Crr —",
            color = AxiomColors.Slate100.copy(alpha = 0.7f),
            fontSize = 13.sp,
            fontFamily = FontFamily.Monospace,
            modifier = Modifier.padding(top = 12.dp),
        )
    }
}
