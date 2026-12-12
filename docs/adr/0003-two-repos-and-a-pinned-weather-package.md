# ADR 0003 — Two repositories and a pinned weather package

- **Status:** accepted, 2026-12-07
- **Deciders:** the owner, on epic [SCRUM-695](https://nehes.atlassian.net/browse/SCRUM-695); the
  extraction is [SCRUM-692](https://nehes.atlassian.net/browse/SCRUM-692), the planner's adoption is
  [SCRUM-693](https://nehes.atlassian.net/browse/SCRUM-693), and the seam documentation is
  [SCRUM-699](https://nehes.atlassian.net/browse/SCRUM-699)
- **Scope:** where shared weather code lives, how the two applications consume it, and what that
  costs. Nothing here decides the map library, the providers or either application's routes.

## Context

The planner (`sailboat-race-routing`) and wind-map grew the same weather client twice: the same
Open-Meteo request, the same retry budget and coverage/quota errors, the same forecast parser, the
same model horizons, and the same wave and tide readers. A change to one had to be made in the other,
and drifted anyway. The planner's `app/weather.py` reached 1 100 lines, most of it plumbing that has
nothing to do with planning a race.

Both applications are separate products with separate deploys, separate databases and separate
repositories, owned by the same person. Neither can be moved into the other, and neither wants a
release of the other to gate its own.

## Decision

1. **The package lives in wind-map**, at `packages/weather-core`, because wind-map is where the
   larger share of the code already was and where the model catalogue lives.
2. **The planner consumes a tag**, not a branch: `weather-core-v0.x.y` pinned in
   `apps/api/pyproject.toml` under `[tool.uv.sources]`, with the commit recorded in `uv.lock`. A moved
   tag cannot change what is installed.
3. **The contract is the tag's public surface**: `Profile`, the provider parsers, the sample types,
   the cache protocol and the vector helpers. A bump is a deliberate act in each consumer, with
   `./dev verify` run against the recorded fixtures in between.
4. **Each application keeps its own policy**: its source list, stations, thresholds, windows,
   provenance labels, cache lifetime, routes and response models. The package owns protocol, not
   preference.
5. **The seam is documented in both repositories** — the package's page in wind-map, the consumer's
   page here — because a reader looks from the repository they are in.

## Alternatives weighed

- **A monorepo.** One checkout, atomic changes, one version. Rejected because it merges two products
  with different deploys, databases and release rhythms to save one pull request per bump, and
  because neither repository's tooling (Python `uv` here, its own stack there, two separate CI
  shapes) is close enough to share without a migration on both sides.
- **A third repository just for the package.** The cleanest ownership story, and the most overhead:
  another repository, another CI, another release process, and two consumers to update for a change
  that only wind-map's code prompted. Rejected while the package's maintainer and consumer are the
  same person.
- **A runtime call: the planner asks wind-map for weather.** This is the only alternative that would
  give one quota, one cache and one place to fix a parser. Rejected for now because it puts a second
  service on the path of every plan, adds authentication and a network hop between two free services,
  and couples the planner's availability to wind-map's deployment. It stays available as a later
  decision (see below).
- **Copy and pin, as `tools.lock` does for the TypeScript modules.** The vendored TypeScript works
  because those modules cannot be installed from git the way a Python package can. For Python, the
  copy would mean two editable trees with no lock-level guarantee, so the tag plus `uv.lock` wins.
- **A shared database or queue between the services.** Out of scope: neither application needs the
  other's data, and ADR 0002 already fixes one SQLite writer per service.

## Consequences

- **No atomic change across the two repositories.** A package change plus its adoption is two pull
  requests, and the consumer only moves when its pin moves. That is the price of independent deploys,
  and it is a real one: a security fix in the package is a two-step release, not one.
- **Two Open-Meteo clients, two budgets.** The package shares code, not quota. Each application keeps
  its own cache, its own spend counter and its own share of the free tier; neither can read the
  other's daily spend. If a shared budget ever matters, that is the service-call alternative, not a
  pin bump.
- **Tag discipline is now load-bearing.** A tag is the only thing between a consumer and a moving
  branch, so it is cut from a green commit of the package's own suite, and it is never moved.
- **The seam has to be written down twice** and kept honest: a page in each repository, and the
  consumer's page defers to wind-map's for the source-list owner rather than restating it.
- **Each application's policy stays visible.** The planner's five stations, 20 nm blend, 25 nm tide
  warning and window rules are in `app/weather.py`, not hidden in a package default.

## Reopen when

- **A third consumer appears**, or the package starts to need a deploy of its own (a queue, a
  database, a scheduled refresh). It is then a service, not a library, and this ADR's shape changes.
- **The budgets matter more than the hop.** If the free Open-Meteo allowance becomes the binding
  constraint, one client for both applications is worth a runtime call.
- **Two-repository changes become routine**, for example a provider change that lands every month.
  That is the point at which a monorepo's atomic pull request is worth its migration.
- **The tag discipline fails in practice** — a moved tag, a lock that fetches something else, or a
  bump that passes here and breaks there. The pin's rules then need a gate, not a document.
- **The TypeScript vendoring and the Python pin start to disagree** about the same rule. One
  mechanism for both is then the simpler answer.
