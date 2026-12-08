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

## Consequences

- A route now plans around a shoal the boat cannot cross, and names the point, the recorded depth and
  the draft that refused it, so a detour has an explanation a crew can check against the chart.
- The mask is coarse and banded: one cell is about a kilometre, so a channel narrower than that is
  averaged into its neighbours; a band says "at least this deep", not how deep; and the datum is chart
  datum, so a rising tide can make a refused cell passable and a falling one the reverse. Tide-adjusted
  depth is out of scope, and the warnings say so by naming the source and the threshold.
- The box is San Francisco Bay. The reference race's water is not covered, so its routes plan as they
  did and carry the "not checked outside the grid" warning — by design, not by accident, and the
  ticket that adds a recording for it is the one that changes this paragraph.
- CUDEM stays the better answer for a box that needs it: this decision is a source and a shape, not a
  claim that 1 km is fine survey. A finer raster is a new dependency, a new build and a new ticket.
