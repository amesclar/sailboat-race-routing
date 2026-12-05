import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Where the dev server sends /api and /health. On the host that is the API started by `./dev api`;
// inside the development overlay's container it is the `api` service, which sets VITE_API_TARGET.
// The browser keeps one origin either way, as it does behind nginx in the composed stack.
const API = process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": API,
      "/health": API,
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.ts",
    coverage: {
      provider: "v8",
      reporter: ["text", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/main.tsx", "src/setupTests.ts"],
      // A local floor at the measured baseline, so coverage cannot drop silently. It is
      // deliberately not a declared gate: `frontend_coverage` has an upstream floor of 80
      // and the map needs a real browser before this number can hold one. See .rules/stack.md.
      thresholds: { statements: 66, branches: 66, functions: 66, lines: 66 },
    },
  },
});
