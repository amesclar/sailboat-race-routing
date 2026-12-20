import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

import react from "@vitejs/plugin-react";
import { configDefaults, defineConfig } from "vitest/config";

// Where the dev server sends /api and /health. On the host that is the API started by `./dev api`;
// inside the development overlay's container it is the `api` service, which sets VITE_API_TARGET.
// The browser keeps one origin either way, as it does behind nginx in the composed stack.
const API = process.env.VITE_API_TARGET ?? "http://127.0.0.1:8000";

// The build stamp, computed the way app/version.py computes it: VERSION, the short commit, and
// -dirty when the tree's tracked files have uncommitted changes (untracked paths do not count, so a
// scratch folder does not mark a clean build; SCRUM-714). An image build has no repository and no VERSION
// file beside this one, so the Dockerfile passes APP_VERSION and APP_BUILD_SHA instead.
function git(...arguments_: string[]): string | null {
  try {
    const output = execFileSync("git", arguments_, {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    }).trim();
    return output || null;
  } catch {
    return null;
  }
}

function declaredVersion(): string | null {
  if (process.env.APP_VERSION) {
    return process.env.APP_VERSION.trim() || null;
  }
  try {
    return readFileSync(new URL("../../VERSION", import.meta.url), "utf8").trim() || null;
  } catch {
    return null;
  }
}

/**
 * The commit `.git` names, without running git (SCRUM-713). A repository mounted into a container
 * comes without the CLI, and a build that answers `unknown` beside a real checkout is the one thing
 * the stamp exists to prevent: `.git/HEAD` names the branch (or the sha when detached) and
 * `.git/<ref>` — or `packed-refs`, after a `git gc` — holds the sha.
 */
function shaFromGitFiles(): string | null {
  try {
    const directory = new URL("../../.git/", import.meta.url);
    const head = readFileSync(new URL("HEAD", directory), "utf8").trim();
    if (!head.startsWith("ref: ")) {
      return head.slice(0, 7) || null;
    }
    const ref = head.slice("ref: ".length).trim();
    try {
      return readFileSync(new URL(ref, directory), "utf8").trim().slice(0, 7) || null;
    } catch {
      const packed = readFileSync(new URL("packed-refs", directory), "utf8");
      const line = packed.split("\n").find((entry) => entry.endsWith(` ${ref}`));
      return line ? line.split(" ")[0].slice(0, 7) : null;
    }
  } catch {
    return null;
  }
}

function buildStamp(): string {
  const version = declaredVersion() ?? "0.0.0";
  const supplied = process.env.APP_BUILD_SHA?.trim();
  const sha =
    supplied || git("rev-parse", "--short", "HEAD") || shaFromGitFiles() || "unknown";
  const dirty = !supplied && git("status", "--porcelain", "--untracked-files=no") !== null;
  return `${version}-${sha}${dirty ? "-dirty" : ""}`;
}

export default defineConfig({
  plugins: [react()],
  define: {
    __APP_VERSION__: JSON.stringify(buildStamp()),
  },
  server: {
    port: 5173,
    proxy: {
      // The vendored feedback endpoint (SCRUM-650) keeps its `/api/feedback` prefix, so it is
      // listed first and passed through untrimmed: the API mounts it at exactly that path.
      "/api/feedback": { target: API },
      // The API's routes are rooted at `/v1`, and nginx's `proxy_pass http://api:8000/` drops
      // the `/api` prefix because of its trailing slash. The dev proxy does the same, so the page
      // speaks one URL on the host, in the container and in the deploy image.
      "/api": { target: API, rewrite: (path) => path.replace(/^\/api/, "") },
      "/health": API,
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.ts",
    // The browser suite lives in `e2e/` and runs under Playwright (SCRUM-1060). Vitest's default
    // include would collect `*.spec.ts` there and fail on a spec that needs a real browser.
    exclude: [...configDefaults.exclude, "e2e/**"],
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
