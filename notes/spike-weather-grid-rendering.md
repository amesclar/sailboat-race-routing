# Spike: the weather grid on the planner chart — SCRUM-1188

**Answer, first:** draw the grid as one MapLibre **GeoJSON symbol layer** with SVG glyph images built
from the vendored `chart-render` tables — wind barbs coloured by speed, current chevrons coloured by
drift and turned to their set, wave arrows coloured by height. Register a small set of images once
(at most about 52 wind speeds and 4 images each for current and waves) and rotate each feature with
`icon-rotate`. Keep the speed colour wash (heat map) out of the first version; it can be added later
under the barbs with the same grid, as wind-map does. The work the planner still owns is the pure
grid maths, the layer and its style/print handling, and the fetch and cache keyed on the viewport or
course box. Estimated rendering slice: **8 points**, excluding the grid API and fetch/cache work
costed in SCRUM-1189.

Checked 2026-12-16 against this repository and `amesclar/wind-map` at `develop` (pushed
2026-12-13). No product code changed.

## 1. Options compared

| Option | Wind | Current | Waves | Chart and marks stay readable | Fit here |
| --- | --- | --- | --- | --- | --- |
| **A. MapLibre GeoJSON symbol layer + SVG images** (recommended) | Barb turned to `wind_from_deg`, coloured by `windSpeedToColor` | Chevron turned to `current_set_deg`, tier from `currentTier` | Arrow turned to wave from + 180°, tier from `waveTier` | Highest: glyph sits on its point, point placement, collision and zoom thinning handled by the map | Direct: reuses the vendored modules and the plan glyphs' own SVG shapes; drawn in the map canvas, not as DOM markers |
| B. Canvas / custom layer over the map | Arrows or barbs redrawn every move | Same | Same | Similar, but the planner must project every point and redraw on each camera move | Extra custom drawing code that MapLibre's symbol layer already provides |
| C. Raster / image source (colour wash, no glyphs) | Smooth speed colours by bilinear interpolation, as wind-map's `WindColorOverlay` | Tier washes | Tier washes | Good for a field, poor alone: no direction, no value, and over the paper chart it hides soundings unless faded | Best as a **second** layer under A, drawn from the same grid with `buildWindGrid`, `interpolateWindSpeed` and `windSpeedToColor`; not needed for version 1 |

Why A over wind-map's own shape: wind-map uses Leaflet, so its layers are DOM markers (`L.marker`
with an SVG icon) and a canvas gradient pane. The planner already draws plan glyphs as DOM markers
(`useGlyphMarkers` in `courseMarkers.ts`), which suits the handful of leg glyphs but not a grid of up
to 400 points: 400 DOM nodes over the canvas would block pointer events, rebuild on every view and
not be part of the map picture. A symbol layer keeps the grid inside the canvas, draws one source in
one pass, and leaves the marks, sail chips and plan glyphs in their DOM markers above it.

