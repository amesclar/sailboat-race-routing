# The land grid in this folder

`land_mask_1km.bin.z` is the NOAA/NCEI **GLOBE v1.0** land/sea grid, one bit per 0.008333° cell
(21,600 rows × 43,200 columns, about 1 km at the equator), copied from wind-map's derived asset so
the planner does not carry a second land mask (SCRUM-694). `app/land_mask.py` reads it; nothing else
in the service does.

- **Layout.** One bit per cell, 1 = land, row-major from 90 N / 180 W, the low bit of each byte
  first (numpy's `packbits(..., bitorder="little")`), zlib level 9.
- **Size.** 1,282,678 bytes on disk, 116,640,000 bytes decompressed; the process that inflates it
  peaks at about 123 MB RSS. It is inflated once and remembered, so no request pays for it twice.
- **Checksum.** `sha256 da17af4ad07b27107af3a77841ccf298b4420826651d0c201f0221265777b16f`, asserted
  by `tests/test_land_mask.py` and named in `app/land_mask.py`. It is the pin: upgrading the grid is
  a pull request that changes both.
- **Rebuild.** `scripts/build-land-mask.py` in wind-map rebuilds it from the `global-land-mask`
  package, which is a build dependency only — at runtime this repository needs the standard library
  alone.
- **Licence.** GLOBE is not subject to U.S. copyright; NOAA/NCEI asks for the citation
  doi:10.7289/V52R3PMS. `global-land-mask` is MIT. The image ships this file at `app/data/`
  (`LAND_MASK_PATH` renames it); it is committed, so a restore gets it by checking out the tag.

**What it cannot see.** A 1 km cell that touches the shore is land, and anything smaller than a cell
— a rock, a breakwater, a pontoon, a drying shoal — is invisible. A route brushing a coastline can
therefore be reported as crossing it, which is why every finding names this grid rather than just
"land".

The finer answer is in `chart/`: the recorded OpenStreetMap shoreline and the NOAA ENC depth and
restricted areas that `app/chart_data.py` reads (SCRUM-658). That folder's own README carries their
boxes, queries, licences and cell editions; `CHART_DIR` points a deployment at another recording.

## The current stations in this folder

`currents/stations.json` is the recorded CO-OPS harmonic current-prediction station table the
router blends by place (SCRUM-958, SCRUM-1369): twenty stations from Possession Sound and
Admiralty Inlet north to Point Roberts, each with its name, its position and every depth bin it
publishes, in metres below the surface. The first eight cover the San Juan Islands and were read
on 2026-12-10; the twelve added for the Round Whidbey and BYC courses were read on 2026-12-28 from
the same CO-OPS metadata API (`/mdapi/prod/webapi/stations/<id>.json` and `/<id>/bins.json`);
public domain as U.S. Government works. Only the three bins CO-OPS publishes per station are
listed. A station's bin is chosen per plan from the boat's draft — the published depth nearest
it — so the table carries every bin rather than one chosen number.

Every mark of the three Round Whidbey courses and the 11 BYC courses is within 20 nm of a recorded
station (`tests/test_currents.py` holds it). Worst mark distance per course:

A course outside the station coverage is not refused (SCRUM-1368): a plan with no station within
20 nm, no station at a point, or no station answering for the window runs with zero drift and
carries a warning that names water current and, outside the depth boxes, water depth.

| Course | Worst mark distance | Nearest station |
| --- | --- | --- |
| `round-whidbey-2026` | 4.45 nm at Partridge Point buoy | PUG1625 Point Wilson, 2.7 mi. NE of |
| `round-whidbey-2026-sprint` | 4.45 nm at Partridge Point buoy | PUG1625 Point Wilson, 2.7 mi. NE of |
| `round-whidbey-2026-along-whidbey` | 4.24 nm at Finish - Oak Harbor line | PUG1626 Skagit Bay, 1 mi. north of Rocky Point |
| `vendovi-island-2026-short` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `vendovi-island-2026-long` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `governors-point-2026-short` | 6.49 nm at Chuckanut Island | PUG1707 Sinclair Island, 1.0 nm NE of |
| `governors-point-2026-long` | 6.49 nm at Chuckanut Island | PUG1707 Sinclair Island, 1.0 nm NE of |
| `point-roberts-2026-short` | 7.06 nm at Point Roberts - Buoy #4 | PUG1726 Strait of Georgia, 4.5 nm SW of Point Roberts |
| `point-roberts-2026-long` | 7.06 nm at Point Roberts - Buoy #4 | PUG1726 Strait of Georgia, 4.5 nm SW of Point Roberts |
| `marmetta-cup-2026` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `round-lummi-2026-cw` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `round-lummi-2026-ccw` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `jack-island-2026-short` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |
| `jack-island-2026-long` | 6.40 nm at Start - GP Outfall - Buoy | PUG1710 Hale Passage, east of Lummi Point |

## The depth grid in this folder

`depth_1km.bin.z` is the water depth the router tests a boat's draft against (SCRUM-845, SCRUM-880),
on the same 0.008333° cells as the land grid. It holds four recorded boxes: San Francisco Bay, 30
columns × 18 rows over `-122.55, 37.75, -122.30, 37.90` (2026-12-08), the San Juan Islands, 78 × 60
over `-123.20, 48.35, -122.55, 48.85` (2026-12-08), Admiralty Inlet and Puget Sound, 66 × 72 over
`-122.85, 47.85, -122.30, 48.45` (2026-12-09), the water the Round Whidbey course is sailed on
(SCRUM-914), and Bellingham Bay to Point Roberts, 72 × 58 over `-123.05, 48.525, -122.45,
49.008333` (2026-12-28), the water the BYC courses are sailed on (SCRUM-1369). The Round Whidbey
box already held every mark of the three Round Whidbey courses, so this ticket adds only the BYC
box. Each box carries its own day in the header, so a box recorded later is not dated by the older
ones. The file is zlib level 9 over a JSON header, a newline, then one
byte per cell: the header names each box (name, west, south, cols, rows, offset into the body), the
cell size, the source and the day, so a recording added to the asset needs no constant in the code.
Inside a box the cells run row-major from its north-west corner.

- **What a byte means.** 0 is "no depth area recorded in this cell"; 1–250 are the shallowest
  recorded depth bound in decimetres (0.1–25.0 m), from the NOAA ENC `DEPARE` area's `DRVAL1`, at
  chart datum (MLLW). A drying area (a negative height) is stored as 1. The shallow bound is the only
  number safe to route against: the water is at least that deep.
- **The source recordings** are `depth/noaa-enc-sf-bay-depth.geojson` — every depth area in that box
  from ENC cells US5OAKEF to US5OAKGI — and `depth/noaa-enc-san-juan-islands-depth.geojson.gz`, every
  depth area round Orcas, San Juan and Lopez islands, both read through the same query and fields
  from NOAA's ENC Direct to GIS service (`encdirect/enc_harbour`, layer 227) on 2026-12-08, public
  domain as U.S. Government works. The third is `depth/noaa-enc-admiralty-inlet-depth.geojson.gz`,
  every depth area in `-122.85, 47.85, -122.30, 48.45`   from the same service and fields, fetched
  2026-12-09: 2,040 areas, 4.3 MB gzipped, ENC cells US5SEA*. The fourth is
  `depth/noaa-enc-byc-bellingham-bay-depth.geojson.gz`, every depth area in `-123.05, 48.525,
  -122.45, 49.008333`, fetched 2026-12-28: 4,314 areas, 8.4 MB gzipped. It takes the harbour layer
  (227) for Bellingham Bay and the coastal layer (166) for the Point Roberts water, which is
  charted at coastal scale (ENC cells US5WA* and US3WA1EF); both carry the same `DRVAL1`, `DRVAL2`
  and `DSNM` fields. The San Juan extract is gzipped because it holds 6,951 areas;
  `scripts/build-depth-mask.py` reads either suffix. The SF Bay file's own `metadata` block carries
  its query box, fields, notice and licence.
- **Checksum.** `sha256 403f21a3666366b16ef29316e92ea8224e3a0e208c6d2041684196b49ef3b4de`, asserted
  by `tests/test_depth_mask.py` and named in `app/depth_mask.py`. Upgrading the grid is a pull
  request that changes both, and `python3 scripts/build-depth-mask.py` rebuilds it from the recordings
  with the standard library alone (`--check` compares without writing).
- **The threshold is not here.** The mask holds depths; `app/depth_mask.py` applies the boat's draft
  times three when it loads them, so one mask serves every boat. `DEPTH_MASK_PATH` renames it for a
  deployment with its own recording.
- **A box recorded from the page is not in this file.** `POST /v1/depth/recordings` fetches NOAA ENC
  `DEPARE` for a course's box, writes a one-box asset and its gzipped recording into
  `DEPTH_OVERLAY_DIR`, and the loader merges those files with this asset on every read (SCRUM-917).
  The committed file, its boxes and its pin do not change; the development stack keeps the overlay on
  its data volume, and a deployment with no disk keeps it for the life of the instance. To promote a
  recorded box to the image, copy its `<box>.geojson.gz` here, add a row to `RECORDINGS` in
  `scripts/build-depth-mask.py`, and rebuild: `--check` then reports the new pin.
- **What it cannot see.** A band is not a continuous surface, one cell is about a kilometre so a
  narrow channel is averaged away, the datum is chart datum and not the tide, and outside the box
  there is no depth at all — the route says how many points it could not check. [ADR
  0004](../../../../docs/adr/0004-depth-against-draft.md) records the choice and what would reopen it.

## The sample polar table in this folder

`polar/polar-sample.csv` is the table a crew downloads from **Import a polar** (SCRUM-968): a header
row of wind speeds and one row per wind angle, the smallest shape the importer accepts. It is served
by `GET /v1/polar-sets/sample` as `polar-sample.csv`, and `tests/test_polars.py` reads it through the
importer so the download cannot drift from the parser.

`polar/polar-sample-broken.csv` is the same table with a word where a speed should be. It is never
served: the manual check's refusal step names it by path, and its job is to prove the sentence that
names the bad cell.
