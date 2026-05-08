/**
 * SI rounding + threshold colour bands.
 *
 * Threshold sources are cited in docs/ARCHITECTURE.md §3 and the per-claim
 * comments inside each subsystem module. Do not introduce thresholds without
 * a paper-citation block — see the W6 IP-pass rules.
 */

/** Format a number with N significant figures. */
export function sigfig(value: number, n: number = 3): string {
    if (!Number.isFinite(value)) return "—";
    return value.toPrecision(n);
}

/** mg/km display; JRC 2024 anchor is 110. */
export function formatMgPerKm(v: number): string {
    return `${v.toFixed(1)} mg/km`;
}

/** Cd is a fraction; format to 3 decimal places. */
export function formatCd(v: number): string {
    return v.toFixed(3);
}

/** Per-tyre Crr — typical EV range 0.006–0.012. */
export function formatCrr(v: number): string {
    return v.toFixed(4);
}

/** km with one decimal. */
export function formatKm(v: number): string {
    return `${v.toFixed(1)} km`;
}

/** ms with one decimal. */
export function formatMs(v: number): string {
    return `${v.toFixed(1)} ms`;
}

/**
 * Three-band colour helper.
 *
 * - "good" / "warn" / "bad" thresholds are caller-defined; this just maps a
 *   numeric value into one of three bands. The threshold sources must be
 *   cited at the call site (e.g. JRC 110 mg/km, P95 50 ms, etc.).
 */
export function band(v: number, good: number, bad: number): "good" | "warn" | "bad" {
    if (good < bad) {
        // higher is worse
        if (v <= good) return "good";
        if (v >= bad) return "bad";
        return "warn";
    }
    // higher is better
    if (v >= good) return "good";
    if (v <= bad) return "bad";
    return "warn";
}
