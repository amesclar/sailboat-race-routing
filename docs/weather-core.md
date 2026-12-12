# The shared weather layer: `weather-core`

The planner no longer carries its own weather client. Open-Meteo and CO-OPS plumbing — the request,
the retry budget, the parsers, the model horizons, the cache protocol and the vector maths — lives in
one tagged package that wind-map owns and both applications install:
`weather_core @ git+https://github.com/amesclar/wind-map@weather-core-v0.2.1#subdirectory=packages/weather-core`
(`uv.lock` records `4cee051…`, the commit that tag pointed at when the pin moved in SCRUM-693).

This page is the planner's half of the seam. The wind-map half — the package's own layout, its
`Profile` object and the tests that prove parity there — is `docs/weather-core.md` in that repository
(SCRUM-717). Read this page to answer "where does this weather rule live?" from the planner's side;
read that one to change the package.

The decision behind the shape is [ADR 0003](adr/0003-two-repos-and-a-pinned-weather-package.md).

## What the package owns

- **The transport.** One pooled `httpx` client per event loop, the per-attempt budget, retryable
  statuses, `Retry-After`, and the hooks an application uses to count a call and record a reply.
- **Open-Meteo.** Request parameters per model, the coverage 400 as its own error, the spent-quota
  error with its reset instant, and the self-hosted fallback base.
- **The parsers.** Forecast wind, the Marine current and wave readers with the snapped-cell rule and
  the all-zero wave policy, the tide series with its datum constants, and the CO-OPS
  `currents_predictions` reader (SCRUM-716). A recorded CO-OPS payload is one of the package's own
  fixtures, and its expected samples are the planner's, so the parse is proven without the network.
- **Policy types and maths.** The model catalogue and its horizon helpers, the forecast-hour window
  rule, the cache protocol with an in-memory and a schema-parameterised SQLite cache, the sample
  dataclasses, unit conversions and vector blending.
- **The land-mask loader.** The 1 km GLOBE reader; the application supplies the asset path.

It imports no `fastapi` and no application module, and a smoke test in the package's suite asserts
that.

## What the planner still decides

Everything that is this application's policy rather than a provider's protocol:

- **Which sources to ask, in which order.** NOAA HRRR (3 km) first and GFS (0.11°) as the warned
  fallback; GFS Wave (0.25°) for waves, displayed and never planned with. The order, the labels and
  the warning are `app/weather.py`'s.
- **The current stations.** The five San Juan harmonic stations, each station's depth bin, the 20 nm
  nearest-two radius and the vector blend of the two that answer. The package parses one station's
  payload; `parse_currents` here is a thin adapter that maps its samples to the planner's and turns
  the package's `ValueError` into a `ConditionsError`.
- **Tide policy.** Friday Harbor above MLLW, with the 25 nm warning when the point is far from it.
- **The windows.** At most 7 days per request, the 16-day forecast horizon, the 2018-01-01 archive
  start, and a window that straddles now answered in two halves: the archive up to the moment, the
  forecast after it, joined hour by hour (SCRUM-924). Each refusal names the rule it broke.
- **Provenance.** What each series says about itself: source, mode (`forecast`, `archived`,
  `prediction`), detail, `resolution_km`, retrieval time and the computed age. There is no
  `measured` mode; none of these sources measures anything.
- **The cache and the budget.** The cache file beside `app.db`, the cache keys (kind, model or
  station, the **unrounded** latitude and longitude, both dates, the mode) and the 30-minute
  lifetime; the upstream spend counter, its `/health` key and the named 503 a spent quota produces.
- **The HTTP surface.** Every route, every response model, and the mapping from the package's
  samples to them. The planner's `CurrentSample`, `WaveSample` and `TideSample` are its own types.

## What a consumer may not put in the package

- A route, a response model or a framework dependency. The package is a library, not a service.
- A database, a deploy pipeline, a secret or an environment variable. Settings arrive through
  `Profile` and function arguments.
- One application's station list, thresholds, model choices or warning strings.
- A provider choice made for both applications. If wind-map and the planner disagree about a source,
  that disagreement belongs in each application, not in a shared default.
- A second copy of something the package already exports. The one exception is a deliberate,
  documented adapter (a thin re-export), which is what keeps existing imports working during a move.

## Bumping the pin

The pin is the contract, so a bump is its own change, in this order:

1. **Tag in wind-map.** A tag on a commit whose package suite is green
   (`weather-core-v0.2.1` for the CO-OPS provider, SCRUM-716).
2. **Bump the rev in `apps/api/pyproject.toml`** under `[tool.uv.sources]`, and the version constraint
   beside it.
3. **Refresh the lock** with `uv lock` in `apps/api`. `uv.lock` records the commit the tag pointed at,
   so `uv sync --frozen` and the image build fetch exactly that tree; a moved tag cannot silently
   change what is installed.
4. **Run `./dev verify`.** The recorded fixtures are the parity check: if the package changed how a
   payload is read, the planner's own recordings say so here rather than in a deployment.
5. **One pull request per consumer.** This repository's PR names the wind-map tag it pins; wind-map's
   own bump is its own PR. There is no atomic change across the two, by design (ADR 0003).

`tools.lock` does **not** cover this package: it pins the TypeScript module sets vendored byte for
byte from wind-map (`chart-render`, `copyable-version`, `feedback`), which cannot be installed from
git the way a Python package can. The Python pin is `pyproject.toml` plus `uv.lock`; the vendor pins
are `tools.lock`. `python3 scripts/tools.py check` verifies the second and says nothing about the
first.

## The operational consequence, stated plainly

Two services are two Open-Meteo clients. Each process keeps its own cache, its own spend counter and
its own share of the free quota; the package gives them the same code, not one budget. A day of plans
in the planner and a day of map loads in wind-map are counted separately, and neither can read the
other's `upstream_spend_today`. If a shared budget ever matters, that is a service call or a shared
store — one of the alternatives ADR 0003 rejected — not something a pin bump can deliver.

## Who owns the source list

The model catalogue and each provider's source table are wind-map's, and its `docs/weather-core.md`
names that owner; this page defers to it rather than restating it. What the planner keeps is its own
copy of the facts it quotes in [`weather-sources.md`](weather-sources.md), re-checked against the
providers and dated there (SCRUM-688). When a source changes, the order is: wind-map's catalogue and
page first, then this repository's pin bump, then the re-check of the planner page.

## What is still not shared

Two payload readers remain here, and both are known rather than accidental:

- **The wind parser and the CO-OPS tide payload reader** in `app/weather.py`. The package reads a
  forecast and a tide *series*; the planner still walks the two payload shapes it asks for.
- **The two-station current blend**, which is planner policy by design (see above), and the adapter
  that presents the shared current reader as the planner's own samples.

The currents parser left this module in SCRUM-693: `parse_currents` is now an adapter over
`weather_core.providers.currents.parse_currents`, so there is one payload walk rather than two. The
tide reader stays until the package owns the CO-OPS datagetter response, not only the tide series;
this page says which side of the seam each rule lives on, not that the split is finished.
