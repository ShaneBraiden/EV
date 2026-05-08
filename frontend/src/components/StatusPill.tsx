import { cn } from "@/lib/utils";

interface StatusPillProps {
    status: "live" | "replay" | "local" | "connecting" | "offline";
    error: string | null;
}

const COPY: Record<StatusPillProps["status"], { label: string; cls: string; dot: string }> = {
    live: {
        label: "live",
        cls: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
        dot: "animate-pulse bg-emerald-400",
    },
    replay: {
        label: "replay",
        cls: "border-amber-500/40 bg-amber-500/10 text-amber-300",
        dot: "animate-pulse bg-amber-400",
    },
    local: {
        label: "local",
        cls: "border-sky-500/40 bg-sky-500/10 text-sky-300",
        dot: "animate-pulse bg-sky-400",
    },
    connecting: {
        label: "connecting…",
        cls: "border-slate-700 bg-slate-900/50 text-slate-400",
        dot: "bg-slate-500",
    },
    offline: {
        label: "offline",
        cls: "border-rose-500/40 bg-rose-500/10 text-rose-300",
        dot: "bg-rose-400",
    },
};

export default function StatusPill({ status, error }: StatusPillProps) {
    const c = COPY[status];
    return (
        <span
            className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium",
                c.cls,
            )}
            title={error ?? undefined}
        >
            <span className={cn("size-1.5 rounded-full", c.dot)} />
            {c.label}
        </span>
    );
}
