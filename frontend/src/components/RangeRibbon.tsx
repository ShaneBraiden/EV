import {
    Area,
    AreaChart,
    CartesianGrid,
    Legend,
    Line,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from "recharts";

interface Row {
    t: number;
    range: number;
    band_low: number;
    band_high: number;
}

interface Props {
    data: Row[];
    height?: number;
}

/**
 * Range projection with EKF-derived 95% confidence band.
 */
export default function RangeRibbon({ data, height = 220 }: Props) {
    return (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-3">
            <ResponsiveContainer width="100%" height={height}>
                <AreaChart data={data} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
                    <defs>
                        <linearGradient id="bandG" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#10b981" stopOpacity={0.35} />
                            <stop offset="100%" stopColor="#10b981" stopOpacity={0.05} />
                        </linearGradient>
                    </defs>
                    <CartesianGrid stroke="#1e293b" strokeDasharray="3 3" />
                    <XAxis
                        dataKey="t"
                        stroke="#475569"
                        tick={{ fontSize: 11, fill: "#64748b" }}
                        tickFormatter={(v) => `${(+v).toFixed(0)}s`}
                    />
                    <YAxis
                        stroke="#475569"
                        tick={{ fontSize: 11, fill: "#64748b" }}
                        label={{
                            value: "km",
                            angle: -90,
                            position: "insideLeft",
                            offset: 10,
                            fill: "#64748b",
                            fontSize: 11,
                        }}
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
                    <Area
                        type="monotone"
                        dataKey="band_high"
                        stroke="none"
                        fill="url(#bandG)"
                        name="95% upper"
                        isAnimationActive={false}
                    />
                    <Area
                        type="monotone"
                        dataKey="band_low"
                        stroke="none"
                        fill="#0b1020"
                        name="95% lower"
                        isAnimationActive={false}
                    />
                    <Line
                        type="monotone"
                        dataKey="range"
                        stroke="#10b981"
                        strokeWidth={2}
                        dot={false}
                        name="km remaining"
                        isAnimationActive={false}
                    />
                </AreaChart>
            </ResponsiveContainer>
        </div>
    );
}
