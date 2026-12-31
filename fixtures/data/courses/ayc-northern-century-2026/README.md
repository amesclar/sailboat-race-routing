# 2026 AYC Northern Century and Northern 50 — Fidalgo Bay to Point Roberts, Hein Bank and Alden Bank

Two GPX files for the 2026 Northern Century and Northern 50 of Anacortes Yacht Club, sailed 4–7
September 2026, built from `SailingInstructions2026NorthernCenturyandNorthern50.pdf` (12 pages) that
the owner attached to SCRUM-1375 on 2026-12-26, sha256
`15fd58c8b5cc9f749439705582517429021d60f22b68c01b63c5bae61d69d8ae`. Each file holds only the marks
the SI names. It is planning data, not an organiser's published document and not a race-day
deployment.

## What the SI says

Quoted from section 8, RACECOURSE:

> **NORTHERN CENTURY**
>
> The Northern Century course consists of a start line, two intermediate marks with specified
> rounding directions, and a finish line. It is left to the competitors to determine the best route
> between the start/finish lines and the specified marks of the course.
>
> Start: Shall be between the RC boat and a floating inflatable Marker buoy located in Fidalgo Bay
> east of Cap Sante. Skippers will be advised of the start line coordinates at the pre-race briefing.
>
> Mark #1: The Northern mark is Red #4 Buoy in the vicinity of Point Roberts, and it shall be taken
> to Port. Please document your rounding time when R4 is 180 degrees magnetic. This may be used as
> a short course finish.
>
> Mark #2: The Southern mark is the Green #1 Hein Bank Buoy, and it shall be taken to Port. Please
> document your rounding time when G1 is bearing 000 degrees magnetic. This may be used as a short
> course finish.
>
> Finish Line: Shall be a virtual line located due West of the Burrows Island lighthouse at the
> coordinates of 48.28.680 N 122.42.821 W in the vicinity of Burrows Bay and the Skyline Marina in
> Anacortes. Record your finish time when you pass within 1.0 NM of the Burrows Island Lighthouse
> bearing 090 degrees magnetic.
>
> **THE NORTHERN 50**
>
> The 50 Mile racecourse consists of a start line, one intermediate mark with specified rounding
> direction, and a finish line. It is left to the competitors to determine the best route between
> the start/finish lines and the specified mark of the course.
>
> Start: Shall be between the RC boat and a floating inflatable Marker buoy located in Fidalgo Bay
> east of Cap Sante. Skippers will be advised of the start line coordinates at the pre-race briefing.
>
> Mark #1: The Northern mark will be Alden Bank Lighted Gong Buoy “A” and it shall be taken to port.
> This mark is the North end of Alden Bank.
>
> Finish Line: Shall be a virtual mark located due West of the Burrows Island lighthouse at the
> coordinates of 48.28.680 N 122.42.821 W in the vicinity of Burrows Bay and the Skyline Marina in
> Anacortes. Record your finish time when you pass within 1.0 NM of the Burrows Island Light
> bearing 090 degrees magnetic.

