package `in`.wheels.axiomw.feature.status

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import `in`.wheels.axiomw.data.SupabaseClient
import `in`.wheels.axiomw.data.TyreUiState
import `in`.wheels.axiomw.ui.components.FourCornerTyreGrid
import `in`.wheels.axiomw.ui.components.StatusPill
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.flow.stateIn

@Composable
fun StatusScreen() {
    val repo = remember { SupabaseClient.provideRepository() }
    val state by remember {
        repo.tyresFlow().stateIn(
            scope = GlobalScope,
            started = SharingStarted.WhileSubscribed(2_000L),
            initialValue = TyreUiState(),
        )
    }.collectAsState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Tyre status", style = MaterialTheme.typography.titleLarge)
            Text(
                "Live 4-corner cumulative wear and per-tyre rolling resistance.",
                style = MaterialTheme.typography.bodyMedium,
            )
            StatusPill(isLive = state.isLive)
        }

        FourCornerTyreGrid(
            fl = state.frontLeftWearMg to state.frontLeftCrr,
            fr = state.frontRightWearMg to state.frontRightCrr,
            rl = state.rearLeftWearMg to state.rearLeftCrr,
            rr = state.rearRightWearMg to state.rearRightCrr,
            isLive = state.isLive,
        )
    }
}