Wind, current and waves each follow the table's shape: a **wind barb** for wind (matching the plan
glyphs and `WeatherLegend`), a **chevron** for current (matching `glyphSvg`'s chevron) and an
**arrow** for waves (matching wind-map's `WaveArrow`). Speed colour comes from the tier table, never
from a second scale in the planner.

## 2. What can be reused from wind-map

Already vendored here, pinned in `tools.lock` at `chart-render-v0.1.0`:

- `windBarb.ts`: `barbFeatures` (pennants, full and half barbs, calm circle).
- `windColorScale.ts`: `COLOR_STOPS`, `windSpeedToColor`, `legendTicks`, `windColorCssGradient`, and
  the grid helpers `buildWindGrid` and `interpolateWindSpeed` for an optional colour wash.
- `currentTiers.ts`: `CURRENT_TIERS`, `currentTier`, `tierRangeLabel`, `CURRENT_TIER_OUTLINE`.
- `waveTiers.ts`: `WAVE_TIERS`, `waveTier`, `waveRangeLabel`, `WAVE_TIER_OUTLINE`.
- `units.ts`: `knotsToUnit` and the unit labels.

Also reusable as ideas from wind-map's grid, though its code is Leaflet-side and is not copied:

- One shared grid for every layer: the barbs, colour wash and pop-ups all read the same points, so a
  second layer never fetches again (`useWindGrid`, SCRUM-122).
- A lattice anchored at 0 (`grid_box._lattice`, SCRUM-267): a pan asks for the strip it revealed and
  reuses the overlapping coordinates from cache instead of refetching every point.
- Density by pixels, not by geography: 80 px between glyphs, capped at 20 per axis (400 points);
  a coarse 160 px preview during a gesture, a 120 px spacing on a slow link, 300 ms settle debounce,
  350 ms preview delay and one retry after 1.5 s (`useWindGrid.ts`, SCRUM-194/196/520).
- Declutter: checkerboard thinning at the paper chart's native zoom, and a 30 px keep-out around
  placed markers (`declutterGridPoints`, SCRUM-211) so a glyph never covers a mark or a sail chip.
- Backend grid shape: bbox plus `cols` and `rows`; points cached per rounded coordinate, model and
  hour in SQLite, one response stores the whole UTC day, 30-minute TTL, `refresh` refetches only
  rows older than the model's newest run, and a regional model's edge is split in half up to a cap
  (`grid_weather_service.py`, `grid_weather_cache.py`).

What is still missing on the planner side:

- A pure grid module (`weatherGrid.ts`): point model, glyph image key and rotation, declutter and
  keep-out, viewport and course-box dimensions, and feature building. Today `featherSvg` and
  `chevronSvg` in `weatherGlyphs.ts` are private; the shared SVG builder should be extracted or a
  grid glyph builder added beside it, with `glyphSvg` kept for the plan markers.
- Image registration and the MapLibre layer (`weatherGridLayer.ts`): `addImage` for each glyph
  image at the right pixel ratio, one GeoJSON source, one symbol layer with
  `icon-allow-overlap: true` and `icon-ignore-placement: true`. Wind image keys are the rounded
  speed (0–50+ kt), so colour and feather count are baked into the image and only rotation varies per
  feature.
- Style redraw: a chart or overlay change calls `setStyle`, which drops every source and layer
  (see `drawCourse` and the `style.load` handler in `courseMount.ts`). The grid layer must redraw
  there like the course line, from the points the page holds, with no refetch.

## 3. Planner specifics

- **Layer order:** chart base and raster overlays < weather grid symbol layer < course line, plan
  legs and route check findings < DOM markers (marks, plan glyphs, sail chips, boat, pop-ups). The
  grid sits under the course and check so a finding is never covered; it sits above the base so it
  reads on the paper chart.
- **One overlay at a time:** the top bar's existing Wind / Current / Waves picker
  (`weatherLayer.ts`) chooses which grid the chart draws; its "not wired" copy goes. Plan glyphs
  and sail chips stay separate markers. The mockups settle whether the **Weather glyphs** tick box
  controls the grid or only the plan glyphs.
- **Use case 1 (SCRUM-1186):** grid follows the visible map. The fetch fires on `moveend` and
  `zoomend` when the settled bbox moved past a threshold or the zoom crossed a grid level, using the
  same two-tier preview and settle pattern as wind-map. Grid dimensions come from the chart size at
  80 px, capped at 20 × 20; at 1440 × 900 that is about 18 × 11 = 198 points.
- **Use case 2 (SCRUM-1190):** grid covers the course box plus a margin of at least one grid cell
  (owner decision, 2026-12-16). Spacing and point count come from SCRUM-1189; as an assumption this
  note uses a 2 NM grid, about 80–200 points over a typical San Juan course box. The same symbol
  layer draws it; the grid stays when the plan is removed and glyphs never depend on legs, so the
  grid path never calls `planGlyphs` and works with an empty course.
- **Camera data:** `courseMount.ts` already reports the settled centre and zoom on `moveend`; the
  grid hook needs the settled bounds as well (via `getBounds()`), so the map view can pass a small
  viewport value rather than read the map from React.
- **Missing or stale data:** no old grid is drawn as current. The hook drops its points and the page
  shows the footer status and Retry (use case 1) or the Plan Setup notice (use case 2); the layer
  draws nothing while the points are empty, the same rule as wind-map's failed settle.

## 4. Performance

- **Point count:** at most 400 per view from the 20 × 20 cap; about 198 on a 1440 × 900 window at
  80 px; the course-box grid is assumed at 80–200 points pending SCRUM-1189's measured numbers.
- **Draw cost:** one GeoJSON source with one symbol feature per point and a few dozen registered
  images is a single MapLibre draw pass; the canvas itself already runs WebGL for the chart. The
  expected cost is far below DOM markers at the same count (one canvas, no 400 layout nodes). The
  exact frame time is a browser measurement, not a unit test.
- **Pan and zoom:** during a gesture a coarse preview grid (160 px spacing, about 10 × 5 = 50
  points at 1600 × 800 in wind-map) is drawn; the fine grid arrives after the 300 ms settle. A
  request is aborted when a newer view or hour supersedes it; a late answer is dropped by sequence
  number. A failed settle is retried once and then leaves the layer empty.
- **Readability:** 48 px glyphs at 80 px spacing are wind-map's tested working density; over the
  planner's paper chart the glyphs need their tier outline (the wind barb's outline and the current
  and wave rims) and the checkerboard thinning below the native zoom. Wave height at 0.25° is a land
  cell over the San Juans, so zeros are not drawn as calm water (the existing land-cell policy in
  `docs/weather-sources.md`).

## 5. Tests

jsdom cannot mount MapLibre (`CourseMap` returns before mounting when `MODE === "test"`), so the
split follows `weatherGlyphs.ts` and `courseLayers.ts`:

- **Pure functions under vitest:** viewport dimensions from chart size and spacing with the 20 × 20
  cap; bbox and lattice rounding; grid feature building; glyph key, colour and rotation per layer
  (wind from degrees, current set, wave from + 180°); declutter checkerboard and 30 px keep-out
  around marks and sail chips; legend labels from `legendTicks` and `tierRangeLabel`; the fetch
  trigger (bbox move threshold, zoom level change, hour or model change); the error and empty
  states. These sit beside the existing `weatherGlyphs.test.ts`, `courseLayers.test.ts` and
  `WeatherLegend.test.tsx`.
- **Browser check:** that the symbol layer draws, that the glyphs land on their points and stay
  readable over the chart at working zoom, that they sit below the course and findings and above the
  tiles, and that a chart change redraws them. The Playwright suite under `apps/web/e2e` can take a
  smoke case (canvas present, grid layer populated through a debug hook if one is added), but it is
  not a gate yet; the legibility pass is a `docs/manual-checks.md` check for the build ticket.

## 6. Print

The first version prints weather at waypoints and sail changes in the plan table only: no map
glyphs and no time-range wind-map print. The printed picture is a capture of the live canvas
(`docs/print-plan.md`), so the grid symbol layer would appear on the sheet unless it is hidden for
the capture. The print build ticket must hide the grid layer while capturing (and stop projecting
the plan weather glyphs onto the sheet). That is a small change to the capture path, not a new print
renderer.

## 7. Recommendation and effort

**Recommendation:** option A — one MapLibre GeoJSON symbol layer with SVG glyph images from the
vendored `chart-render` tables; wind barb, current chevron and wave arrow coloured by their tiers;
speed wash deferred; legend in the existing `WeatherLegend` pattern, extended per overlay and shown
in the weather details area. Reuse wind-map's grid rules (80 px, 20 × 20 cap, anchored lattice,
preview and settle, checkerboard thinning, 30 px keep-out) as pure functions here.

