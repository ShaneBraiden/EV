import { useMemo } from "react";
import KpiCard from "@/components/KpiCard";
import RangeRibbon from "@/components/RangeRibbon";
import StatusPill from "@/components/StatusPill";
import TimeSeriesChart from "@/components/TimeSeriesChart";
import { useTelemetry } from "@/hooks/useTelemetry";
import { formatCrr, formatKm } from "@/lib/formatters";

export default function Range() {
    const tel = useTelemetry();

    const ribbon = useMemo(
        () =>
            tel.rangeHistory.map((r) => ({
                t: r.cycle_t_s,
                range: r.range_remaining_km,
                band_low: r.range_band_low_km,
                band_high: r.range_band_high_km,
            })),
        [tel.rangeHistory],
    );

    const crrSeries = useMemo(
        () =>
            tel.rangeHistory.map((r) => ({
                t: r.cycle_t_s,
                FL: r.crr_FL,
                FR: r.crr_FR,
                RL: r.crr_RL,
                RR: r.crr_RR,
            })),
        [tel.rangeHistory],
    );

    const meanCrr = tel.range
        ? (tel.range.crr_FL + tel.range.crr_FR + tel.range.crr_RL + tel.range.crr_RR) / 4
        : null;

    return (
        <div className="space-y-6">
            <header className="flex items-baseline justify-between">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Range</h1>
                    <p className="text-sm text-slate-500">
                        Per-tyre rolling-resistance live estimation. RLS-with-forgetting +
                        EKF over longitudinal dynamics — no extra sensors required.
                    </p>
                </div>
                <StatusPill status={tel.status} error={tel.error} />
            </header>

            <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                <KpiCard
                    label="Range remaining"
                    value={tel.range ? formatKm(tel.range.range_remaining_km) : "—"}
                    band={tel.range && tel.range.range_remaining_km > 250 ? "good" : "warn"}
                    placeholder={!tel.range}
                />
                <KpiCard
                    label="Mean Crr"
                    value={meanCrr !== null ? formatCrr(meanCrr) : "—"}
                    band={
                        meanCrr === null
                            ? "muted"
                            : meanCrr < 0.011
                              ? "good"
                              : meanCrr < 0.014
                                ? "warn"
                                : "bad"
                    }
                    placeholder={meanCrr === null}
                />
                <KpiCard
                    label="Mass correction"
                    value={
                        tel.range
                            ? `${tel.range.mass_correction_kg >= 0 ? "+" : ""}${tel.range.mass_correction_kg.toFixed(1)}`
                            : "—"
                    }
                    unit="kg vs default"
                    band={tel.range ? "good" : "muted"}
                    placeholder={!tel.range}
                />
            </section>

            <section>
                <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                    Range projection with EKF 95% band
                </h3>
                <RangeRibbon data={ribbon} />
                {tel.range && (
                    <div className="mt-2 inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/5 px-3 py-1 text-xs text-emerald-200">
                        <span>If you slow 5 km/h:</span>
                        <span className="font-mono">
                            +{formatKm(maxIfSlow(ribbon))}
                        </span>
                    </div>
                )}
            </section>

            <section>
                <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                    Per-tyre Crr
                </h3>
                <TimeSeriesChart
                    data={crrSeries}
                    xKey="t"
                    series={[
                        { key: "FL", label: "FL", color: "#10b981" },
                        { key: "FR", label: "FR", color: "#34d399" },
                        { key: "RL", label: "RL", color: "#f59e0b" },
                        { key: "RR", label: "RR", color: "#fbbf24" },
                    ]}
                    xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                    yLabel="Crr"
                    yDomain={[0.005, 0.020]}
                />
            </section>
        </div>
    );
}


/**
 * Heuristic for the "if you slow 5 km/h" callout from the latest ribbon
 * point — uses a constant 0.003 kWh/km/(km/h) sensitivity.
 */
function maxIfSlow(rows: Array<{ range: number }>): number {
    if (rows.length === 0) return 0;
    const last = rows[rows.length - 1].range;
    return Math.max(0, last * (5 * 0.003) / 0.16);
}
