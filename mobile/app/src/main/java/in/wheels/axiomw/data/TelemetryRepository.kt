package `in`.wheels.axiomw.data

import io.github.jan.supabase.createSupabaseClient
import io.github.jan.supabase.postgrest.Postgrest
import io.github.jan.supabase.realtime.PostgresAction
import io.github.jan.supabase.realtime.Realtime
import io.github.jan.supabase.realtime.channel
import io.github.jan.supabase.realtime.postgresChangeFlow
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flow
import kotlinx.serialization.json.Json

/**
 * Repository contract for telemetry consumption on Android.
 *
 * Two implementations:
 *
 * - [SupabaseTelemetryRepository] — real Realtime subscription against the
 *   `axiom_w.{tyre,aero,range}_snapshot` tables. Used when SUPABASE_URL +
 *   SUPABASE_ANON_KEY are baked into BuildConfig.
 * - [StubTelemetryRepository] — deterministic placeholder. Used in unit
 *   tests and as a fallback when the supabase client cannot initialise.
 */
interface TelemetryRepository {
    fun tyresFlow(): Flow<TyreUiState>
    fun aeroFlow(): Flow<AeroUiState>
    fun rangeFlow(): Flow<RangeUiState>
}

data class TyreUiState(
    val frontLeftWearMg: Double = 0.0,
    val frontRightWearMg: Double = 0.0,
    val rearLeftWearMg: Double = 0.0,
    val rearRightWearMg: Double = 0.0,
    val frontLeftCrr: Double = 0.0,
    val frontRightCrr: Double = 0.0,
    val rearLeftCrr: Double = 0.0,
    val rearRightCrr: Double = 0.0,
    val isLive: Boolean = false,
) {
    fun forCorner(c: Corner): Pair<Double, Double> = when (c) {
        Corner.FL -> frontLeftWearMg to frontLeftCrr
        Corner.FR -> frontRightWearMg to frontRightCrr
        Corner.RL -> rearLeftWearMg to rearLeftCrr
        Corner.RR -> rearRightWearMg to rearRightCrr
    }
}

data class RangeUiState(
    val rangeRemainingKm: Double = 0.0,
    val rangeBandLowKm: Double = 0.0,
    val rangeBandHighKm: Double = 0.0,
    val meanCrr: Double = 0.0,
    val isLive: Boolean = false,
)

data class AeroUiState(
    val cdPredicted: Double = 0.0,
    val mpcSolveMs: Double = 0.0,
    val shutterAngleRad: Double = 0.0,
    val mpcStatus: MpcStatus = MpcStatus.OK,
    val isLive: Boolean = false,
)


// Stub repository: emits deterministic seed values; used in tests + offline.
class StubTelemetryRepository : TelemetryRepository {
    private val tyres = MutableStateFlow(
        TyreUiState(
            frontLeftWearMg = 18.4, frontRightWearMg = 19.1,
            rearLeftWearMg = 14.6, rearRightWearMg = 15.0,
            frontLeftCrr = 0.0091, frontRightCrr = 0.0089,
            rearLeftCrr = 0.0090, rearRightCrr = 0.0090,
            isLive = false,
        ),
    )
    private val aero = MutableStateFlow(
        AeroUiState(
            cdPredicted = 0.231, mpcSolveMs = 0.9,
            shutterAngleRad = 1.5707, mpcStatus = MpcStatus.OK, isLive = false,
        ),
    )
    private val range = MutableStateFlow(
        RangeUiState(
            rangeRemainingKm = 372.0,
            rangeBandLowKm = 335.0, rangeBandHighKm = 419.0,
            meanCrr = 0.0090, isLive = false,
        ),
    )

    override fun tyresFlow(): Flow<TyreUiState> = tyres.asStateFlow()
    override fun aeroFlow(): Flow<AeroUiState> = aero.asStateFlow()
    override fun rangeFlow(): Flow<RangeUiState> = range.asStateFlow()
}


// Supabase repository: real Realtime subscriptions over postgres_changes.
class SupabaseTelemetryRepository(
    private val supabaseUrl: String,
    private val supabaseAnonKey: String,
) : TelemetryRepository {

    private val client by lazy {
        createSupabaseClient(supabaseUrl, supabaseAnonKey) {
            install(Postgrest)
            install(Realtime)
        }
    }
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    override fun tyresFlow(): Flow<TyreUiState> = flow {
        val ch = client.channel("axiom_w:tyre_snapshot")
        val flow = ch.postgresChangeFlow<PostgresAction.Insert>(schema = "axiom_w") {
            table = "tyre_snapshot"
        }
        ch.subscribe()

        var st = TyreUiState()
        flow.collect { evt ->
            val payload = evt.record["payload"]?.toString() ?: return@collect
            val tyre = json.decodeFromString<TyreSnapshot>(payload)
            st = when (tyre.corner) {
                Corner.FL -> st.copy(
                    frontLeftWearMg = tyre.wear_cum,
                    isLive = true,
                )
                Corner.FR -> st.copy(
                    frontRightWearMg = tyre.wear_cum,
                    isLive = true,
                )
                Corner.RL -> st.copy(
                    rearLeftWearMg = tyre.wear_cum,
                    isLive = true,
                )
                Corner.RR -> st.copy(
                    rearRightWearMg = tyre.wear_cum,
                    isLive = true,
                )
            }
            emit(st)
        }
    }

    override fun aeroFlow(): Flow<AeroUiState> = flow {
        val ch = client.channel("axiom_w:aero_snapshot")
        val f = ch.postgresChangeFlow<PostgresAction.Insert>(schema = "axiom_w") {
            table = "aero_snapshot"
        }
        ch.subscribe()
        f.collect { evt ->
            val payload = evt.record["payload"]?.toString() ?: return@collect
            val a = json.decodeFromString<AeroSnapshot>(payload)
            emit(
                AeroUiState(
                    cdPredicted = a.cd_predicted,
                    mpcSolveMs = a.mpc_solve_ms,
                    shutterAngleRad = a.shutter_angle,
                    mpcStatus = a.mpc_status,
                    isLive = true,
                ),
            )
        }
    }

    override fun rangeFlow(): Flow<RangeUiState> = flow {
        val ch = client.channel("axiom_w:range_snapshot")
        val f = ch.postgresChangeFlow<PostgresAction.Insert>(schema = "axiom_w") {
            table = "range_snapshot"
        }
        ch.subscribe()
        f.collect { evt ->
            val payload = evt.record["payload"]?.toString() ?: return@collect
            val r = json.decodeFromString<RangeSnapshot>(payload)
            val mean = (r.crr_FL + r.crr_FR + r.crr_RL + r.crr_RR) / 4.0
            emit(
                RangeUiState(
                    rangeRemainingKm = r.range_remaining_km,
                    rangeBandLowKm = r.range_band_low_km,
                    rangeBandHighKm = r.range_band_high_km,
                    meanCrr = mean,
                    isLive = true,
                ),
            )
        }
    }
}
