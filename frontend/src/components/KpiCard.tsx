import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface KpiCardProps {
    label: string;
    value: ReactNode;
    unit?: string;
    delta?: number;
    deltaSuffix?: string;
    /**
     * Status colour band:
     *   - "good"  → emerald
     *   - "warn"  → amber
     *   - "bad"   → rose
     *   - "muted" → default slate (used for placeholders before real data lands)
     */
    band?: "good" | "warn" | "bad" | "muted";
    placeholder?: boolean;
}

const BAND_CLS: Record<NonNullable<KpiCardProps["band"]>, string> = {
    good: "border-emerald-500/40 bg-emerald-500/5",
    warn: "border-amber-500/40 bg-amber-500/5",
    bad: "border-rose-500/40 bg-rose-500/5",
    muted: "border-slate-700 bg-slate-900/40",
};

export default function KpiCard({
    label,
    value,
    unit,
    delta,
    deltaSuffix,
    band = "muted",
    placeholder = false,
}: KpiCardProps) {
    return (
        <div
            className={cn(
                "rounded-2xl border p-5 transition",
                BAND_CLS[band],
                placeholder && "opacity-60",
            )}
            data-placeholder={placeholder ? "true" : undefined}
        >
            <div className="text-xs uppercase tracking-widest text-slate-500">{label}</div>
            <div className="mt-2 flex items-baseline gap-2">
                <div className="font-mono text-3xl tabular-nums" data-numeric>
                    {value}
                </div>
                {unit ? <div className="text-sm text-slate-500">{unit}</div> : null}
            </div>
            {typeof delta === "number" ? (
                <div
                    className={cn(
                        "mt-2 text-xs",
                        delta > 0
                            ? "text-emerald-400"
                            : delta < 0
                              ? "text-rose-400"
                              : "text-slate-500",
                    )}
                >
                    {delta > 0 ? "+" : ""}
                    {delta.toFixed(2)}
                    {deltaSuffix ?? ""}
                </div>
            ) : null}
            {placeholder ? (
                <div className="mt-3 text-[10px] uppercase tracking-widest text-slate-600">
                    mock — replaced W3
                </div>
            ) : null}
        </div>
    );
}
