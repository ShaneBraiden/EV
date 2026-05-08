import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { getSupabase } from "@/lib/supabase";
import {
    AeroSnapshot,
    Heartbeat,
    RangeSnapshot,
    TyreSnapshot,
    type TelemetryMessage,
} from "@/lib/schemas";

/**
 * Telemetry source dispatch. Three modes, picked in this order:
 *
 *   1. **Replay** when `?replay=1` — poll the bundled JSONL via the
 *      Vercel Edge Function (production) *or* the local FastAPI route
 *      (`make local`) at the same path: `/api/replay/<kind>`.
 *   2. **Live** when Supabase URL+key are configured — subscribe to
 *      `postgres_changes` on `axiom_w.{kind}_snapshot`.
 *   3. **Local** otherwise — poll `/api/replay/<kind>` against the local
 *      FastAPI backend (default `VITE_API_URL = http://localhost:8000`).
 *
 * The hook returns a small, pre-shaped state object the four pages
 * consume directly.
 */

const TYRE_RING = 200;
const AERO_RING = 200;
const RANGE_RING = 200;

const REPLAY_PATH = "/api/replay";
const DEFAULT_LOCAL_API = "http://localhost:8000";

export interface TelemetryState {
    /** Latest per-corner tyre snapshot. */
    tyres: { FL?: TyreSnapshot; FR?: TyreSnapshot; RL?: TyreSnapshot; RR?: TyreSnapshot };
    /** Sliding window of recent tyre snapshots. */
    tyreHistory: TyreSnapshot[];
    aero?: AeroSnapshot;
    aeroHistory: AeroSnapshot[];
    range?: RangeSnapshot;
    rangeHistory: RangeSnapshot[];
    heartbeat?: Heartbeat;
    /** Connection status — describes both source and reachability. */
    status: "live" | "replay" | "local" | "connecting" | "offline";
    error: string | null;
}

const EMPTY_STATE: TelemetryState = {
    tyres: {},
    tyreHistory: [],
    aeroHistory: [],
    rangeHistory: [],
    status: "connecting",
    error: null,
};


function pushBounded<T>(arr: T[], item: T, max: number): T[] {
    const next = arr.length >= max ? arr.slice(arr.length - max + 1) : arr.slice();
    next.push(item);
    return next;
}

function applyMessage(prev: TelemetryState, msg: TelemetryMessage): TelemetryState {
    if (msg.kind === "tyre") {
        const t = msg.payload;
        return {
            ...prev,
            tyres: { ...prev.tyres, [t.corner]: t },
            tyreHistory: pushBounded(prev.tyreHistory, t, TYRE_RING),
        };
    }
    if (msg.kind === "aero") {
        const a = msg.payload;
        return {
            ...prev,
            aero: a,
            aeroHistory: pushBounded(prev.aeroHistory, a, AERO_RING),
        };
    }
    if (msg.kind === "range") {
        const r = msg.payload;
        return {
            ...prev,
            range: r,
            rangeHistory: pushBounded(prev.rangeHistory, r, RANGE_RING),
        };
    }
    if (msg.kind === "heartbeat") {
        return { ...prev, heartbeat: msg.payload };
    }
    return prev;
}


function parseRecord(rec: { kind: string; payload: unknown }): TelemetryMessage | null {
    try {
        if (rec.kind === "tyre") return { kind: "tyre", payload: TyreSnapshot.parse(rec.payload) };
        if (rec.kind === "aero") return { kind: "aero", payload: AeroSnapshot.parse(rec.payload) };
        if (rec.kind === "range") return { kind: "range", payload: RangeSnapshot.parse(rec.payload) };
        if (rec.kind === "heartbeat") return { kind: "heartbeat", payload: Heartbeat.parse(rec.payload) };
    } catch {
        // Drop malformed silently.
    }
    return null;
}


function localApiBase(): string {
    const v = import.meta.env.VITE_API_URL;
    return typeof v === "string" && v.length > 0
        ? (v as string).replace(/\/+$/, "")
        : DEFAULT_LOCAL_API;
}