Section 13 gives the scored lengths: 99.5 nautical miles for the full Northern Century, 49.6 miles
for the Northern 50, 72.8 NM to Hein Bank (Mark #2) and 33.8 NM to Point Roberts (Mark #1), and
25.4 NM to Alden Bank north (Northern 50 Mark #1).

## The files

| File | Race | Marks | Rounding notes | Straight chords | SI scored distance |
| --- | --- | --- | --- | --- | --- |
| `northern-century-2026.gpx` | Northern Century | 4 | 2 port | 80.5 nm | 99.5 nm |
| `northern-50-2026.gpx` | Northern 50 | 3 | 1 port | 45.4 nm | 49.6 nm |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the
figure time-on-distance scoring uses. The gap on the Northern Century is wide because the course is
a long loop out to Point Roberts, across to Hein Bank and back to Burrows Bay.

## Rounding sides

Each rounding mark says "keep to port", as the SI prints "to Port" on the Northern Century marks
and "to port" on the Northern 50 mark. The import reads the side into the mark's constraint
(SCRUM-895). The start and finish carry no rounding side: their notes say what the line is and
what time to log. The rounding-time instructions (R4 bearing 180° M, G1 bearing 000° M) sit in the
rounding marks' notes as prose.

## Where the positions come from

The SI prints a coordinate only for the finish line. A charted aid is at its USCG Light List
position (13th District, geojson retrieved 2026-12-25, LLNR in the table). The start has no printed
coordinate: the file uses Fidalgo Bay Shoal Buoy 2, a charted buoy in Fidalgo Bay east of Cap
Sante, as the reference point for the line.

| Mark | Latitude | Longitude | Source |
| --- | --- | --- | --- |
| Start - Fidalgo Bay east of Cap Sante | 48.510070 | -122.585350 | Fidalgo Bay Shoal Buoy 2, LLNR 19040; the SI gives start coordinates at the briefing only |
| Northern Mark - Point Roberts R4 | 48.951580 | -122.987100 | Point Roberts Lighted Bell Buoy 4, LLNR 19945 |
| Southern Mark - Hein Bank G1 | 48.367070 | -123.036450 | Hein Bank Lighted Buoy 1, LLNR 16362 |
| Northern Mark - Alden Bank A | 48.839830 | -122.870480 | Alden Bank Junction Lighted Gong Buoy A, LLNR 19910 |
| Finish - West of Burrows Island Light | 48.478000 | -122.713683 | SI coordinate 48°28.680′ N, 122°42.821′ W; Burrows Island Light is at 48.477940, -122.713790, about 8 m away |

A mark is a place, not a buoy: the buoys move on their moorings, and the race committee boat and
inflatable mark move on the day.

## Load one, and plan it

```sh
./dev data list                                # every set
./dev data load northern-century-2026          # prints the full path to choose
./dev data load northern-50-2026
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 4 and 2 for the
Northern Century, 3 and 1 for the Northern 50.

The shipped San Juan Islands depth chart covers the Northern 50 and all of the Northern Century
except Point Roberts R4, which lies north of the chart's edge at 48.8748 N; the Northern Century set
names no `depth_chart` for that reason. The recorded conditions are for the San Juan Islands in
November 2026, so a plan on a 2026 race date asks the forecast service for that date and needs the
network.

## Check the files

```sh
cd fixtures/data/courses/ayc-northern-century-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
SIDE = re.compile(r"\bto\s+(port|starboard)\b|\b(port|starboard)\s+rounding\b", re.I)
FILES = {  # file: (marks, notes that keep a mark to port, notes that keep a mark to starboard)
    "northern-century-2026.gpx": (4, 2, 0),
    "northern-50-2026.gpx": (3, 1, 0),
}


def load(name):
    route = ET.parse(name).getroot().findall(".//g:rtept", NS)
    assert route, f"{name}: no route"
    return [(pt.findtext("g:name", "", NS), float(pt.get("lat")), float(pt.get("lon")),
             pt.findtext("g:cmt", "", NS)) for pt in route]


def nm(a, b):
    r = 3440.065
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[2], b[1], b[2]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


for name, (marks, port, starboard) in FILES.items():
    points = load(name)
    sides = [set(m.group(1) or m.group(2) for m in SIDE.finditer(point[3])) for point in points]
    assert len(points) == marks, f"{name}: {len(points)} marks, expected {marks}"
    assert sum(1 for s in sides if s == {"port"}) == port, f"{name}: port count"
    assert sum(1 for s in sides if s == {"starboard"}) == starboard, f"{name}: starboard count"
    assert all(len(s) <= 1 for s in sides), f"{name}: a note names both sides"
    assert all(len(point[0]) <= 120 for point in points), f"{name}: a name is over 120 characters"
    assert all(len(point[3]) <= 200 for point in points), f"{name}: a note is over 200 characters"
    assert points[0][0].startswith("Start") and points[-1][0].startswith("Finish")
    length = sum(nm(points[i], points[i + 1]) for i in range(len(points) - 1))
    print(f"{name:28} {marks} marks, {port}P {starboard}S, {length:5.1f} nm of chords")

finish = load("northern-century-2026.gpx")[-1]
assert abs(finish[1] - (48 + 28.680 / 60)) < 1e-5 and abs(finish[2] - -(122 + 42.821 / 60)) < 1e-5
print("the finish is on the SI coordinate 48 28.680 N, 122 42.821 W")
PY
```

## Licence

The SI was supplied by the owner for this planning use; the club does not publish it here and no
licence beyond that use is claimed. Charted aid positions are from the US Coast Guard Light List
(public domain).
