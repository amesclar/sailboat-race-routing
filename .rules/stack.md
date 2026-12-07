<!-- profile: python-react -->
<!-- coverage-gates: backend_coverage -->
# Stack profile: python-react (FastAPI and React, one repository)

`apps/api` is a FastAPI service on Python 3.12, locked with uv. `apps/web` is React 19 with
TypeScript, built by Vite, styled with Tailwind CSS 4, and the map is MapLibre GL JS.
`compose.yaml` runs both beside a fixtures service, so the stack needs no network. The store is
SQLite through SQLAlchemy; the JSON API lives under `/v1`.

This file holds only what a change must obey. How the stack works - the evaluator, the router, the
chart shell, the run page, the local loop and their measured numbers - is
`docs/rules/stack-python-react.md`, generated from `.rules/prose/stack.md`. Read it before changing
behaviour; obey this file on every change.

Every command below runs from the repository root, and `.github/workflows/gates.yml` runs the same
strings. Change a gate in one place and change it in the other.

## Gates

1. **Build** - `npm --prefix apps/web run build` runs `tsc --noEmit` and then emits the bundle to
   `apps/web/dist`. The API has nothing to build: it is interpreted, and its container's last step
   is `uvicorn`.
2. **Test** - `uv --directory apps/api run pytest --cov=app --cov-report=term-missing
   --cov-fail-under={backend_coverage}` and `npm --prefix apps/web run test:coverage`
   (`vitest run --coverage`, thresholds in `apps/web/vite.config.ts`, which also collects the copied
   web suites from `apps/web/src/vendor`), plus the copied tool's own API suite,
   `uv --directory apps/api run pytest feedback`.
3. **Lint and format-check** - the API: `uv --directory apps/api run ruff check .` for lint and
   `uv --directory apps/api run ruff format --check .` for formatting, with
   `uv --directory apps/api run mypy .` in strict mode for types. The web:
   `npm --prefix apps/web run lint` (ESLint, flat config) and
   `npm --prefix apps/web run typecheck` (`tsc --noEmit`).
4. **Audit** - `uv --directory apps/api run pip-audit` and
   `npm --prefix apps/web audit --audit-level=high`. Both cover the whole tree, development
   tooling included, and both are run in CI at every pull request.

`rules check` is the required status on `develop` and `master`; `Gates` runs beside it. The images
workflow builds the API, the web bundle and the deploy target on every pull request and push.

## Coverage

One gate is declared: `backend_coverage` at {backend_coverage}%, the API's measured baseline on
2026-12-05. It only ratchets up, so a change that adds code adds its tests in the same change.

No frontend gate is declared: the web's measured baseline is 67% against the upstream floor of 80,
so `apps/web/vite.config.ts` holds a local threshold at 66 instead. Declare `frontend_coverage` only
in the change that lifts the number to 80, which means a real browser suite for the map.

## Tests

- Tests sit beside the code they cover: `apps/api/tests/` for the API, `src/*.test.tsx` for the web.
- Mock every external network call; a test never touches production state or a shared cache.
- `MapCanvas` needs WebGL, so it mounts only outside `MODE === "test"` and its drawing is asserted
  nowhere; a path only a browser, database or device can reach belongs in an integration suite.
- A test asserts behaviour, never that a mock was called, and selects by role, text or
  `data-testid` - never by class.

## Dependencies

- One committed lockfile per ecosystem - `apps/api/uv.lock` and `apps/web/package-lock.json` -
  installed by the lockfile, never edited by hand.
- **Every declared version is an exact pin, never a range.** Python dependencies are `==`; npm
  dependencies are a bare version, with `apps/web/.npmrc` setting `save-exact=true`. A range is a
  promise to resolve something else tomorrow. A version is raised deliberately, in the change that
  needs it, carrying the rebuilt lockfile and the audit run.
- **Images and tools are pinned the same way**: a patch tag for every base image
  (`python:3.12.16-slim`, `node:24.22.1-alpine`, `nginx:1.29.8-alpine`), and the uv binary CI
  installs (`uv==0.13.13`) is the one the API image installs.
- An advisory found by an audit is fixed or pinned, never suppressed.

## Styling

- `apps/web/src/index.css` is the one stylesheet: `@import "tailwindcss"`, the `@theme` block and the
  element defaults in `@layer base`, in that order. A component carries utilities over the token set,
  not a semantic class.
- Every colour comes from a token; a new utility class needs no ticket, a new token does.
- A test never selects by class.
