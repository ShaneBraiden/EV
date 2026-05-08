/**
 * Vercel Edge Function — serves the deterministic replay JSONL.
 *
 * The R7 ("pitch venue Wi-Fi fails") mitigation: when the React app is
 * loaded with `?replay=1`, the `useTelemetry` hook polls this endpoint
 * instead of subscribing to Supabase Realtime. The JSONL is bundled at
 * build time (vercel.json `includeFiles`).
 *
 * Routes:
 *   /api/replay/tyre        → all TyreSnapshot records, paginated
 *   /api/replay/aero        → all AeroSnapshot records
 *   /api/replay/range       → all RangeSnapshot records
 *   /api/replay/heartbeat   → all Heartbeat records
 *   /api/replay/all         → mixed, in file order
 *
 * Query params:
 *   ?since=<cycle_t_s>      → only records strictly after this t_s
 *   ?limit=<int>            → cap at this many records (default 1000)
 *   ?after_idx=<int>        → cursor by absolute index (used for incremental polling)
 *
 * Response shape:
 *   { kind: string,
 *     count: int,
 *     next_after_idx: int | null,
 *     records: [{kind, payload}, ...] }
 */

import type { VercelRequest, VercelResponse } from "@vercel/node";
import fs from "node:fs";
import path from "node:path";

export const config = {
    runtime: "nodejs",
};

const VALID_KINDS = new Set(["tyre", "aero", "range", "heartbeat", "all"]);
const DEFAULT_LIMIT = 1000;
const MAX_LIMIT = 5000;

const REPLAY_FILE_CANDIDATES = [
    "results/replay/wltc_90s.jsonl",
    path.join(process.cwd(), "results/replay/wltc_90s.jsonl"),
    path.join(process.cwd(), "..", "results/replay/wltc_90s.jsonl"),
];

let cachedRecords: { kind: string; payload: Record<string, unknown> }[] | null = null;
let cachedMtime = 0;

function loadReplay(): typeof cachedRecords {
    let target: string | null = null;
    let stat: fs.Stats | null = null;
    for (const candidate of REPLAY_FILE_CANDIDATES) {
        try {
            const s = fs.statSync(candidate);
            if (s.isFile()) {
                target = candidate;
                stat = s;
                break;
            }
        } catch {
            // Try next candidate.
        }
    }
    if (!target || !stat) return null;

    const mtime = stat.mtimeMs;
    if (cachedRecords && mtime === cachedMtime) {
        return cachedRecords;
    }

    const text = fs.readFileSync(target, "utf8");
    const lines = text.split("\n").filter((l) => l.trim());
    const out: { kind: string; payload: Record<string, unknown> }[] = [];
    for (const line of lines) {
        try {
            const obj = JSON.parse(line);
            if (typeof obj.kind === "string" && obj.payload) out.push(obj);
        } catch {
            // skip malformed lines
        }
    }
    cachedRecords = out;
    cachedMtime = mtime;
    return out;
}

export default function handler(req: VercelRequest, res: VercelResponse) {
    const { kind } = req.query as { kind?: string };
    const k = (kind || "").toLowerCase();
    if (!VALID_KINDS.has(k)) {
        return res.status(400).json({
            error: `kind must be one of ${[...VALID_KINDS].join(", ")}`,
        });
    }

    const since = parseFloat((req.query.since as string) ?? "");
    const after_idx = parseInt((req.query.after_idx as string) ?? "", 10);
    const limit = Math.min(
        MAX_LIMIT,
        Math.max(1, parseInt((req.query.limit as string) ?? `${DEFAULT_LIMIT}`, 10) || DEFAULT_LIMIT),
    );

    const all = loadReplay();
    if (!all) {
        return res.status(503).json({
            error:
                "replay JSONL not found. Run `python -m axiom_w.cli.make_replay` " +
                "before deploying.",
        });
    }

    // Filter by kind first (kept as absolute indices into `all`).
    const matches: { idx: number; record: (typeof all)[number] }[] = [];
    for (let i = 0; i < all.length; i++) {
        if (k === "all" || all[i].kind === k) {
            matches.push({ idx: i, record: all[i] });
        }
    }

    // Apply cursor / since filter.
    let start = 0;
    if (!Number.isNaN(after_idx)) {
        for (let j = 0; j < matches.length; j++) {
            if (matches[j].idx > after_idx) {
                start = j;
                break;
            }
            start = j + 1;
        }
    } else if (Number.isFinite(since)) {
        for (let j = 0; j < matches.length; j++) {
            const t = (matches[j].record.payload as { cycle_t_s?: number }).cycle_t_s;
            if (typeof t === "number" && t > since) {
                start = j;
                break;
            }
            start = j + 1;
        }
    }

    const slice = matches.slice(start, start + limit);
    const next = start + limit < matches.length
        ? slice[slice.length - 1]?.idx ?? null
        : null;

    res.setHeader("Cache-Control", "no-store");
    res.setHeader("Access-Control-Allow-Origin", "*");
    return res.status(200).json({
        kind: k,
        count: slice.length,
        next_after_idx: next,
        records: slice.map((m) => m.record),
    });
}
