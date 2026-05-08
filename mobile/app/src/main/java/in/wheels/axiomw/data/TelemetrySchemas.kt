package `in`.wheels.axiomw.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Kotlin mirrors of the canonical pydantic schemas in
 *   axiom_w/telemetry/schema.py.
 *
 * Field names + types must stay in sync; `make notices` (W6) cross-checks.
 */

@Serializable
enum class Corner {
    @SerialName("FL") FL,
    @SerialName("FR") FR,
    @SerialName("RL") RL,
    @SerialName("RR") RR,
}

@Serializable
enum class MpcStatus {
    @SerialName("ok") OK,
    @SerialName("infeasible") INFEASIBLE,
    @SerialName("ampc_fallback") AMPC_FALLBACK,
}

@Serializable
data class TyreSnapshot(
    val timestamp: String,
    val cycle_t_s: Double,
    val corner: Corner,
    val slip_long: Double,
    val slip_lat: Double,
    val Fz: Double,
    val Fx: Double,
    val Fy: Double,
    val wear_rate: Double,
    val wear_cum: Double,
    val twp_pm10_rate: Double,
    val regen_share: Double,
)

@Serializable
data class AeroSnapshot(
    val timestamp: String,
    val cycle_t_s: Double,
    val shutter_angle: Double,
    val shutter_rate: Double,
    val cd_predicted: Double,
    val cd_baseline: Double,
    val mpc_solve_ms: Double,
    val mpc_status: MpcStatus = MpcStatus.OK,
    val thermal_proxy: Double,
    val energy_delta_kwh_per_100km: Double,
)

@Serializable
data class RangeSnapshot(
    val timestamp: String,
    val cycle_t_s: Double,
    val crr_FL: Double,
    val crr_FR: Double,
    val crr_RL: Double,
    val crr_RR: Double,
    val crr_var_FL: Double,
    val crr_var_FR: Double,
    val crr_var_RL: Double,
    val crr_var_RR: Double,
    val mass_correction_kg: Double,
    val range_remaining_km: Double,
    val range_band_low_km: Double,
    val range_band_high_km: Double,
)

@Serializable
data class Heartbeat(
    val timestamp: String,
    val cycle_t_s: Double,
    val git_sha: String,
    val version: String,
    val replay_mode: Boolean = false,
)