| Candidate build ticket | Scope | Points |
| --- | --- | --- |
| Pure grid module | Glyph builder from `chart-render`, keys, rotation, feature list, declutter and keep-out, dimensions and bbox, tests | 3 |
| Grid layer and redraw | `addImage`, GeoJSON source, symbol layer below the course, redraw on `style.load`, hide during print capture, browser check | 3 |
| Legend and weather details | Wind/current/wave keys per overlay, source and age line, wiring the picker copy | 2 |

The grid API endpoint, fetch hook, cache keys and quota are costed in SCRUM-1189 (about 5 points
for the API and cache, plus the hook beside the web tickets). Model list and window metadata are
SCRUM-1187.

**Still unknown, to settle in the build tickets or by eye:**

- The final grid spacing and point counts for both use cases (SCRUM-1189).
- The true frame cost of 400 symbol features on a low-end laptop; a browser measurement, not a
  claim here.
- MapLibre's SVG `addImage` sharpness at 1× and 2× pixel ratios on the planner's MapLibre 5.24.1;
  a small browser prototype or the first build ticket settles it.
- Whether the colour wash is wanted under the barbs in a later version; the vendored helpers make
  it cheap, but it changes the chart's look and belongs in the mockup review (SCRUM-1186, SCRUM-1190).
