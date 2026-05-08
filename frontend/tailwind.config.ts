import type { Config } from "tailwindcss";

// AXIOM-W design tokens.
// The same hex values are duplicated in
//   mobile/app/src/main/java/in/wheels/axiomw/ui/theme/Color.kt
// and in docs/design/TOKENS.md (W2 deliverable). Keep them in sync.

const config: Config = {
    content: ["./index.html", "./src/**/*.{ts,tsx}"],
    darkMode: "class",
    theme: {
        extend: {
            fontFamily: {
                sans: ["Inter", "system-ui", "sans-serif"],
                mono: ["JetBrains Mono", "ui-monospace", "monospace"],
            },
            colors: {
                // Brand-locked palette. Three colours only — see DEMO_SCRIPT.md.
                slate: {
                    900: "#0f172a",
                    800: "#1e293b",
                    700: "#334155",
                    100: "#f1f5f9",
                },
                emerald: {
                    500: "#10b981",
                    600: "#059669",
                },
                rose: {
                    500: "#f43f5e",
                    600: "#e11d48",
                },
                // Neutrals
                bg: "#0b1020",
                fg: "#e2e8f0",
            },
            borderRadius: {
                xl: "0.875rem",
                "2xl": "1.125rem",
            },
        },
    },
    plugins: [],
};

export default config;
