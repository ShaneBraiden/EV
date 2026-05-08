import { useMemo } from "react";
import FourCornerTyreCard from "@/components/FourCornerTyreCard";
import StatusPill from "@/components/StatusPill";
import TimeSeriesChart from "@/components/TimeSeriesChart";
import { useTelemetry } from "@/hooks/useTelemetry";

export default function Tyres() {
    const tel = useTelemetry();

    const wearRateSeries = useMemo(() => {
        // Group by cycle_t_s; each row has wear_rate per corner.
        const byT = new Map<number, Record<string, number>>();
        for (const t of tel.tyreHistory) {
            const key = t.cycle_t_s;
            const row = byT.get(key) ?? { t: key, FL: 0, FR: 0, RL: 0, RR: 0 };
            row[t.corner] = t.wear_rate;
            byT.set(key, row);
        }
        return [...byT.values()].sort((a, b) => (a.t as number) - (b.t as number));
    }, [tel.tyreHistory]);

    const pm10Series = useMemo(() => {
        const byT = new Map<number, Record<string, number>>();
        for (const t of tel.tyreHistory) {
            const key = t.cycle_t_s;
            const row = byT.get(key) ?? { t: key, FL: 0, FR: 0, RL: 0, RR: 0 };
            // Show in μg/s (×1000) for readable axis numbers.
            row[t.corner] = t.twp_pm10_rate * 1000;
            byT.set(key, row);
        }
        return [...byT.values()].sort((a, b) => (a.t as number) - (b.t as number));
    }, [tel.tyreHistory]);

    return (
        <div className="space-y-6">
            <header className="flex items-baseline justify-between">
                <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Tyres</h1>
                    <p className="text-sm text-slate-500">
                        Per-corner wear rate, cumulative wear, and TWP PM10 emissions.
                        Calibrated to JRC 2024 (110 mg/km/vehicle, 1.4–2.2 mg/km PM10/tyre).
                    </p>
                </div>
                <StatusPill status={tel.status} error={tel.error} />
            </header>

            <FourCornerTyreCard tyres={tel.tyres} />

            <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div>
                    <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                        Wear rate (mg/s)
                    </h3>
                    <TimeSeriesChart
                        data={wearRateSeries}
                        xKey="t"
                        series={[
                            { key: "FL", label: "FL", color: "#10b981" },
                            { key: "FR", label: "FR", color: "#34d399" },
                            { key: "RL", label: "RL", color: "#f59e0b" },
                            { key: "RR", label: "RR", color: "#fbbf24" },
                        ]}
                        xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                        yLabel="mg/s"
                    />
                </div>
                <div>
                    <h3 className="mb-2 text-xs uppercase tracking-widest text-slate-500">
                        TWP PM10 (μg/s)
                    </h3>
                    <TimeSeriesChart
                        data={pm10Series}
                        xKey="t"
                        series={[
                            { key: "FL", label: "FL", color: "#10b981" },
                            { key: "FR", label: "FR", color: "#34d399" },
                            { key: "RL", label: "RL", color: "#f59e0b" },
                            { key: "RR", label: "RR", color: "#fbbf24" },
                        ]}
                        xTickFmt={(v) => `${(+v).toFixed(0)}s`}
                        yLabel="μg/s"
                    />
                </div>
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4 text-xs text-slate-500">
                <h3 className="mb-1 text-xs uppercase tracking-widest text-slate-500">
                    Honest scope
                </h3>
                <p className="leading-relaxed">
                    Regen torque is dynamically equivalent to friction-brake torque at the
                    tyre/road interface; this view shows wear <em>given</em> the active
                    torque-blending strategy (claim 1 in IP_NOTES). The PM10 fraction (6%)
                    sits at the centre of the JRC 2024 / OECD 2020 literature spread.
                </p>
            </section>
        </div>
    );
}
