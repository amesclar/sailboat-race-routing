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

## The depth grid in this folder

`depth_1km_sf_bay.bin.z` is the water depth the router tests a boat's draft against (SCRUM-845), on
the same 0.008333° cells as the land grid: 30 columns × 18 rows over `-122.55, 37.75, -122.30,
37.90`, one byte per cell, row-major from the north-west corner, zlib level 9.

- **What a byte means.** 0 is "no depth area recorded in this cell"; 1–250 are the shallowest
  recorded depth bound in decimetres (0.1–25.0 m), from the NOAA ENC `DEPARE` area's `DRVAL1`, at
  chart datum (MLLW). A drying area (a negative height) is stored as 1. The shallow bound is the only
  number safe to route against: the water is at least that deep.
- **The source recording** is `depth/noaa-enc-sf-bay-depth.geojson`: every depth area in that box
  from ENC cells US5OAKEF to US5OAKGI, retrieved 2026-12-08 from NOAA's ENC Direct to GIS service,
  public domain as a U.S. Government work. Its own `metadata` block carries the query box, the
  fields, the notice and the licence.
- **Checksum.** `sha256 55b04ba4c5493e1eb1c819b73863c7bdd038b97ac3189ae588a9491490e89d1c`, asserted
  by `tests/test_depth_mask.py` and named in `app/depth_mask.py`. Upgrading the grid is a pull
  request that changes both, and `python3 scripts/build-depth-mask.py` rebuilds it from the recording
  with the standard library alone (`--check` compares without writing).
- **The threshold is not here.** The mask holds depths; `app/depth_mask.py` applies the boat's draft
  times three when it loads them, so one mask serves every boat. `DEPTH_MASK_PATH` renames it for a
  deployment with its own recording.
- **What it cannot see.** A band is not a continuous surface, one cell is about a kilometre so a
  narrow channel is averaged away, the datum is chart datum and not the tide, and outside the box
  there is no depth at all — the route says how many points it could not check. [ADR
  0004](../../../../docs/adr/0004-depth-against-draft.md) records the choice and what would reopen it.
