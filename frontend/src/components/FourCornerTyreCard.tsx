import { cn } from "@/lib/utils";
import type { TyreSnapshot } from "@/lib/schemas";

interface Props {
    tyres: { FL?: TyreSnapshot; FR?: TyreSnapshot; RL?: TyreSnapshot; RR?: TyreSnapshot };
    /** Threshold (mg) above which a corner colour-pulses red. */
    warnAboveMg?: number;
}

const ORDER: Array<"FL" | "FR" | "RL" | "RR"> = ["FL", "FR", "RL", "RR"];


function band(wear_mg: number, warn: number): "good" | "warn" | "bad" {
    if (wear_mg < warn * 0.5) return "good";
    if (wear_mg < warn) return "warn";
    return "bad";
}

const BAND_CLS: Record<ReturnType<typeof band>, string> = {
    good: "border-emerald-500/30 bg-emerald-500/5",
    warn: "border-amber-500/40 bg-amber-500/5",
    bad: "border-rose-500/40 bg-rose-500/10",
};

const BAND_DOT: Record<ReturnType<typeof band>, string> = {
    good: "bg-emerald-400",
    warn: "bg-amber-400",
    bad: "bg-rose-400",
};


export default function FourCornerTyreCard({ tyres, warnAboveMg = 100 }: Props) {
    return (
        <div className="grid grid-cols-2 gap-3">
            {ORDER.map((corner) => {
                const t = tyres[corner];
                const wear = t?.wear_cum ?? 0;
                const b = band(wear, warnAboveMg);
                const isFront = corner.startsWith("F");
                const isLeft = corner.endsWith("L");
                return (
                    <div
                        key={corner}
                        className={cn(
                            "relative rounded-2xl border p-4 transition",
                            BAND_CLS[b],
                            !t && "opacity-60",
                        )}
                        data-corner={corner}
                    >
                        {/* Tyre sketch */}
                        <div className="absolute inset-x-0 top-0 flex justify-center">
                            <div
                                className={cn(
                                    "mt-2 h-1.5 w-12 rounded-full",
                                    BAND_DOT[b],
                                )}
                            />
                        </div>
                        <div className="mt-3 flex items-center justify-between">
                            <div className="text-xs uppercase tracking-widest text-slate-400">
                                {corner}
                                <span className="ml-2 text-[10px] text-slate-600">
                                    {isFront ? "front" : "rear"}-{isLeft ? "left" : "right"}
                                </span>
                            </div>
                            <span
                                className={cn(
                                    "size-2 rounded-full",
                                    BAND_DOT[b],
                                )}
                                aria-hidden
                            />
                        </div>
                        <div className="mt-2 font-mono text-2xl tabular-nums" data-numeric>
                            {t ? wear.toFixed(2) : "—"}
                            <span className="ml-1 text-xs text-slate-500">mg</span>
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                            wear rate{" "}
                            <span className="font-mono text-slate-300" data-numeric>
                                {t ? t.wear_rate.toFixed(3) : "—"}
                            </span>{" "}
                            mg/s
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                            PM10{" "}
                            <span className="font-mono text-slate-300" data-numeric>
                                {t ? (t.twp_pm10_rate * 1000).toFixed(2) : "—"}
                            </span>{" "}
                            μg/s
                        </div>
                        <div className="mt-1 text-[11px] text-slate-600">
                            Fz{" "}
                            <span className="font-mono">{t ? t.Fz.toFixed(0) : "—"}</span>{" "}
                            N · regen{" "}
                            <span className="font-mono">
                                {t ? (t.regen_share * 100).toFixed(0) : "—"}
                            </span>
                            %
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
