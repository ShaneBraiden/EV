package `in`.wheels.axiomw.data

import io.ktor.client.HttpClient
import io.ktor.client.engine.cio.CIO
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.request.get
import io.ktor.client.request.parameter
import io.ktor.client.statement.bodyAsText
import io.ktor.serialization.kotlinx.json.json
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.Dispatchers
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.decodeFromJsonElement

/**
 * Polls the local FastAPI `/api/replay/<kind>` endpoint over HTTP.
 *
 * This is the *fully-local* path: no Supabase account, no Realtime
 * subscription. The host URL defaults to `http://10.0.2.2:8000` —
 * Android's emulator alias for the host's localhost. Override at build
 * time via `local.properties` → BuildConfig.LOCAL_BACKEND_URL.
 *
 * Polling shape matches the Vercel Edge Function and the React
 * `useTelemetry` hook: cursor by `after_idx`, limit per fetch.
 */
class LocalHttpTelemetryRepository(
    private val baseUrl: String,
    private val pollIntervalMs: Long = 500L,
) : TelemetryRepository {

    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    private val http = HttpClient(CIO) {
        install(ContentNegotiation) { json(json) }
    }

    override fun tyresFlow(): Flow<TyreUiState> = flow {
        var cursor = -1
        var st = TyreUiState()
        while (true) {
            val resp = fetchPage("tyre", cursor) ?: run {
                delay(pollIntervalMs); return@run null
            }
            if (resp != null) {
                cursor = resp.next_after_idx ?: (cursor + resp.records.size)
                for (rec in resp.records) {
                    val tyre = decodePayload<TyreSnapshot>(rec.payload) ?: continue
                    st = when (tyre.corner) {
                        Corner.FL -> st.copy(
                            frontLeftWearMg = tyre.wear_cum, isLive = true,
                        )
                        Corner.FR -> st.copy(
                            frontRightWearMg = tyre.wear_cum, isLive = true,
                        )
                        Corner.RL -> st.copy(
                            rearLeftWearMg = tyre.wear_cum, isLive = true,
                        )
                        Corner.RR -> st.copy(
                            rearRightWearMg = tyre.wear_cum, isLive = true,
                        )
                    }
                    emit(st)
                }
            }
            delay(pollIntervalMs)
        }
    }.flowOn(Dispatchers.IO)

    override fun aeroFlow(): Flow<AeroUiState> = flow {
        var cursor = -1
        while (true) {
            val resp = fetchPage("aero", cursor)
            if (resp != null) {
                cursor = resp.next_after_idx ?: (cursor + resp.records.size)
                for (rec in resp.records) {
                    val a = decodePayload<AeroSnapshot>(rec.payload) ?: continue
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
            delay(pollIntervalMs)
        }
    }.flowOn(Dispatchers.IO)

    override fun rangeFlow(): Flow<RangeUiState> = flow {
        var cursor = -1
        while (true) {
            val resp = fetchPage("range", cursor)
            if (resp != null) {
                cursor = resp.next_after_idx ?: (cursor + resp.records.size)
                for (rec in resp.records) {
                    val r = decodePayload<RangeSnapshot>(rec.payload) ?: continue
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
            delay(pollIntervalMs)
        }
    }.flowOn(Dispatchers.IO)

    private suspend fun fetchPage(kind: String, afterIdx: Int): ReplayPage? = try {
        val resp = http.get("${baseUrl.trimEnd('/')}/api/replay/$kind") {
            parameter("after_idx", afterIdx)
            parameter("limit", 120)
        }
        json.decodeFromString<ReplayPage>(resp.bodyAsText())
    } catch (e: Exception) {
        // Backend may be temporarily down; the caller polls again.
        null
    }

    private inline fun <reified T> decodePayload(payload: JsonObject?): T? =
        if (payload == null) null
        else try {
            json.decodeFromJsonElement<T>(payload)
        } catch (_: Throwable) {
            null
        }
}

@Serializable
internal data class ReplayRecord(
    val kind: String,
    val payload: JsonObject? = null,
)

@Serializable
internal data class ReplayPage(
    val kind: String,
    val count: Int,
    @SerialName("next_after_idx") val next_after_idx: Int? = null,
    val records: List<ReplayRecord> = emptyList(),
)
