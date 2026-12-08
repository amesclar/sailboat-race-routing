# Chart data: what the route check reads

Two recordings live here, and `app/chart_data.py` turns them into the polygons the check tests.
They ship with the image, so a deployment has a shoreline and charted shoals without configuring
anything; `CHART_DIR` points at another directory of recordings.

| file | source | licence | taken |
| --- | --- | --- | --- |
| `osm-sf-alcatraz.osm` | the OpenStreetMap API, one bounding box around Alcatraz Island | ODbL 1.0, © OpenStreetMap contributors | 2026-12-08 |
| `noaa-enc-sf-bay.geojson` | NOAA ENC Direct to GIS, `encdirect/enc_harbour`, layers `Depth_Area` and `Restricted_Area` | public domain (17 U.S.C. 105) | 2026-12-08 |

## The venue

Central San Francisco Bay, around Alcatraz Island and Treasure Island. The OpenStreetMap box is
`-122.432,37.818,-122.414,37.833`, taken from
`https://api.openstreetmap.org/api/0.6/map?bbox=-122.432,37.818,-122.414,37.833`, with the
`retrieved_at` comment added above the `<osm>` element because the API's XML carries no date.

The NOAA box is `-122.48,37.82,-122.42,37.86`, queried as:

```text
227/query   (Depth_Area)      where=DRVAL1 < 5
197/query   (Restricted_Area) where=1=1
            outFields=OBJL,DRVAL1,DRVAL2,DSNM,CATREA,OBJNAM,INFORM
            geometryType=esriGeometryEnvelope, inSR=4326, outSR=4326, f=geojson
```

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

## What is deliberately not here

- **Areas with a hole or a second part.** The check tests one ring per polygon, so a depth area with
  islands cut out of it, or a restricted area drawn as a hatch over the whole bay, is not recorded:
  testing its outer ring would call water inside the hole blocked. The recording keeps single-ring
  polygons only, and `app/chart_data.py` refuses a multi-ring feature by name if one appears.
- **Point seamarks.** A rock charted as a point has no area to test, and a made-up radius would be
  a hazard the chart never stated.
- **Anything outside the two boxes.** This is one venue, not a chart pack.
