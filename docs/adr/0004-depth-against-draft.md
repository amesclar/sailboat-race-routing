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

## A recording from the page, and where it lives (SCRUM-917)

The notice used to end at a copied request. It now ends at an action the crew can take: the button
**Record water depth for this course** starts a job on the server, which fetches NOAA ENC `DEPARE`
for the course's box padded by 0.05°, writes the answer as a recording, grids it, and publishes the
box. The notice follows the job's stage and is replaced by one sentence naming the source and the day.

1. **The work runs on the server.** The page posts the box; the API fetches, records and grids. The
grid is a minute of work and the fetch is a minute or two, neither of which belongs in a browser tab,
and the box must be readable by the router afterwards.
2. **The grid code is called, not copied.** The build moved into `app/depth_grid.py`;
   `scripts/build-depth-mask.py` is now the list of committed recordings and the pin, and the
   recording job calls the same module. The committed asset's bytes, its boxes and its `DEPTH_SHA256`
   are unchanged — `--check` still reports the asset as the recordings' rebuild.
3. **A recorded box is an overlay, not a rebuild.** The job writes one `<box>.bin.z` into
   `DEPTH_OVERLAY_DIR`, and `app/depth_mask.py` merges every readable file there with the committed
   grid on each read. The committed asset keeps its corners and its pin; a box that is later promoted
   to the image is a copy of its recording, a row in `RECORDINGS` and a rebuilt pin.
4. **Where the overlay lives is the deployment's business, and the page says which it is.**
   - **A deployment with a volume** names it, and a recording lasts until someone deletes the file.
     The development stack uses the API's data volume at `/data/depth-overlay`, so a container restart
     keeps it.
   - **A deployment with no disk of its own** — a Cloud Run service — names a path on the instance's
     writable layer, `/tmp/depth-overlay`. A restart, a new revision or a cold start loses every
     recording, and the page says so under the finished sentence: "The recording lasts until this
     deployment is replaced." That is the honest limit of a store that does not outlive the instance.
   - **A deployment that names no directory** takes no recording: the route answers 503 with one
     sentence naming `DEPTH_OVERLAY_DIR`, and nothing is written where nobody chose.
   - **Rejected:** a bucket and signed uploads (a new dependency, credentials and a cost for a
     convenience whose permanent answer is a pull request), a database blob (the loader reads files,
     and a 6,552-cell grid is not a row), and recording in the browser (the paging, the grid and the
     service's CORS belong on the server).
5. **One job per box, one box at a time.** A second request for a box already recorded, or already
   running, answers that job instead of building a second grid. A box is capped at 4 degrees square,
   and a refusal names the limit it hit. The fetch is paged past the service's 1,000-area answers,
   retried once, and a failure that survives the retry is one sentence on the page; a box is written
   only when its grid is complete, so a failed job leaves no half-written box.
6. **Measured, 2026-12-10.** The Round Whidbey water padded by 0.05°: 2,649 depth areas, 88.6 s over
   three pages of the service's answer, 8.6 s to grid 78 × 84 = 6,552 cells. The page promises 1 to
   3 minutes; a job that runs longer names its stage rather than counting down.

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
  did, with the "not checked outside the grid" warning, and the page shows the notice (SCRUM-880)
  whose button records that water on the server (SCRUM-917). A recording that must outlive a
  deployment is still a build and a pull request; the overlay is a convenience with a stated life.
- CUDEM stays the better answer for a box that needs it: this decision is a source and a shape, not a
  claim that 1 km is fine survey. A finer raster is a new dependency, a new build and a new ticket.
