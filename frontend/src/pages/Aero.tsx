import { useMemo } from "react";
import KpiCard from "@/components/KpiCard";
import MpcLoopChart from "@/components/MpcLoopChart";
import ShutterGauge from "@/components/ShutterGauge";
import StatusPill from "@/components/StatusPill";
import TimeSeriesChart from "@/components/TimeSeriesChart";
import { useTelemetry } from "@/hooks/useTelemetry";
import { formatCd, formatMs } from "@/lib/formatters";

export default function Aero() {
    const tel = useTelemetry();

    const cdSeries = useMemo(
        () =>
            tel.aeroHistory.map((a) => ({
                t: a.cycle_t_s,
                cd: a.cd_predicted,
                baseline: a.cd_baseline,
            })),
        [tel.aeroHistory],
    );

    const shutterSeries = useMemo(
        () =>
            tel.aeroHistory.map((a) => ({
                t: a.cycle_t_s,
                deg: (a.shutter_angle * 180) / Math.PI,
                thermal_C: a.thermal_proxy - 273.15,
            })),
        [tel.aeroHistory],
    );

    const energyDelta = tel.aero?.energy_delta_kwh_per_100km ?? null;
    const status = tel.aero?.mpc_status ?? "ok";

    return (
        <div className="space-y-6">
            <header className="flex items-baseline justify-between">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Aero</h1>
                    <p className="text-sm text-slate-500">
                        Active wheel-cover shutter — model-predictive control on the
                        learned Cd surrogate.
                    </p>
                </div>
                <StatusPill status={tel.status} error={tel.error} />
            </header>

            <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                    <h3 className="text-xs uppercase tracking-widest text-slate-500">
                        Shutter angle
                    </h3>
                    <div className="mt-2 flex justify-center">
                        <ShutterGauge angleRad={tel.aero?.shutter_angle ?? 0} />
                    </div>
                    <div className="mt-2 text-center text-xs text-slate-500">
                        rate{" "}
                        <span className="font-mono text-slate-300">
                            {tel.aero ? tel.aero.shutter_rate.toFixed(2) : "—"}
                        </span>{" "}
                        rad/s
                    </div>
                </div>

                <KpiCard
                    label="Cd predicted"
                    value={tel.aero ? formatCd(tel.aero.cd_predicted) : "—"}
                    unit="dimensionless"
                    band={
                        tel.aero
                            ? tel.aero.cd_predicted < tel.aero.cd_baseline
                                ? "good"
                                : "warn"
                            : "muted"
                    }
                    placeholder={!tel.aero}
                />

                <KpiCard
                    label="MPC solve"
                    value={tel.aero ? formatMs(tel.aero.mpc_solve_ms) : "—"}
                    unit={status}
                    band={status === "ok" ? "good" : status === "ampc_fallback" ? "warn" : "bad"}
                    placeholder={!tel.aero}
                />
            </section>

            <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div>
                    <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                        Cd predicted vs baseline
                    </h3>
                    <TimeSeriesChart
                        data={cdSeries}
                        xKey="t"
                        series={[
                            { key: "cd", label: "predicted", color: "#10b981" },
                            { key: "baseline", label: "baseline", color: "#64748b" },
                        ]}
                        xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                        yLabel="Cd"
                    />
                </div>
                <div>
                    <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                        Shutter angle (°) and thermal proxy (°C)
                    </h3>
                    <TimeSeriesChart
                        data={shutterSeries}
                        xKey="t"
                        series={[
                            { key: "deg", label: "shutter (°)", color: "#10b981" },
                            { key: "thermal_C", label: "T_disc (°C)", color: "#f59e0b" },
                        ]}
                        xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                    />
                </div>
            </section>

            <section>
                <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                    MPC solve-time distribution
                </h3>
                <MpcLoopChart history={tel.aeroHistory} budgetMs={50} />
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                <div className="flex items-baseline justify-between">
                    <h3 className="text-xs uppercase tracking-widest text-slate-500">
                        Drag-energy delta vs open-shutter baseline
                    </h3>
                    <span className="font-mono text-2xl tabular-nums" data-numeric>
                        {energyDelta === null
                            ? "—"
                            : `${energyDelta >= 0 ? "+" : ""}${energyDelta.toFixed(3)} kWh/100km`}
                    </span>
                </div>
            </section>
        </div>
    );
}
