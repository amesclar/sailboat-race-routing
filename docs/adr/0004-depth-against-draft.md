# ADR 0004 — Water depth against the boat's draft

- **Status:** accepted, 2026-12-08
- **Deciders:** the owner's ask of 2026-12-08 on [SCRUM-845](https://nehes.atlassian.net/browse/SCRUM-845),
  "since we have boat dimensions including draft can we use water depth to augment land outlines"; the
  implementation follows [SCRUM-841](https://nehes.atlassian.net/browse/SCRUM-841)'s land-aware frontier
- **Scope:** which numeric depth source the router reads, at what resolution and datum, how it is
  shipped, and what happens where the source has no answer. It does not touch the chart display, the
  tide, or weather.

## Context

The frontier drops a candidate whose step enters a cell the GLOBE land grid calls land. That grid knows
land from sea and nothing else, so water 2 m deep is "clear" to a boat drawing 2.13 m — the same hazard
as a rock, one step later.

The boat already stores `draft_m`, so only the depth was missing. The Depth overlay in the page is CHS
NONNA requested as a rendered WMS picture at zoom 8–12: nothing in the page or the server can read a
depth out of it. NONNA is also a consolidation of Canadian sources, and both recorded venues are in US
water.

The candidates the ticket names, with what each would cost:

| Source | Resolution | Datum | Licence | What it costs here |
| --- | --- | --- | --- | --- |
| NOAA ENC `DEPARE` depth areas | the ENC compilation's bands, 1:12,000–1:22,000 in this recording | chart datum, MLLW | public domain (17 U.S.C. 105) | already a source this repository records and reads (SCRUM-658); no new dependency |
| NOAA NCEI CUDEM, 1/3 arc-second | about 10 m | NAVD 88 or MLLW by tile | public domain | a large download per box and a raster reader (`rasterio` or GDAL) — a new pinned dependency and a build that is no longer offline |
| CHS NONNA via WCS | 10–100 m | chart datum | Open Government Licence – Canada | Canadian jurisdiction only, and a second network source for a venue nothing here routes |
| GEBCO 2024 | 15 arc-second (about 450 m) | mean sea level | free for non-commercial use | coarser than the 1 km grid it would feed, and a global download for a local question |

## Decision

1. **The source is NOAA ENC `Depth_Area` (DEPARE), the same service and fields the route check already
   records** (SCRUM-658). The recording is `apps/api/app/data/depth/noaa-enc-sf-bay-depth.geojson`: every
   depth area inside `-122.55, 37.75, -122.30, 37.90`, from ENC cells US5OAKEF to US5OAKGI, retrieved
   2026-12-08, holding `DRVAL1` (the shallow bound of the band, metres, MLLW), `DRVAL2` and the cell.
2. **The mask is a 1 km grid aligned with the land grid.** `scripts/build-depth-mask.py` fills one byte
   per `0.008333°` cell with the shallowest `DRVAL1` of any area covering the cell's centre or one of
   its four quarter points, in decimetres: 30 × 18 cells, 195 bytes on disk, 540 unpacked. The shallow
   bound is the only number safe to route against — the water is at least that deep, and may be more.
3. **The threshold is not in the file.** The mask holds depths; `app/depth_mask.py` applies the boat's
   draft when it loads them, as `draft × 3.0`: one draft to float the hull, two to take the swell, the
   heel, the tide against it and a metre of chart error. One mask serves every boat, and a draft change
   rebuilds nothing. The factor is `DRAFT_FACTOR` in that module, in one place.
4. **Where the source has no answer, fail closed inside the box.** A cell inside the coverage with no
   depth area is refused, counted and named: silence from the recording is not an answer that the
   water is deep. **Outside the box the mask has no jurisdiction:** the route plans, does not test
   depth, and its warnings say how many sampled points were not checked and which grid stopped there.
   The box is the recorded venue; another venue needs another recording, and `DEPTH_MASK_PATH` names
   it.
5. **The asset is committed and pinned** by `DEPTH_SHA256` in `app/depth_mask.py` and asserted by
   `tests/test_depth_mask.py`. The image ships it at `app/data/`, so a deployment needs no download and
   a restore gets it with the tag. The build reads the recording and needs no network.
6. **An unreadable grid is not a refusal.** Like the land grid, a mask that cannot be read makes every
   route say water depth was not checked rather than refusing to plan; `/health` reports
   `data_sources.depth` as `missing`, and a `DEPTH_MASK_PATH` that points nowhere is a 503 naming the
   setting.

## Several recorded boxes, and the notice when none holds the course (SCRUM-880)

The decision above was written for one box and said so. The reference race is sailed in Puget Sound,
so its routes planned with no depth check at all. This section ends that, and gives a crew whose
water is still unrecorded a way out that is not "ask someone who reads the code".

1. **One asset, several boxes.** The asset header names each recording's box and where its cells
   start; the loader answers a position from the box that holds it and has no jurisdiction outside
   all of them. A second box is a row in `RECORDINGS` in the build script and a rebuilt asset — not
   a second code path, and not a second file for the loader to choose between.
2. **The reference race's water is recorded.** NOAA ENC `DEPARE` round Orcas, San Juan and Lopez
   islands, `-123.20, 48.35, -122.55, 48.85`, the same service, fields and day as the bay: 78 × 60
   cells at 1 km. The extract ships gzipped because it holds 6,951 areas.
3. **A crew whose water has no recording is told.** `GET /v1/depth` reports the boxes, their source
   and their day; the planning modal compares the marks on screen with them and says "water depth is
   not checked for this course" when a mark lies outside every box. Its button gives the steps to
   have a recording made and copies a request naming the race and the course's bounds. The plan still
   runs, as it did, with the warning that depth was not checked: the notice is a request, not a
   refusal.

## Consequences

- A route now plans around a shoal the boat cannot cross, and names the point, the recorded depth and
  the draft that refused it, so a detour has an explanation a crew can check against the chart.
- The mask is coarse and banded: one cell is about a kilometre, so a channel narrower than that is
  averaged into its neighbours; a band says "at least this deep", not how deep; and the datum is chart
  datum, so a rising tide can make a refused cell passable and a falling one the reverse. Tide-adjusted
  depth is out of scope, and the warnings say so by naming the source and the threshold.
- Three boxes are recorded: San Francisco Bay, the San Juan Islands, and Admiralty Inlet and Puget
  Sound, the water the Round Whidbey course is sailed on (SCRUM-914). Each box carries its own day.
  Any other water plans as it
  did, with the "not checked outside the grid" warning, and the page now shows the notice with the
  steps to ask for a recording (SCRUM-880) — a recording is a build and a pull request, not a code
  change.
- CUDEM stays the better answer for a box that needs it: this decision is a source and a shape, not a
  claim that 1 km is fine survey. A finer raster is a new dependency, a new build and a new ticket.
