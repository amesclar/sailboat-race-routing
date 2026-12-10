# Chart data: what the route check reads

Five recordings live here, and `app/chart_data.py` turns them into the polygons the check tests.
They ship with the image, so a deployment has a shoreline and charted shoals without configuring
anything; `CHART_DIR` points at another directory of recordings.

| file | source | licence | taken |
| --- | --- | --- | --- |
| `osm-sf-alcatraz.osm` | the OpenStreetMap API, one bounding box around Alcatraz Island | ODbL 1.0, © OpenStreetMap contributors | 2026-12-08 |
| `noaa-enc-sf-bay.geojson` | NOAA ENC Direct to GIS, `encdirect/enc_harbour`, layers `Depth_Area` and `Restricted_Area` | public domain (17 U.S.C. 105) | 2026-12-08 |
| `noaa-enc-deception-wasp.geojson` | the same service, `-122.72,48.38,-122.58,48.46` | public domain (17 U.S.C. 105) | 2026-12-10 |
| `noaa-enc-cattle-pass.geojson` | the same service, `-123.00,48.44,-122.90,48.52` | public domain (17 U.S.C. 105) | 2026-12-10 |
| `noaa-enc-admiralty-inlet.geojson` | the same service, `-122.85,48.02,-122.65,48.18` | public domain (17 U.S.C. 105) | 2026-12-10 |

Each of the three new files names its box, its cells and the day in its own `metadata`, so a finding
can say which chart it read. What each holds, as recorded:

| file | cells | features | with a hole | bytes |
| --- | --- | --- | --- | --- |
| `noaa-enc-deception-wasp.geojson` | `US5SEAQH`, `US5SEAQI`, `US5SEARH`, `US5WA1FO`, `US5WA1GO`, `US5WA31M` | 155 | 15 | 510,419 |
| `noaa-enc-cattle-pass.geojson` | `US5WA1FL`, `US5WA1GL`, `US5WA42M` | 271 | 56 | 1,629,609 |
| `noaa-enc-admiralty-inlet.geojson` | `US5SEALF`, `US5SEALG`, `US5SEALH`, `US5SEAMF`, `US5SEAMG`, `US5SEAMH`, `US5SEANF`, `US5SEANG`, `US5SEANH` | 196 | 13 | 1,341,399 |

## How a recording is made

`app/chart_recording.py` is the recorder and `scripts/record-chart.py` runs it:

```text
uv run python scripts/record-chart.py              # every box
uv run python scripts/record-chart.py cattle-pass  # one box
uv run python scripts/record-chart.py --list       # the boxes and their extents
```

It asks layer 227 for `DRVAL1 < 5` and layer 197 for every restricted area, pages the answers a
thousand features at a time, names each cell from the ENC product catalogue
(`https://charts.noaa.gov/ENCs/ENCProdCat.xml`) and writes one compact line. A cell the catalogue
does not row — `US5WA42M` was one — is kept with its edition and update as `?`, because the copy
quotes the cell and saying `?` is honest where inventing an edition would not be. Nothing in the
test suite touches the network: the recorder's tests answer with fixtures.

## The venue

Central San Francisco Bay, around Alcatraz Island and Treasure Island. The OpenStreetMap box is
`-122.432,37.818,-122.414,37.833`, taken from
`https://api.openstreetmap.org/api/0.6/map?bbox=-122.432,37.818,-122.414,37.833`, with the
`retrieved_at` comment added above the `<osm>` element because the API's XML carries no date.

The NOAA box is `-122.48,37.82,-122.42,37.86`, queried as:

```text
227/query   (Depth_Area)      where=DRVAL1 < 5   outFields=OBJL,DRVAL1,DRVAL2,DSNM
197/query   (Restricted_Area) where=1=1          outFields=OBJL,DSNM,OBJNAM,INFORM
            geometryType=esriGeometryEnvelope, inSR=4326, outSR=4326, f=geojson
```

The three recordings of 2026-12-10 use the same two queries, one result page at a time.

The copied cells, from the ENC product catalog of 2026-12-08, travel in the file's `metadata`:

- `US5OAKFG` — "San Francisco Bay - Alcatraz and Angel Island, CA", edition 1, update 2,
  compilation scale 1:12,000, issued 2026-04-22.
- `US5OAKFF` — "San Francisco Bay - Golden Gate and Marin Peninsula, CA", edition 1, update 3,
  compilation scale 1:22,000, issued 2026-11-12.

The NOAA service says of itself that it is not intended for navigation and is updated weekly. This
is a recording of it, not a chart, and the answer every finding carries names the cells and the day.

## What the check makes of them

- A closed OpenStreetMap way tagged `natural=coastline` or `place=island|islet` is **land**; one
  tagged `seamark:type=rock|shoal` or `natural=shoal|rock|reef` is a **shoal**. Any other tagged way
  in the box is ignored: a cable area is not something the check can fence.
- A NOAA depth area whose shallow value (`DRVAL1`) is under 5 m is a **shoal**; a restricted area
  (`RESARE`) is **restricted**. Deeper water and every other S-57 object are not obstacles.

## Holes and second parts

A depth area with islands cut out of it is kept as it was charted (SCRUM-956): the feature's first
ring is the area and every other ring is a hole, which the check reads as water. A `MultiPolygon`
becomes one obstacle per part, named `part 1`, `part 2` and so on. A ring too short to enclose an
area, or one that is not wholly inside its own ring, is refused by name.

## What is deliberately not here

- **Point seamarks.** A rock charted as a point has no area to test, and a made-up radius would be
  a hazard the chart never stated.
- **Anything outside the two boxes.** This is one venue, not a chart pack.
