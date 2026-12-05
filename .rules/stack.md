<!-- profile: python-react -->
<!-- coverage-gates: backend_coverage -->
# Stack profile: python-react (FastAPI and React, one repository)

`apps/api` is a FastAPI service on Python 3.12, locked with uv (commit `uv.lock`, install with
`--frozen`). `apps/web` is React 19 with TypeScript, built by Vite, and the map is MapLibre GL JS.
`compose.yaml` runs both beside a fixtures service that serves `docs/fixtures` and `fixtures/`,
so the stack needs no network.

Every command below is written to run from the repository root, and
`.github/workflows/gates.yml` runs that same string. Change a gate in one place and change it in
the other; a gate CI runs in a different form than this page describes is the bug this profile
exists to prevent.

## Gates

1. **Build** — `npm --prefix apps/web run build` runs `tsc --noEmit` and then emits the bundle to
   `apps/web/dist`. The API has nothing to build: it is interpreted, and its container's last step
   is `uvicorn`.
2. **Test** — `uv --directory apps/api run pytest --cov=app --cov-report=term-missing
   --cov-fail-under={backend_coverage}` and `npm --prefix apps/web run test:coverage`
   (`vitest run --coverage`, thresholds in `apps/web/vite.config.ts`).
3. **Lint and format-check** — the API: `uv --directory apps/api run ruff check .` for lint and
   `uv --directory apps/api run ruff format --check .` for formatting, with
   `uv --directory apps/api run mypy .` in strict mode for types. The web:
   `npm --prefix apps/web run lint` (ESLint, flat config) and
   `npm --prefix apps/web run typecheck` (`tsc --noEmit`).
4. **Audit** — `uv --directory apps/api run pip-audit` and
   `npm --prefix apps/web audit --audit-level=high`. Both cover the whole tree, development
   tooling included, and both are run in CI at every pull request.

The `rules check` workflow stays the required status on `develop` and `master`; `Gates` runs beside
it (see `.rules/local/quality-gates.md` for what branch protection does and does not enforce yet).

## Coverage

One gate is declared: `backend_coverage` at {backend_coverage}%, the API's measured baseline on
2026-12-05. It is high because the skeleton is small, and it only ratchets up, so the first slice
that adds code adds its tests in the same change.

**No frontend coverage gate is declared.** The web's measured baseline is 67% — `App.tsx` is fully
covered, and `MapCanvas.tsx` cannot be exercised in jsdom, which has no WebGL — and the upstream
manifest's floor for `frontend_coverage` is 80. Declaring the gate at 67 would be the dishonesty
this profile exists to prevent, so `apps/web/vite.config.ts` holds a local threshold at the measured
66 instead: it still fails on a drop, and it is not a declared gate. Declare `frontend_coverage` in
the change that lifts the number to 80, which means a real browser suite for the map.

## Tests

- Tests live beside the code they cover: `apps/api/tests/` for the API, `src/*.test.tsx` for the web.
- Mock every external network call; a test never touches production state or a shared cache.
- A path only a real browser, database or device can reach belongs in an integration suite, run
  against a built artifact with the outside world stubbed. The map is one of these: jsdom has no
  WebGL, so `MapCanvas` mounts only outside `MODE === "test"` and its drawing is not asserted here.
- A test asserts behaviour, never that a mock was called.

## Dependencies

- One lockfile per ecosystem — `apps/api/uv.lock` and `apps/web/package-lock.json` — committed,
  installed by the lockfile, never edited by hand.
- An advisory found by an audit is fixed or pinned, not suppressed. The first run of `pip-audit`
  here found `pytest 8.4.2` carrying PYSEC-2026-1845; the floor moved to 9.0.3 rather than the gate
  being lowered.
