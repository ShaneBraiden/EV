package `in`.wheels.axiomw.feature.tips

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private val W1_TIPS = listOf(
    "Slowing by 5 km/h on highway adds ~12 km of range.",
    "FL tyre wear running 14% above mean — check pressure.",
    "Aero shutter prefers 25%-closed at this speed; auto-engaged.",
)

@Composable
fun TipsScreen() {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Tips", style = MaterialTheme.typography.titleLarge)
        Text(
            "Static W1 tips. W5-B5.3 pulls them from the Supabase `tips` table.",
            style = MaterialTheme.typography.bodyMedium,
        )
        W1_TIPS.forEach { tip ->
            Card {
                Text(tip, modifier = Modifier.padding(16.dp))
            }
        }
    }
}
