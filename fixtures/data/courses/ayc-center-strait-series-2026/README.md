# 2026 AYC Center Strait Series — Lawson Reef, Smith Island and Davidson Rock

Three GPX files for the 2026 Center Strait Series of Anacortes Yacht Club, built from the sailing
instructions the owner attached to SCRUM-1375 on 2026-12-26: `2026CenterStraitsSIs.pdf`, three pages
of the AYC Race Packet 2026 (pages 17–19), sha256
`3d80ede8564338b40ccd5e9898db96d1d1cf1cd70597f13833da1483136ae318`. Each file holds only the marks
the SI names. It is planning data, not an organiser's published document and not a race-day
deployment.

## What the SI says

Quoted from the AYC Race Packet 2026:

> **SAILING INSTRUCTIONS FOR THE CENTER STRAIT SERIES**
>
> **Race #1 — Lawson Reef Race March 28th – 09:30am GPS time**
>
> Start: Guemes Channel West Entrance between G3 & R4.
> Course: Lawson Reef RG Mark to Starboard, R2 Bell Bouy to Starboard
> Finish: Guemes Channel West Entrance between G3 & R4. Take your GPS Finish time!
> Distance: 20.6nm. Short Course Distance: 8.9nm.
> Short Course: Lawson Reef RG Mark to Starboard, magnetic compass bearing 000′
> Skippers take your time at Lawson Reef RG Mark, in case race is shortened due to light air.
>
> **Race #2 — Doug Fryer Memorial — SMITH ISLAND RACE April 11th – 09:30am GPS time**
>
> Start: Guemes Channel West Entrance between G3 & R4.
> Course: Smith Island to Port
> Finish: Guemes Channel West Entrance between G3 & R4. Take your GPS Finish time!
> Distance: 29nm. Short Course Distance: 14.5nm.
> Short Course: Smith Island S.W. point bears magnetic compass 000′
> Skippers take your time at Smith Island S.W. point in case race is shortened due to light air.
>
> **Race #3 — Davidson Rock (Rum Race) April 25th – 9:30 GPS time**
>
> Start: Guemes Channel West Entrance between G3 & R4.
> Course: Davidson Rock Light to Port
> Finish: Guemes Channel West Entrance between G3 & R4. Take your GPS Finish time!
> Distance: 20.1nm. Short Course Distance: 9.5nm.
> Short Course: Davidson Rock Light magnetic compass bearing 000′
> Skippers take your time at Davidson Rock Light, in case the race is shortened due to light air.

## The files

| File | Race | Marks | Rounding notes | Straight chords | SI distance | SI short distance |
| --- | --- | --- | --- | --- | --- | --- |
| `lawson-reef-2026.gpx` | #1 Lawson Reef | 4 | 2 starboard | 18.0 nm | 20.6 nm | 8.9 nm |
| `smith-island-2026.gpx` | #2 Smith Island | 3 | 1 port | 28.4 nm | 29 nm | 14.5 nm |
| `davidson-rock-2026.gpx` | #3 Davidson Rock | 3 | 1 port | 18.0 nm | 20.1 nm | 9.5 nm |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the
figure the race is scored on.

**The short course adds no mark.** When the race is shortened, the boat records its time at the
rounding mark when it bears magnetic 000°, and the SI scores the short distance. So each file holds
the full course, and the short distance stays in the table.

## Rounding sides

The notes say "keep to starboard" on Lawson Reef RG Mark and R2 Bell Buoy, as the SI prints "to
Starboard", and "leave ... to port" on Smith Island and Davidson Rock Light, as the SI prints "to
Port". The import reads each side into the mark's constraint (SCRUM-895). The start and finish
marks carry no rounding side: they are the line to start and to log a GPS finish time, so their
notes say what to do and nothing about a side.

## Where the positions come from

The SI prints no coordinates. A buoy or light is at its charted USCG aid to navigation (13th
District Light List, geojson retrieved 2026-12-25, LLNR in the table). The start and finish line is
the midpoint between G3 and R4, which is the line the SI names. Smith Island has no aid in the
list for its SW point, so the mark sits on the OSM islet point; Smith Island Light (LLNR 16375) lies
about 0.5 nm east-south-east of it.

| Mark | Latitude | Longitude | Source |
| --- | --- | --- | --- |
| Start / Finish - Guemes Channel West Entrance | 48.520595 | -122.654730 | midpoint of Guemes Channel Lighted Buoy 3 (LLNR 18965, 48.521770, -122.656300) and Guemes Channel Lighted Buoy 4 (LLNR 18970, 48.519420, -122.653160) |
| Lawson Reef RG Mark | 48.400930 | -122.716050 | Lawson Reef Junction Lighted Bell Buoy A, LLNR 19320 (FL RGR LB) |
| R2 Bell Buoy | 48.411400 | -122.773280 | Lawson Reef Lighted Bell Buoy 2, LLNR 19330 (FL R LB) |
| Smith Island | 48.319340 | -122.841462 | OpenStreetMap islet point 48.3193396, -122.8414615; Smith Island Light, LLNR 16375, is at 48.320660, -122.830980 |
| Davidson Rock Light | 48.413290 | -122.812010 | Davidson Rock Light 1, LLNR 19325 (FX G LT) |

A mark is a place, not a buoy: the buoys move on their moorings, and the race committee boat and
pin move on the day.

## Load one, and plan it

```sh
./dev data list                                    # every set
./dev data load lawson-reef-2026                   # prints the full path to choose
./dev data load smith-island-2026
./dev data load davidson-rock-2026
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 4 and 2 for Lawson
Reef, 3 and 1 for Smith Island and for Davidson Rock.

The shipped San Juan Islands depth chart covers every mark of all three courses. The recorded
conditions are for the San Juan Islands in November 2026, so a plan on a 2026 race date asks the
forecast service for that date and needs the network.

## Check the files

```sh
cd fixtures/data/courses/ayc-center-strait-series-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
SIDE = re.compile(r"\bto\s+(port|starboard)\b|\b(port|starboard)\s+rounding\b", re.I)
FILES = {  # file: (marks, notes that keep a mark to port, notes that keep a mark to starboard)
    "lawson-reef-2026.gpx": (4, 0, 2),
    "smith-island-2026.gpx": (3, 1, 0),
    "davidson-rock-2026.gpx": (3, 1, 0),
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
PY
```

## Licence

The SI was supplied by the owner for this planning use; the club does not publish it here and no
licence beyond that use is claimed. Charted aid positions are from the US Coast Guard Light List
(public domain). OpenStreetMap data is © OpenStreetMap contributors, ODbL.
