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
