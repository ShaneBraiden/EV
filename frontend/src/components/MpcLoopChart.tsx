import { useMemo } from "react";
import type { AeroSnapshot } from "@/lib/schemas";

interface Props {
    history: AeroSnapshot[];
    /** Loop budget (ms). Bars in a bin > budget get rose; <= budget get emerald. */
    budgetMs?: number;
    /** Number of histogram bins. */
    bins?: number;
}

/**
 * Tiny SVG histogram of MPC solve times. Recharts works for time series; for
 * a histogram a hand-rolled SVG keeps the bundle small.
 */
export default function MpcLoopChart({ history, budgetMs = 50, bins = 24 }: Props) {
    const { binEdges, binCounts, p95, max } = useMemo(() => {
        const values = history.map((h) => h.mpc_solve_ms).filter((v) => Number.isFinite(v));
        if (values.length === 0) {
            return { binEdges: [] as number[], binCounts: [] as number[], p95: 0, max: 0 };
        }
        const top = Math.max(...values, budgetMs * 1.5);
        const edges = Array.from({ length: bins + 1 }, (_, i) => (i * top) / bins);
        const counts = new Array(bins).fill(0);
        for (const v of values) {
            const k = Math.min(bins - 1, Math.floor((v / top) * bins));
            counts[k] += 1;
        }
        const sorted = [...values].sort((a, b) => a - b);
        const idx = Math.max(0, Math.floor(0.95 * (sorted.length - 1)));
        return { binEdges: edges, binCounts: counts, p95: sorted[idx], max: top };
    }, [history, bins, budgetMs]);

    if (binEdges.length === 0) {
        return (
            <div className="flex h-40 items-center justify-center rounded-2xl border border-slate-800 bg-slate-900/40 text-sm text-slate-500">
                no MPC samples yet
            </div>
        );
    }

    const W = 480;
    const H = 160;
    const padL = 36;
    const padB = 24;
    const padT = 12;
    const innerW = W - padL - 8;
    const innerH = H - padT - padB;
    const maxCount = Math.max(...binCounts);
    const barW = innerW / bins;
    const budgetX = padL + (budgetMs / max) * innerW;
    const p95X = padL + (p95 / max) * innerW;

    return (
        <svg
            viewBox={`0 0 ${W} ${H}`}
            className="w-full rounded-2xl border border-slate-800 bg-slate-900/40 p-3"
            role="img"
            aria-label={`MPC solve-time histogram, P95 ${p95.toFixed(1)} ms`}
        >
            {/* axis baseline */}
            <line
                x1={padL}
                y1={padT + innerH}
                x2={padL + innerW}
                y2={padT + innerH}
                stroke="#334155"
            />
            {/* bars */}
            {binCounts.map((c, i) => {
                if (c === 0) return null;
                const h = (c / maxCount) * (innerH - 4);
                const x = padL + i * barW + 1;
                const y = padT + innerH - h;
                const overBudget = binEdges[i] >= budgetMs;
                return (
                    <rect
                        key={i}
                        x={x}
                        y={y}
                        width={Math.max(0, barW - 2)}
                        height={h}
                        fill={overBudget ? "#f43f5e" : "#10b981"}
                        opacity={0.85}
                    />
                );
            })}
            {/* budget line */}
            <line
                x1={budgetX}
                y1={padT}
                x2={budgetX}
                y2={padT + innerH}
                stroke="#fde047"
                strokeDasharray="3 3"
            />
            <text x={budgetX + 4} y={padT + 10} fontSize="10" fill="#fde047">
                budget {budgetMs} ms
            </text>
            {/* p95 marker */}
            <line
                x1={p95X}
                y1={padT}
                x2={p95X}
                y2={padT + innerH}
                stroke="#f43f5e"
                strokeDasharray="2 2"
            />
            <text x={p95X + 4} y={padT + 24} fontSize="10" fill="#f43f5e">
                P95 {p95.toFixed(1)} ms
            </text>
            {/* axis labels */}
            <text x={padL} y={H - 4} fontSize="10" fill="#64748b">
                0
            </text>
            <text x={padL + innerW - 22} y={H - 4} fontSize="10" fill="#64748b">
                {max.toFixed(0)} ms
            </text>
            <text x={4} y={padT + 10} fontSize="10" fill="#64748b">
                count
            </text>
        </svg>
    );
}
