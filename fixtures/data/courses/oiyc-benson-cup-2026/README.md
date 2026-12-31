# 2026 OIYC Benson Cup — round Waldron Island, clockwise, counter-clockwise and short

Three GPX files for the 2026 Benson Cup of Orcas Island Yacht Club, a race around Waldron Island on
Saturday, 3 October 2026, built from the Notice of Race and Sailing Instructions the owner attached
to SCRUM-1375 on 2026-12-26: `Benson Cup 2026 - Notice of Race and Sailing Instructions.mhtml`
(saved from https://oiyc.org/Sailing/race_book/BensonCup/2026_Benson_Cup_NOR_and_SIs.html), sha256
`bf10948c28a4e2bec9e505e51b4ca07231975ecd76e48a14d85c9cb49f419251`. Each file holds only the marks
the SI names. It is planning data, not an organiser's published document and not a race-day
deployment.

## What the SI says

Quoted from the NOR and SIs:

> 5.1 The start will be off the northeast corner of Jones Island in Spring Passage, between the
> permanent marker at 48° 37.217' N / 123° 02.562' W and the orange flag on the committee boat. [...]
> The starting direction will be from south to north.
>
> 5.3 The course is around Waldron Island, in either direction.
>
> 5.4 The finish will be at the same location as the start. The finishing direction will be from
> north to south.
>
> 5.5 The full course will be scored using the time-on-distance formula, with a course distance of
> 15 nautical miles. If the alternate short course (see 13.2) is used, scoring will instead be done
> using time-on-time (see 13.3).
>
> 13.1 In the event that the wind looks to be too light to make it all the way around Waldron
> Island, an alternate short course may be used. The course will use the same starting line as
> previously described. START, then leave Flat Top Island to PORT and then leave Jones Island to
> PORT. FINISH by crossing the same line as the start of the race while sailing NORTH, leaving the
> permanent marker at 48° 37.217' N / 123° 02.562' W to PORT and the committee boat to STARBOARD.

## The files

| File | Course | Marks | Rounding notes | Straight chords | SI distance |
| --- | --- | --- | --- | --- | --- |
| `benson-cup-2026-cw.gpx` | Around Waldron, clockwise | 3 | 1 starboard | 9.5 nm | 15 nm |
| `benson-cup-2026-ccw.gpx` | Around Waldron, counter-clockwise | 3 | 1 port | 9.5 nm | 15 nm |
| `benson-cup-2026-short.gpx` | Alternate short course | 4 | 2 port | 4.9 nm | time-on-time, no distance printed |

**The two numbers are different things.** The straight chords are the length of the lines between
these reference marks, which is what the planner draws before it routes. The SI distance is the
figure time-on-distance scoring uses. The chord is short because one island mark cannot trace the
shoreline: the sailed line goes round Waldron.

**Two full files for one race.** The SI allows either direction and publishes no side, so the file
names the side in each direction's note: clockwise keeps Waldron Island to starboard, and
counter-clockwise keeps it to port. The two files hold the same marks and positions; only the note
on Waldron Island differs, like the two Round Lummi files.

**The short course does not round Waldron.** It leaves Flat Top Island to port, then Jones Island
to port, and finishes by crossing the start line while sailing north. The SI's 13.1 says "sailing
NORTH" while 5.4 says the finishing direction is north to south; the short file follows 13.1 as
printed and the full files follow 5.4.

## Rounding sides

Waldron Island says "keep to starboard" in the clockwise file and "keep to port" in the
counter-clockwise file. Flat Top Island and Jones Island say "leave ... to port", as 13.1 prints
"to PORT". The import reads each side into the mark's constraint (SCRUM-895). The start and finish
marks carry no rounding side: the SI's finish instruction leaves the permanent marker to port and
the committee boat to starboard, so the note says what the line is and leaves the sides in this
README rather than naming both sides in one note.

## Where the positions come from

The SI prints the permanent marker's position. An island is at its OpenStreetMap point.

| Mark | Latitude | Longitude | Source |
| --- | --- | --- | --- |
| Start / Finish - Spring Passage, Jones Island NE | 48.620283 | -123.042700 | SI permanent marker at 48°37.217′ N, 123°02.562′ W |
| Waldron Island | 48.699154 | -123.039858 | OpenStreetMap place point 48.6991535, -123.0398579 |
| Flat Top Island | 48.647069 | -123.082688 | OpenStreetMap relation 13320966 (Flattop Island) center 48.6470688, -123.0826876 |
| Jones Island | 48.615936 | -123.045898 | OpenStreetMap place point 48.6159358, -123.0458980 |

The island marks sit on the island: they are rounding places, rounded on the side the note names,
the same way the Round the County and BYC files hold island marks. A mark is a place, not a buoy:
the committee boat and its orange flag move on the day.

## Load one, and plan it

```sh
./dev data list                              # every set
./dev data load benson-cup-2026-cw           # prints the full path to choose
./dev data load benson-cup-2026-ccw
./dev data load benson-cup-2026-short
```

Then, on the run page, press **Upload GPX**, then **Marks for course**, choose the path the command printed, and answer
**Replace them with the file** when the chart already holds marks. A course read from the route says
how many marks it read and how many took their rounding side from their note: 3 and 1 for each full
course, 4 and 2 for the short.

The shipped San Juan Islands depth chart covers every mark of all three courses. The recorded
conditions are for the San Juan Islands in November 2026, so a plan on 3 October 2026 asks the
forecast service for that date and needs the network.

## Check the files

```sh
cd fixtures/data/courses/oiyc-benson-cup-2026 && python3 - <<'PY'
import math
import re
import xml.etree.ElementTree as ET

NS = {"g": "http://www.topografix.com/GPX/1/1"}
SIDE = re.compile(r"\bto\s+(port|starboard)\b|\b(port|starboard)\s+rounding\b", re.I)
FILES = {  # file: (marks, notes that keep a mark to port, notes that keep a mark to starboard)
    "benson-cup-2026-cw.gpx": (3, 0, 1),
    "benson-cup-2026-ccw.gpx": (3, 1, 0),
    "benson-cup-2026-short.gpx": (4, 2, 0),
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

cw, ccw = load("benson-cup-2026-cw.gpx"), load("benson-cup-2026-ccw.gpx")
assert [p[:3] for p in cw] == [p[:3] for p in ccw], "the two full courses hold different marks"
assert "starboard" in cw[1][3] and "port" in ccw[1][3] and "starboard" not in ccw[1][3]
print("Benson Cup CW and CCW hold the same marks; only the Waldron Island side differs")
PY
```

## Licence

The NOR and SI were supplied by the owner for this planning use; the club does not publish them
here and no licence beyond that use is claimed. OpenStreetMap data is © OpenStreetMap contributors,
ODbL.
