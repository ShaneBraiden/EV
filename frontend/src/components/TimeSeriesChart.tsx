import {
    CartesianGrid,
    Legend,
    Line,
    LineChart,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from "recharts";

export interface SeriesSpec {
    key: string;
    label: string;
    color: string;
}

interface Props {
    data: Array<Record<string, number | string>>;
    /** Field name to use for the X axis. */
    xKey: string;
    series: SeriesSpec[];
    height?: number;
    yLabel?: string;
    /** Optional: format function for the X axis tick labels. */
    xTickFmt?: (v: number | string) => string;
    yDomain?: [number | "auto", number | "auto"];
}

/**
 * Multi-series time-series line chart with the AXIOM-W dark theme.
 */
export default function TimeSeriesChart({
    data,
    xKey,
    series,
    height = 220,
    yLabel,
    xTickFmt,
    yDomain,
}: Props) {
    return (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-3">
            <ResponsiveContainer width="100%" height={height}>
                <LineChart data={data} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis
                        dataKey={xKey}
                        stroke="#475569"
                        tick={{ fontSize: 11, fill: "#64748b" }}
                        tickFormatter={xTickFmt}
                    />
                    <YAxis
                        stroke="#475569"
                        tick={{ fontSize: 11, fill: "#64748b" }}
                        domain={yDomain}
                        label={
                            yLabel
                                ? {
                                      value: yLabel,
                                      angle: -90,
                                      position: "insideLeft",
                                      offset: 10,
                                      fill: "#64748b",
                                      fontSize: 11,
                                  }
                                : undefined
                        }
                    />
                    <Tooltip
                        contentStyle={{
                            background: "#0f172a",
                            border: "1px solid #334155",
                            borderRadius: 8,
                            fontSize: 12,
                        }}
                        labelStyle={{ color: "#cbd5e1" }}
                        itemStyle={{ color: "#e2e8f0" }}
                    />
                    <Legend
                        wrapperStyle={{ fontSize: 11, color: "#94a3b8" }}
                        iconType="plainline"
                    />
                    {series.map((s) => (
                        <Line
                            key={s.key}
                            type="monotone"
                            dataKey={s.key}
                            stroke={s.color}
                            strokeWidth={1.6}
                            dot={false}
                            name={s.label}
                            isAnimationActive={false}
                        />
                    ))}
                </LineChart>
            </ResponsiveContainer>
        </div>
    );
}
