interface Props {
    angleRad: number;
    /** Maximum angle (default π/2). */
    maxRad?: number;
}

/**
 * Quarter-circle gauge showing shutter open ↔ closed.
 *
 * 0 rad = fully open (left), maxRad = fully closed (top).
 */
export default function ShutterGauge({ angleRad, maxRad = Math.PI / 2 }: Props) {
    const cx = 90;
    const cy = 90;
    const r = 70;
    const a = Math.max(0, Math.min(maxRad, angleRad));
    const ratio = a / maxRad;

    // Arc from west (open) to north (closed).
    const arcStart = { x: cx - r, y: cy };
    const arcEnd = { x: cx, y: cy - r };
    const arcPath = `M ${arcStart.x} ${arcStart.y} A ${r} ${r} 0 0 1 ${arcEnd.x} ${arcEnd.y}`;

    // Pointer at current angle (rotating from west toward north).
    // angle in screen space: 180° → 90°
    const screenAngleDeg = 180 - ratio * 90;
    const rad = (screenAngleDeg * Math.PI) / 180;
    const px = cx + r * Math.cos(rad);
    const py = cy + r * Math.sin(rad);

    return (
        <svg viewBox="0 0 180 110" className="w-full max-w-[280px]">
            <path d={arcPath} fill="none" stroke="#1e293b" strokeWidth={10} />
            <path
                d={arcPath}
                fill="none"
                stroke="#10b981"
                strokeWidth={10}
                strokeDasharray={`${ratio * Math.PI * r * 0.5} ${Math.PI * r * 0.5}`}
                strokeLinecap="round"
            />
            <line
                x1={cx}
                y1={cy}
                x2={px}
                y2={py}
                stroke="#e2e8f0"
                strokeWidth={2.5}
                strokeLinecap="round"
            />
            <circle cx={cx} cy={cy} r={4} fill="#e2e8f0" />
            <text x={cx - r - 4} y={cy + 22} fontSize="10" fill="#64748b">
                open
            </text>
            <text x={cx - 16} y={cy - r - 4} fontSize="10" fill="#64748b">
                closed
            </text>
            <text
                x={cx}
                y={cy + 35}
                fontSize="22"
                fill="#e2e8f0"
                textAnchor="middle"
                fontFamily="JetBrains Mono, monospace"
            >
                {((ratio * 90) | 0).toString().padStart(2, "0")}°
            </text>
        </svg>
    );
}
