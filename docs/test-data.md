# Test data

The files a manual round or an automated test loads into a stack, in one folder, with one command
that lists them, checks them and loads them (SCRUM-1073).

## What a set is

A set is one thing a test needs: the conditions for a weekend, a course, a plan, a boat. Each set is
a file or a folder in the repository, plus one entry in `fixtures/data/manifest.json`:

```json
{
 "id": "san-juan-conditions-2026-11-07",
 "kind": "conditions",
 "water": "San Juan Islands",
 "day": "2026-11-07",
 "files": ["fixtures/weather/readings/2026-11-07-san-juan/wind-hrrr.json"],
 "depth_chart": "apps/api/app/data/depth/noaa-enc-san-juan-islands-depth.geojson.gz",
 "tickets": ["SCRUM-1074"],
 "proves": "The stack answers the weekend with no network, over water that has a depth chart."
}
```

`kind` is one of `conditions`, `course`, `plan`, `boat` or `document`. `tickets` names the ticket
that added the set, and `proves` says what a tester sees if the set is right.

## The command

```
./dev data list              # every set, its kind and its ticket
./dev data check             # fail if a listed file is missing, or a data file is unlisted
./dev data paths <id>        # the files a set is made of
./dev data load <id>         # load it into the running stack, or stop if it is already there
```

`load` stops when the set is already on the stack. A plan is looked up by its name on the leg it
names, and a second run exits non-zero without posting anything, so a reload cannot overwrite a plan
a tester was reading. `check` runs in `./dev verify`: a missing file fails the gates, and a file in
the folder that the manifest does not name fails them too.

A course is the one kind that is not posted. The page parses a GPX in the browser and the file never
leaves it, so `load` prints the path to choose in **Import a GPX course**.

## What exists today

| Set | What it holds | Ticket |
| --- | --- | --- |
| `san-juan-conditions-2026-11-07` | Wind, current, tide and wave files for 7–8 November 2026 in the San Juan Islands, recorded with their sources and retrieval times; the water also has a depth chart | SCRUM-1074 |
| `san-juan-6-marks` | A GPX course of six marks over San Juan Islands water, on the shipped depth chart and inside the recorded weekend. The legs turn from south to west to north-west, so a plan on 7 November 2026 changes sail at a mark | SCRUM-1074, SCRUM-1025 |
| `rtc-2026-day-1-long` | The 2026 Round the County Saturday course, full: 12 marks, nine of them starboard roundings, the Iceberg Point short-course line and the finish off Mosquito Pass | SCRUM-1078 |
| `rtc-2026-day-1-short` | The Saturday course when the committee sets the short one: the long course's first eight marks, then a finish on the Iceberg Point line at 122 53.656 W. Nine marks, seven of them starboard | SCRUM-1078 |
| `rtc-2026-day-2-long` | The Sunday course, full: 14 marks, eleven of them starboard roundings, the Patos Lighthouse line and the finish at the Lydia Shoal buoy | SCRUM-1078 |
| `rtc-2026-day-2-short` | The Sunday short course: the long course's first six marks, then a finish on the Patos Lighthouse line at 122 58.280 W. Seven marks, five of them starboard | SCRUM-1078 |
| `round-whidbey-2026` | The Round Whidbey course of 30 May 2026 in the SI's own seven marks: round Whidbey Island counterclockwise, the four green buoys kept to port, the Scatchet Head halfway line and a finish on latitude 48 15.44 N. No mark sits in a cell the 1 km land grid calls shore | SCRUM-1079 |
| `round-whidbey-2026-sprint` | The shortened course SI 10 scores at 36 nm: the same first four marks, ending on the 122 26.00 W line where SI 7 logs the Whidbey Sprint time. Five marks, three of them roundings | SCRUM-1079 |
| `round-whidbey-2026-along-whidbey` | The alternate Along Whidbey course: three marks from the water off Hoypus Point, down the east side of Whidbey Island, round Gedney Island with no rounding side, to the same finish west of R-2 | SCRUM-1079 |

To use the course: start the stack with `./dev up --recorded`, press **Import a GPX course** on the run
page, choose `fixtures/data/courses/san-juan-6-marks.gpx`, add a J/120 (it carries the one seeded polar),
start the plan on 7 November 2026 and plan.

The four Round the County courses are the same shape: `./dev data load rtc-2026-day-1-long` prints
the path, **Import a GPX course** takes it, and the plan runs on 7 November 2026 with
`./dev up --recorded`. Their
[README](../fixtures/data/courses/round-the-county-2026/README.md) quotes the SI excerpt they were built from, gives each file's marks and its scored distance, and
holds the check that each short course shares its long course's marks up to the line. Score with the SI's distance,
not with the length of the chords the file draws (SCRUM-1078).

The Round Whidbey courses are the third shape: three sets, `round-whidbey-2026`,
`round-whidbey-2026-sprint` and `round-whidbey-2026-along-whidbey`, on the recorded Admiralty Inlet
depth chart instead of the San Juans. Each holds only the marks its document names, with no bends. Their
[README](../fixtures/data/courses/round-whidbey-2026/README.md) quotes the SI and the NOR, names the
crew's own export the positions come from and the marks moved off the shore, and holds the check on
their marks and on the 1 km land grid (SCRUM-1079).

The recordings live in `fixtures/weather/`, and their own manifest stays there because
`RecordedSource` reads it. The depth charts live in `apps/api/app/data/depth/`.

## Adding a case

1. Put the file in `fixtures/data/<kind>/`.
2. Add one entry to the manifest, with its id, files, tickets and `proves` line.
3. Run `./dev data check`.
4. Name the set in the step that needs it in [manual-checks.md](manual-checks.md).
5. Attach a copy to the ticket when a tester has to download it from the tracker. The copy in this
   repository is the live one; the attachment is a snapshot, and the step says which set it is.

Every new test case adds its data beside it. A case that needs state built by hand is the one that
goes wrong in a round.
