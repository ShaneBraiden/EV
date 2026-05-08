/**
 * Zod mirrors of the canonical pydantic schemas in
 *   axiom_w/telemetry/schema.py.
 *
 * These two definitions MUST stay in sync. ``make notices`` (W6) will
 * cross-check the field names + types. If you change one side, change the
 * other in the same PR.
 */

import { z } from "zod";

export const Corner = z.enum(["FL", "FR", "RL", "RR"]);
export type Corner = z.infer<typeof Corner>;

export const MpcStatus = z.enum(["ok", "infeasible", "ampc_fallback"]);
export type MpcStatus = z.infer<typeof MpcStatus>;

export const SubsystemHealth = z.enum(["ok", "degraded", "down"]);
export type SubsystemHealth = z.infer<typeof SubsystemHealth>;

const baseFields = {
    timestamp: z.string().datetime({ offset: true }),
    cycle_t_s: z.number().nonnegative(),
};

export const TyreSnapshot = z.object({
    ...baseFields,
    corner: Corner,
    slip_long: z.number(),
    slip_lat: z.number(),
    Fz: z.number().nonnegative(),
    Fx: z.number(),
    Fy: z.number(),
    wear_rate: z.number().nonnegative(),
    wear_cum: z.number().nonnegative(),
    twp_pm10_rate: z.number().nonnegative(),
    regen_share: z.number().min(0).max(1),
});
export type TyreSnapshot = z.infer<typeof TyreSnapshot>;

export const AeroSnapshot = z.object({
    ...baseFields,
    shutter_angle: z.number(),
    shutter_rate: z.number(),
    cd_predicted: z.number().nonnegative(),
    cd_baseline: z.number().nonnegative(),
    mpc_solve_ms: z.number().nonnegative(),
    mpc_status: MpcStatus.default("ok"),
    thermal_proxy: z.number(),
    energy_delta_kwh_per_100km: z.number(),
});
export type AeroSnapshot = z.infer<typeof AeroSnapshot>;

export const RangeSnapshot = z.object({
    ...baseFields,
    crr_FL: z.number().nonnegative(),
    crr_FR: z.number().nonnegative(),
    crr_RL: z.number().nonnegative(),
    crr_RR: z.number().nonnegative(),
    crr_var_FL: z.number().nonnegative(),
    crr_var_FR: z.number().nonnegative(),
    crr_var_RL: z.number().nonnegative(),
    crr_var_RR: z.number().nonnegative(),
    mass_correction_kg: z.number(),
    range_remaining_km: z.number().nonnegative(),
    range_band_low_km: z.number().nonnegative(),
    range_band_high_km: z.number().nonnegative(),
});
export type RangeSnapshot = z.infer<typeof RangeSnapshot>;

export const SubsystemStatuses = z.object({
    regenwear: SubsystemHealth.default("ok"),
    aeroshutter: SubsystemHealth.default("ok"),
    wheelrange: SubsystemHealth.default("ok"),
});
export type SubsystemStatuses = z.infer<typeof SubsystemStatuses>;

export const Heartbeat = z.object({
    ...baseFields,
    git_sha: z.string(),
    version: z.string(),
    subsystem_status: SubsystemStatuses.default({
        regenwear: "ok",
        aeroshutter: "ok",
        wheelrange: "ok",
    }),
    replay_mode: z.boolean().default(false),
});
export type Heartbeat = z.infer<typeof Heartbeat>;

export const TelemetryMessage = z.discriminatedUnion("kind", [
    z.object({ kind: z.literal("tyre"), payload: TyreSnapshot }),
    z.object({ kind: z.literal("aero"), payload: AeroSnapshot }),
    z.object({ kind: z.literal("range"), payload: RangeSnapshot }),
    z.object({ kind: z.literal("heartbeat"), payload: Heartbeat }),
]);
export type TelemetryMessage = z.infer<typeof TelemetryMessage>;
