import { useMemo } from "react";
import KpiCard from "@/components/KpiCard";
import StatusPill from "@/components/StatusPill";
import TimeSeriesChart from "@/components/TimeSeriesChart";
import { useTelemetry } from "@/hooks/useTelemetry";
import { band, formatCd, formatKm } from "@/lib/formatters";

export default function Overview() {
    const tel = useTelemetry();

    const cumWear =
        (tel.tyres.FL?.wear_cum ?? 0) +
        (tel.tyres.FR?.wear_cum ?? 0) +
        (tel.tyres.RL?.wear_cum ?? 0) +
        (tel.tyres.RR?.wear_cum ?? 0);

    const cdReductionCounts = tel.aero
        ? (tel.aero.cd_baseline - tel.aero.cd_predicted) * 1000
        : null;

    const range = tel.range?.range_remaining_km ?? null;

    // Build a small Cd time series from the aero history.
    const cdSeries = useMemo(
        () =>
            tel.aeroHistory.map((a) => ({
                t: a.cycle_t_s,
                cd: a.cd_predicted,
                baseline: a.cd_baseline,
            })),
        [tel.aeroHistory],
    );

    const wearSeries = useMemo(() => {
        // Group cumulative-wear by cycle_t_s, latest per corner per t.
        const byT = new Map<number, Record<string, number>>();
        for (const t of tel.tyreHistory) {
            const key = t.cycle_t_s;
            const row = byT.get(key) ?? { t: key, FL: 0, FR: 0, RL: 0, RR: 0 };
            row[t.corner] = t.wear_cum;
            byT.set(key, row);
        }
        return [...byT.values()].sort(
            (a, b) => (a.t as number) - (b.t as number),
        );
    }, [tel.tyreHistory]);

    return (
        <div className="space-y-6">
            <header className="flex items-baseline justify-between">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>
                    <p className="text-sm text-slate-500">
                        Live AXIOM-W telemetry — fused regen-aware tyre wear, active-aero MPC,
                        per-tyre Crr.
                    </p>
                </div>
                <StatusPill status={tel.status} error={tel.error} />
            </header>

            <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <KpiCard
                    label="Cum 4-corner wear"
                    value={cumWear.toFixed(2)}
                    unit="mg"
                    band={cumWear > 100 ? "warn" : "good"}
                    placeholder={cumWear === 0}
                />
                <KpiCard
                    label="Cd reduction"
                    value={
                        cdReductionCounts === null
                            ? "—"
                            : (cdReductionCounts >= 0 ? "+" : "") + cdReductionCounts.toFixed(2)
                    }
                    unit="counts"
                    band={
                        cdReductionCounts === null
                            ? "muted"
                            : band(cdReductionCounts, 0.0, -10.0)
                    }
                    placeholder={cdReductionCounts === null}
                />
                <KpiCard
                    label="Range remaining"
                    value={range === null ? "—" : range.toFixed(1)}
                    unit="km"
                    band={range === null ? "muted" : range > 250 ? "good" : "warn"}
                    placeholder={range === null}
                />
            </section>

            {tel.aero && (
                <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                    <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                        <h3 className="text-xs uppercase tracking-widest text-slate-500">
                            Cd vs baseline
                        </h3>
                        <div className="mt-1 font-mono text-2xl tabular-nums">
                            {formatCd(tel.aero.cd_predicted)}
                            <span className="ml-2 text-sm text-slate-500">
                                / {formatCd(tel.aero.cd_baseline)}
                            </span>
                        </div>
                        <div className="mt-3">
                            <TimeSeriesChart
                                data={cdSeries}
                                xKey="t"
                                series={[
                                    { key: "cd", label: "predicted", color: "#10b981" },
                                    { key: "baseline", label: "baseline", color: "#64748b" },
                                ]}
                                height={180}
                                xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                                yLabel="Cd"
                            />
                        </div>
                    </div>
                    <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                        <h3 className="text-xs uppercase tracking-widest text-slate-500">
                            Cumulative wear over time
                        </h3>
                        <div className="mt-1 font-mono text-2xl tabular-nums">
                            {cumWear.toFixed(2)} <span className="text-sm text-slate-500">mg</span>
                        </div>
                        <div className="mt-3">
                            <TimeSeriesChart
                                data={wearSeries}
                                xKey="t"
                                series={[
                                    { key: "FL", label: "FL", color: "#10b981" },
                                    { key: "FR", label: "FR", color: "#34d399" },
                                    { key: "RL", label: "RL", color: "#f59e0b" },
                                    { key: "RR", label: "RR", color: "#fbbf24" },
                                ]}
                                height={180}
                                xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                                yLabel="mg"
                            />
                        </div>
                    </div>
                </section>
            )}

            {tel.range && (
                <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                    <h3 className="text-xs uppercase tracking-widest text-slate-500">
                        Range projection
                    </h3>
                    <div className="mt-1 flex items-baseline gap-3">
                        <div className="font-mono text-3xl tabular-nums">
                            {formatKm(tel.range.range_remaining_km)}
                        </div>
                        <div className="text-xs text-slate-500">
                            band {formatKm(tel.range.range_band_low_km)} –{" "}
                            {formatKm(tel.range.range_band_high_km)}
                        </div>
                    </div>
                </section>
            )}

            <footer className="text-xs text-slate-600">
                <span>
                    {tel.heartbeat
                        ? `Build ${tel.heartbeat.version} · git ${tel.heartbeat.git_sha}`
                        : "no heartbeat received yet"}
                </span>
            </footer>
        </div>
    );
}
