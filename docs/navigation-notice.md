# The navigation notice

A planned route is a suggestion, not a navigation instruction. This page records the sentence the app
owes a crew, both renderings of it, and why the charts under a plan cannot be sailed by.

## The page's words

Shown with the course on the run page (`data-testid="plan-notice"`, from
`apps/web/src/navigationNotice.ts`):

> Planned routes are suggestions, not navigation instructions. They are computed over public chart and
> forecast services that are not for navigation; check the plan against current charts and Notices to
> Mariners before you use it.

## The file's words

A plotter shows one line of description, not a paragraph, so both GPX files carry the same notice in
fewer words (`app.exports.NOT_A_NAVIGATION_INSTRUCTION`):

> not for navigation: a suggested route over public chart and forecast services; check current charts
> and notices to mariners before you use it

They are two renderings of one notice, not two notices: the page explains it, the file states it, and a
test on each side asserts its own wording. The credit line the licences require — ending in
`Not for navigation` — is unchanged and sits beside both.

## What it covers

The charts and the weather a plan is computed from are public services, not navigation products:

| Source | Why it is not a navigation chart |
| --- | --- |
| NOAA Chart Display | The paper-symbology service, drawn as raster tiles. It is not a corrected ENC with a chart edition and date on screen, and its coverage stops at the Canadian border. |
| CHS charts and NONNA depth | Served through this app's tile route, at a limited zoom. NONNA is a bathymetric overview, not soundings. |
| Open Waters: Seamap, OpenSeaMap | Community and third-party tiles, thin in US waters, licensed for display rather than for navigation. |
| Esri World Imagery | Satellite imagery (SCRUM-822). It is newer than the survey under it and carries no edition, so a mark's position on it is where the picture puts it, not where the chart does. |
| Google satellite imagery | Served only inside a session a key opens (SCRUM-822), and Google's terms forbid storing it. Display only: a row with no key says so instead of drawing an empty chart. |
| The forecast models | One model's opinion on a grid, sampled leg by leg. A model is not an observation and not a Notice to Mariners. |

None of them carries a current edition date or Notices to Mariners, and the router answers one model's
opinion over them. That is the sentence's whole content.

## When an overlay does not answer (SCRUM-1393)

The depth overlay is CHS NONNA's WMS at `https://nonna-geoserver.data.chs-shc.ca/geoserver/wms`
(layer `nonna:NONNA 10`, version 1.3.0, EPSG:3857). That service can answer `503 no healthy
upstream` again and again. A failed overlay tile is the overlay's problem, not the base chart's
(SCRUM-1392), so the base chart keeps drawing. After an overlay's **third** failed tile request the
chart shows one amber line at the lower left (`data-testid="chart-overlay-notice"`, from
`overlayFailures` and `overlayNotice` in `apps/web/src/chartSources.ts`):

> The Depth overlay is not answering. The base chart still shows. Turn Depth off in the chart
> picker, or try again later.

The notice names the overlay's own label, appears once per overlay, and goes when the chart or
overlay selection changes (the style is rebuilt and the counts reset) or when the overlay is turned
off. It is not on the printed sheet. The live check of the depth shading itself is still open on
SCRUM-1393 until the CHS service answers again.

## Where it is asserted

- `apps/api/tests/test_exports.py` — both GPX renderers carry the file's line.
- `apps/web/src/RunPage.test.tsx` — the page shows the page's sentence with a plan.

The licence question behind it — whether a navigation-grade chart can ever be licensed for this app, and
at what price — is SCRUM-821. This page does not answer it.
