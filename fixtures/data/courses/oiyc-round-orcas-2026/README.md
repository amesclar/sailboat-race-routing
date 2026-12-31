# 2026 OIYC Round Orcas — clockwise, counter-clockwise and the two shortened courses

Four GPX files for the 2026 Round Orcas of Orcas Island Yacht Club, a race around Orcas Island on
Saturday, 20 June 2026, built from the Sailing Instructions the owner attached to SCRUM-1375 on
2026-12-26: `Round Orcas – Sailing Instructions 2026.mhtml` (saved from
https://oiyc.org/Sailing/race_book/RoundOrcas/2026/2026-RoundOrcas-SI.html), sha256
`cb95269f928fad71e90f58b85918aefe640a7baef1a56e91d76658a2ecd3dafb`. Each file holds only the marks
the SI names. It is planning data, not an organiser's published document and not a race-day
deployment. The SI's introduction still says 21 June 2025 and its rules ask for a 2025 PHRF
certificate; the title and date line give the 2026 race, and both are recorded as printed.

## What the SI says

Quoted from the Sailing Instructions:

> 4.1. The course is a circumnavigation of Orcas Island. The course direction will be selected by
> and communicated to competitors as described in the Notice of Race.
>
> 4.2. The start will be off the Orcas ferry landing as described in the THE START section.
>
> 4.3 If the counterclockwise (CCW) course is selected then competitors will leave Orcas Island to
> port.
>
> 4.3.1 If the shortened course is announced - before the start by the race committee - then round
> South Pee Pod Rock to port and return to West Sound to finish. The distance for scoring will use
> 19.5 NM.
>
> 4.4. If the clockwise (CW) course is selected then competitors will leave the Orcas Island to
> starboard.
>
> 4.4.1 If the shortened course is announced - before the start by the race committee - then round
> Flat Top Island to port and return to West Sound to finish. The distance for scoring will be
> 15.1 NM.
>
> 4.5. The finish will be in West Sound as described in THE FINISH section.
>
> 6.3. The start is between an orange flag on the only small dock just west of the County Dock, and
> the flagpole on Shaw Island at approximately 48° 35.169' N / 122° 56.549' W.
>
> 7.1. The finishing line will be in West Sound between the end of the OIYC dock and a buoy south
> of the dock. When finishing, leave the mark to port and OIYC dock to starboard.
>
> 10.2. The race will be scored on time distance with a total distance of 31.5nm for the CCW course
> and 34nm for the CW course. If the shortened course option is called then the CCW distance is
> 19.5 NM and the CW course is 15.1 NM.

## The files

| File | Course | Marks | Rounding notes | Straight chords | SI distance |
| --- | --- | --- | --- | --- | --- |
| `round-orcas-2026-cw.gpx` | Full, clockwise | 3 | 1 starboard | 11.9 nm | 34 nm |
| `round-orcas-2026-ccw.gpx` | Full, counter-clockwise | 3 | 1 port | 11.9 nm | 31.5 nm |
| `round-orcas-2026-short-ccw.gpx` | Shortened CCW | 3 | 1 port | 15.7 nm | 19.5 nm |
| `round-orcas-2026-short-cw.gpx` | Shortened CW | 3 | 1 port | 11.4 nm | 15.1 nm |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the
figure time-on-distance scoring uses. The full course chords are short because one island mark
cannot trace the shoreline of Orcas Island: the sailed line goes right round it.

**The two full files hold the same marks.** Clockwise keeps Orcas Island to starboard and
counter-clockwise keeps it to port, as 4.3 and 4.4 state; only the note and the file name differ.

## Rounding sides

Orcas Island says "leave Orcas Island to starboard" in the CW file and "leave Orcas Island to
port" in the CCW file. The short courses say "leave ... to port" on South Peapod Rock (the SI's
"South Pee Pod Rock") and Flat Top Island. The import reads each side into the mark's constraint
(SCRUM-895). The start and finish marks carry no rounding side: 7.1's finish instruction leaves the
mark to port and the OIYC dock to starboard, so the note says what the line is and leaves the sides
in this README rather than naming both sides in one note.

## Where the positions come from

The SI prints the Shaw Island flagpole's position and no other. The start mark is the midpoint
between that flagpole and the Orcas County Dock flag at the ferry landing; the finish mark is the
OSM pier at the OIYC shore in West Sound, because the SI's buoy south of the dock is not charted.
An island is at its OpenStreetMap point.

| Mark | Latitude | Longitude | Source |
| --- | --- | --- | --- |
| Start - off Orcas ferry landing | 48.591851 | -122.943143 | midpoint of Shaw Island flagpole, SI 48°35.169′ N, 122°56.549′ W (48.586150, -122.942483), and Orcas Island Ferry Terminal, OSM 48.5975522, -122.9438023 |
| Orcas Island | 48.651558 | -122.817934 | OpenStreetMap place point 48.6515579, -122.8179336 |
| South Peapod Rock | 48.633727 | -122.759037 | OpenStreetMap way 15548026 (South Peapod islet) center 48.633727, -122.759037 |
| Flat Top Island | 48.647069 | -123.082688 | OpenStreetMap relation 13320966 (Flattop Island) center 48.6470688, -123.0826876 |
| Finish - West Sound, OIYC dock | 48.631444 | -122.960550 | OpenStreetMap pier way 362282131 center 48.6314438, -122.9605496 |

The island marks sit on the island: they are rounding places, rounded on the side the note names,
the same way the Round the County and BYC files hold island marks. A mark is a place, not a buoy:
the committee boat, dock flags and the buoy south of the OIYC dock move or are not charted.

## Load one, and plan it

```sh
./dev data list                                # every set
./dev data load round-orcas-2026-cw            # prints the full path to choose
./dev data load round-orcas-2026-ccw
./dev data load round-orcas-2026-short-ccw
./dev data load round-orcas-2026-short-cw
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 3 and 1 for every
file.

The shipped San Juan Islands depth chart covers every mark of all four courses. The recorded
conditions are for the San Juan Islands in November 2026, so a plan on 20 June 2026 asks the
forecast service for that date and needs the network.

## Check the files

```sh
cd fixtures/data/courses/oiyc-round-orcas-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
SIDE = re.compile(r"\bto\s+(port|starboard)\b|\b(port|starboard)\s+rounding\b", re.I)
FILES = {  # file: (marks, notes that keep a mark to port, notes that keep a mark to starboard)
    "round-orcas-2026-cw.gpx": (3, 0, 1),
    "round-orcas-2026-ccw.gpx": (3, 1, 0),
    "round-orcas-2026-short-ccw.gpx": (3, 1, 0),
    "round-orcas-2026-short-cw.gpx": (3, 1, 0),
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
    print(f"{name:30} {marks} marks, {port}P {starboard}S, {length:5.1f} nm of chords")

cw = load("round-orcas-2026-cw.gpx")
ccw = load("round-orcas-2026-ccw.gpx")
assert [p[:3] for p in cw] == [p[:3] for p in ccw], "the two full courses hold different marks"
assert "starboard" in cw[1][3] and "port" in ccw[1][3] and "starboard" not in ccw[1][3]
print("Round Orcas CW and CCW hold the same marks; only the Orcas Island side differs")
PY
```

## Licence

The SI was supplied by the owner for this planning use; the club does not publish it here and no
licence beyond that use is claimed. OpenStreetMap data is © OpenStreetMap contributors, ODbL.
