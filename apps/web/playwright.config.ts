import { defineConfig, devices } from "@playwright/test";

/**
 * The browser suite (SCRUM-1060). It checks what jsdom cannot: the WebGL chart, a pointer pick,
 * layout at a window size, print, and a downloaded file. Chromium only, on the owner's decision
 * (SCRUM-1059, question 2); WebKit joins later (SCRUM-1069).
 *
 * Both servers start here, so `./dev e2e` needs no second terminal: Vite on 5173 with the `/api`
 * proxy, and the API on 8000. `reuseExistingServer` means a `./dev up` that is already running is
 * used instead of a second one fighting for the same ports.
 */
const WEB = "http://127.0.0.1:5173";
const API = "http://127.0.0.1:8000";

export default defineConfig({
  testDir: "./e2e",
  // A spec that passes on the second try is a flake to fix, not a pass to keep. CI hears it out
  // once and keeps the trace of the first, failed try.
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: WEB,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      // `./dev api` is the host loop: it stamps the build and runs uvicorn, and it needs uv.
      command: "./dev api",
      cwd: "../..",
      url: `${API}/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
      stdout: "ignore",
    },
    {
      // The Vite server the browser reads, with the same `/api` and `/health` proxy the dev loop uses.
      command: "npm run dev",
      url: WEB,
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
      stdout: "ignore",
    },
  ],
});