// ---------------------------------------------------------------------------
// Public hook
// ---------------------------------------------------------------------------
export function useTelemetry(): TelemetryState {
    const [params] = useSearchParams();
    const replay = params.get("replay") === "1";
    const [state, setState] = useState<TelemetryState>(EMPTY_STATE);
    const cursors = useRef({ tyre: -1, aero: -1, range: -1, heartbeat: -1 });

    // Polling path — used in replay-mode and in local-mode (no Supabase).
    useEffect(() => {
        const sb = getSupabase();
        const usePoll = replay || !sb;
        if (!usePoll) return;

        let cancelled = false;
        cursors.current = { tyre: -1, aero: -1, range: -1, heartbeat: -1 };
        // Replay mode hits a same-origin path (Vercel function or
        // FastAPI's mounted /api/replay); local mode targets the
        // FastAPI host directly so the React dev server (5173) can
        // talk to the API on (8000).
        const baseUrl = replay ? "" : localApiBase();
        setState((s) => ({
            ...s,
            status: replay ? "replay" : "local",
            error: null,
        }));

        const tick = async () => {
            for (const kind of ["tyre", "aero", "range", "heartbeat"] as const) {
                if (cancelled) return;
                try {
                    const url = `${baseUrl}${REPLAY_PATH}/${kind}?after_idx=${cursors.current[kind]}&limit=120`;
                    const r = await fetch(url);
                    if (!r.ok) throw new Error(`replay ${kind} status ${r.status}`);
                    const body = (await r.json()) as {
                        records: { kind: string; payload: unknown }[];
                        next_after_idx: number | null;
                    };
                    for (const rec of body.records) {
                        const parsed = parseRecord(rec);
                        if (parsed) setState((s) => applyMessage(s, parsed));
                    }
                    if (body.next_after_idx !== null) {
                        cursors.current[kind] = body.next_after_idx;
                    } else if (body.records.length > 0) {
                        cursors.current[kind] += body.records.length;
                    }
                } catch (e) {
                    setState((s) => ({
                        ...s,
                        status: "offline",
                        error: (e as Error).message,
                    }));
                }
            }
        };

        void tick();
        const id = window.setInterval(() => void tick(), 500);
        return () => {
            cancelled = true;
            window.clearInterval(id);
        };
    }, [replay]);

    // Live (Supabase) — only when configured AND not in replay mode.
    useEffect(() => {
        if (replay) return;
        const sb = getSupabase();
        if (!sb) return; // local-mode poll above handles this case.
        setState((s) => ({ ...s, status: "connecting", error: null }));

        const cleanups: Array<() => void> = [];
        for (const [kind, table] of [
            ["tyre", "tyre_snapshot"],
            ["aero", "aero_snapshot"],
            ["range", "range_snapshot"],
            ["heartbeat", "heartbeat"],
        ] as const) {
            const ch = sb
                .channel(`live:${table}`)
                .on(
                    "postgres_changes" as unknown as never,
                    {
                        event: "INSERT",
                        schema: "axiom_w",
                        table,
                    } as never,
                    (payload: { new: { payload: unknown } }) => {
                        const msg = parseRecord({ kind, payload: payload.new.payload });
                        if (msg) setState((s) => applyMessage(s, msg));
                    },
                )
                .subscribe((status: string) => {
                    if (status === "SUBSCRIBED") {
                        setState((s) =>
                            s.status === "connecting" ? { ...s, status: "live" } : s,
                        );
                    } else if (status === "CHANNEL_ERROR" || status === "TIMED_OUT") {
                        setState((s) => ({
                            ...s,
                            status: "offline",
                            error: `${table}: ${status}`,
                        }));
                    }
                });
            cleanups.push(() => {
                void ch.unsubscribe();
            });
        }
        return () => {
            cleanups.forEach((fn) => fn());
        };
    }, [replay]);

    return state;
}
