import { tmpdir } from "node:os";

import { defineConfig, devices } from "@playwright/test";

/**
 * The browser suite (SCRUM-1060). It checks what jsdom cannot: the WebGL chart, a pointer pick,
 * layout at a window size, print, and a downloaded file. Chromium only, on the owner's decision
 * (SCRUM-1059, question 2); WebKit joins later (SCRUM-1069).
 *
 * The suite owns its ports (SCRUM-1063): 5180 for Vite and 8010 for the API, so a `./dev up` on
 * 5173 and 8000 is neither reused nor disturbed. Reusing it was the trap — a running dev stack
 * answers with live weather, and a spec that passes on the crew's stack would fail on the
 * recorded one the suite is supposed to use.
 *
 * Weather comes from the committed recording of 7–8 November 2026, so the chart shows the same
 * wind, current and tide on every run and needs no network. `e2e/fixtures/recorded.ts` names the
 * place and the window.
 *
 * The database is a throwaway file in the system temp folder (SCRUM-1061), named for this run and
 * removed by `e2e/global-teardown.ts`, so a seed never touches `apps/api/data/app.db`.
 */
const WEB_PORT = 5180;
const API_PORT = 8010;
const WEB = `http://127.0.0.1:${WEB_PORT}`;
const API = `http://127.0.0.1:${API_PORT}`;
const DATABASE = `${tmpdir()}/sailboat-e2e-${process.pid}.db`;

process.env.E2E_DATABASE = DATABASE;

export default defineConfig({
  testDir: "./e2e",
  globalTeardown: "./e2e/global-teardown.ts",
  // A spec that passes on the second try is a flake to fix, not a pass to keep. CI hears it out
  // once and keeps the trace of the first, failed try.
  retries: process.env.CI ? 1 : 0,
  // The suite shares one API and one throwaway database (SCRUM-1449): specs run one at a time,
  // so one spec's seeds and deletes never race another spec's page.
  workers: 1,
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
      // `uvicorn` directly, not `./dev api`: the dev loop pins 8000 for the crew's stack, and the
      // suite must not take it. The recordings path is absolute because `uv --directory` moves the
      // working directory into `apps/api` before the app starts.
      command: `CONDITIONS_RECORDINGS="$PWD/fixtures/weather" uv --directory apps/api run uvicorn app.main:app --port ${API_PORT}`,
      cwd: "../..",
      url: `${API}/health`,
      // Always started here, never reused: the server carries the database, so a leftover process
      // from an interrupted run is a different database, and a silent reuse is a mystery failure.
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: "ignore",
      env: { DATABASE_URL: `sqlite:///${DATABASE}` },
    },
    {
      // The Vite server the browser reads, pointed at the suite's own API.
      // `--host 127.0.0.1`: without it Vite binds the name `localhost`, which answers on ::1 alone
      // on a Mac, and the readiness probe asks 127.0.0.1.
      command: `npm run dev -- --port ${WEB_PORT} --strictPort --host 127.0.0.1`,
      url: WEB,
      reuseExistingServer: !process.env.CI,
      timeout: 180_000,
      stdout: "ignore",
      env: { VITE_API_TARGET: API },
    },
  ],
});
