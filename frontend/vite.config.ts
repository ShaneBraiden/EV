import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

// AXIOM-W Vite config.
// Forked from the Tremor Dashboard OSS template (Apache-2.0).

export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: {
            "@": path.resolve(__dirname, "./src"),
        },
    },
    server: {
        port: 5173,
        strictPort: true,
        host: true, // bind 0.0.0.0 — convenient for the W7 dry-run from another laptop
    },
    preview: {
        port: 4173,
        strictPort: true,
    },
    build: {
        outDir: "dist",
        sourcemap: true,
        target: "es2022",
    },
    test: {
        environment: "jsdom",
        globals: true,
        setupFiles: ["./src/test-setup.ts"],
        coverage: {
            provider: "v8",
            reporter: ["text", "html", "lcov"],
        },
    },
});
