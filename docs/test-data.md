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
 "label": "San Juan Islands, 7–8 November 2026, recorded",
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

`label` is the words a tester reads to find the set: a course row's `Imported from <file name>`, a
plan's own name under **Saved plans**, or the file a boat set brings. A course set's id is its GPX
file's name without the extension, and its label is `Imported from <file name>`, so the id a command
takes and the row on the screen read the same name; `./dev data check` fails when they part company
(SCRUM-1286). A plan's name starts with its set id, and `./dev data check` fails when the manifest's
label, the plan's name and the id part company (SCRUM-1087).

## The command

```
./dev data list              # every set: its id, kind, ticket and the label the app shows
./dev data check             # fail if a listed file is missing, or a data file is unlisted
./dev data paths <id>        # the files a set is made of
./dev data load <id>         # load it into the running stack, or stop if it is already there
./dev preflight              # check a round's keys: data, steps, command refs, overlap
```

`./dev preflight` checks that every set a key loads exists in the manifest, lists the key in its
`tickets` and matches the System setup label; see [manual-test-steps.md](manual-test-steps.md) for
the whole check.

`load` stops when the set is already on the stack. A plan is looked up by its name on the leg it
names, and a second run exits non-zero without posting anything, so a reload cannot overwrite a plan
a tester was reading. `check` runs in `./dev verify`: a missing file fails the gates, and a file in
the folder that the manifest does not name fails them too.

A course is the one kind that is not posted. The page parses a GPX in the browser and the file never
leaves it, so `load` prints only the full absolute path to choose in **Upload GPX**, then **Marks for course**. A polar
file set is named the same way: `load` prints its full absolute path to choose in **Import a polar**.

## What exists today

| Set | What it holds | Ticket |
| --- | --- | --- |
| `san-juan-conditions-2026-11-07` | Wind, current, tide and wave files for 7–8 November 2026 in the San Juan Islands, recorded with their sources and retrieval times; the water also has a depth chart | SCRUM-1074 |
| `deception-pass-current-conditions-2026-11-07` | Wind, wave, tide and Deception Pass current files for 7–8 November 2026, shared with the San Juan recording; PUG1701 peaks at 6.89 kn against the weak polar table's 1.00 kn | SCRUM-1415 |
| `deception-pass-current-course` | Three marks in Deception Pass: east from Start to the East mark, then west to Finish, clear of land and shallow water; one leg faces the current at any hour | SCRUM-1415 |
| `current-beats-boat-polar` | A valid polar table giving 1.00 kn through the water at 6, 10 and 14 kn of wind, so the recorded Deception Pass current is greater than the boat speed | SCRUM-1415 |
| `no-current-offshore-conditions-2026-11-07` | Wind, wave and tide files for 7–8 November 2026, shared with the San Juan recording, with no current file; the course `offshore-no-current-course` is more than 20 nm from every recorded current station and outside every depth box, so the no-current warning adds the water-depth sentence | SCRUM-1076, SCRUM-1371 |
| `offshore-no-current-course` | Two marks at 48.13 N, 123.44 W to 123.42 W in the Strait of Juan de Fuca, outside every depth box and more than 20 nm from every recorded current station, inside the recorded weekend; the Plan Setup press shows the future-tense no-current notice with the depth sentence | SCRUM-1076, SCRUM-1371 |
| `offshore-no-current-plan` | A saved plan on that course with no posted conditions, so the API reads the recorded weekend: zero drift on the leg and the plan-results warning with the depth sentence | SCRUM-1076, SCRUM-1371 |
| `san-juan-offshore` | A GPX course of four marks round Cattle Point at the south end of San Juan Island, on the shipped depth chart and inside the recorded weekend. Every mark is at least 18 m deep and every chord is clear of land and of water shallower than a J/120's draft needs, which `apps/api/tests/test_course_fixtures.py` holds against the two grids, so the route check names nothing blocking and the plan can be made from the page. The legs run south, east and north, so a plan on 7 November 2026 changes sail at two marks | SCRUM-1074, SCRUM-1025, SCRUM-1080, SCRUM-1085 |
| `san-juan-1025-plan` | A saved routed plan on that course, weather fetched from the recorded weekend of 7–8 November 2026, with a start at 19:00Z on 7 November 2026. The schedule changes sail at two marks, so the chart offers **Sail changes**, and each leg carries the line the router solved | SCRUM-1075, SCRUM-1025, SCRUM-1080 |
| `san-juan-6-marks` | A GPX course of six marks over San Juan Islands water, on the shipped depth chart and inside the recorded weekend. The legs turn from south to west to north-west, so a plan on 7 November 2026 changes sail at a mark | SCRUM-1074, SCRUM-1025 |
| `lawson-reef-2026` | The 2026 AYC Center Strait Series Lawson Reef Race: 4 marks from the Guemes Channel West Entrance, Lawson Reef RG Mark and R2 Bell Buoy kept to starboard, finish at the same line | SCRUM-1375 |
| `smith-island-2026` | The 2026 AYC Center Strait Series Doug Fryer Memorial Smith Island Race: 3 marks from Guemes Channel, Smith Island kept to port, finish at the same line | SCRUM-1375 |
| `davidson-rock-2026` | The 2026 AYC Center Strait Series Davidson Rock (Rum Race): 3 marks from Guemes Channel, Davidson Rock Light kept to port, finish at the same line | SCRUM-1375 |
| `northern-century-2026` | The 2026 AYC Northern Century: 4 marks from Fidalgo Bay to Point Roberts R4 and Hein Bank G1, both kept to port, finish west of Burrows Island Light; Point Roberts is north of the San Juan depth chart | SCRUM-1375 |
| `northern-50-2026` | The 2026 AYC Northern 50: 3 marks from Fidalgo Bay, Alden Bank Gong Buoy A kept to port, finish west of Burrows Island Light | SCRUM-1375 |
| `benson-cup-2026-cw` | The 2026 OIYC Benson Cup clockwise: 3 marks from Spring Passage off Jones Island, round Waldron Island kept to starboard, finish at the same line | SCRUM-1375 |
| `benson-cup-2026-ccw` | The Benson Cup counter-clockwise: the same marks with Waldron Island kept to port | SCRUM-1375 |
| `benson-cup-2026-short` | The Benson Cup alternate short course: 4 marks, Flat Top Island and Jones Island kept to port, finish crossing the start line sailing north | SCRUM-1375 |
| `round-orcas-2026-cw` | The 2026 OIYC Round Orcas clockwise: 3 marks from off the Orcas ferry landing, Orcas Island kept to starboard, finish in West Sound at the OIYC dock | SCRUM-1375 |
| `round-orcas-2026-ccw` | The Round Orcas counter-clockwise: the same marks with Orcas Island kept to port | SCRUM-1375 |
| `round-orcas-2026-short-ccw` | The shortened Round Orcas CCW course: 3 marks, South Peapod Rock kept to port, finish in West Sound | SCRUM-1375 |
| `round-orcas-2026-short-cw` | The shortened Round Orcas CW course: 3 marks, Flat Top Island kept to port, finish in West Sound | SCRUM-1375 |

| `small-clean-course` | Five marks north of Whidbey with every leg clear of land and of shallow water, so the route check passes | SCRUM-1076 |
| `small-land-crossing-course` | Five marks: leg 1 (Start to West mark) crosses water 5.4 m deep, shallower than a 2 m draft boat needs, and West mark to East mark crosses an island, so the plan marks two gaps and the route check names land | SCRUM-1076, SCRUM-1107 |
| `small-rounding-course` | Six marks in San Francisco Bay with a leg across Alcatraz and a shoal, and the SF Bay depth chart covers it; the plan stops on water current because no station is within 20 nm (SCRUM-1368) | SCRUM-1076 |
| `sample-gpx-course` | Five marks over San Juan Islands water with comments that show each note rule: a plain comment, leave to port, keep to starboard, and one naming both sides; the file behind **Download sample GPX** | SCRUM-1201 |
| `2026-RTC-NOR-SI-course-day1` | The 2026 Round the County day 1 course, twelve marks, nine of them stating a rounding side | SCRUM-1076 |
| `day-1-long` | The 2026 Round the County Saturday course, full: 12 marks, nine of them starboard roundings, the Iceberg Point short-course line and the finish off Mosquito Pass | SCRUM-1078 |
| `day-1-short` | The Saturday course when the committee sets the short one: the long course's first eight marks, then a finish on the Iceberg Point line at 122 53.656 W. Nine marks, seven of them starboard | SCRUM-1078 |
| `day-2-long` | The Sunday course, full: 14 marks, eleven of them starboard roundings, the Patos Lighthouse line and the finish at the Lydia Shoal buoy | SCRUM-1078 |
| `day-2-short` | The Sunday short course: the long course's first six marks, then a finish on the Patos Lighthouse line at 122 58.280 W. Seven marks, five of them starboard | SCRUM-1078 |
| `vendovi-island-2026-short` | The 2026 BYC Vendovi Island Race, short course: 4 marks in the SI's order, two port roundings, the halfway note on Eliza Rocks Junction Light, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `vendovi-island-2026-long` | The Vendovi Island long course: 4 marks, two port roundings, the halfway note on Vendovi Island Light 2, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `governors-point-2026-short` | The 2026 BYC Governor's Point Race, short course: 4 marks, two port roundings, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `governors-point-2026-long` | The Governor's Point long course: 4 marks, two port roundings, start and finish at the GP Outfall buoy; the SI's star on Chuckanut Island has no printed halfway note | SCRUM-1359 |
| `point-roberts-2026-short` | The 2026 BYC Point Roberts Race, short course: 5 marks, two starboard and one port rounding, the halfway note on Village Point Light 18, and a finish at the last rounding mark, Point Roberts Buoy #4 | SCRUM-1359 |
| `point-roberts-2026-long` | The Point Roberts long course: 7 marks, two starboard roundings on the way north, three port roundings on the return, the halfway note on Point Roberts Buoy #4, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `marmetta-cup-2026` | The 2026 BYC Marmetta Cup Pursuit course: 3 marks, Padilla Bay Lighted Bell Buoy 4 kept to port, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `round-lummi-2026-cw` | The 2026 BYC Round Lummi clockwise course: 4 marks, Lummi Island kept to starboard, the halfway note on Village Point Light 18, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `round-lummi-2026-ccw` | The Round Lummi counter-clockwise course: the same marks as the CW file, with Lummi Island kept to port | SCRUM-1359 |
| `jack-island-2026-short` | The 2026 BYC Jack Island Race, short course as the SI prints it: 6 marks and four port roundings around Viti Rocks and Vendovi Island, with start and finish at the GP Outfall buoy | SCRUM-1359 |
| `jack-island-2026-long` | The Jack Island long course: 5 marks, three port roundings on Viti Rocks Light, Jack Island and Padilla Bay Lighted Bell Buoy 4, the halfway note on the buoy, start and finish at the GP Outfall buoy | SCRUM-1359 |
| `round-whidbey-2026` | The 2026 Round Whidbey 65 nm course from the SI: seven marks, the four green buoys kept to port, from the committee boat off West Beach to the entrance of Oak Harbor | SCRUM-1079 |
| `round-whidbey-2026-sprint` | The sprint course the same SI sets: five marks, the same buoys to port, over a shorter run | SCRUM-1079 |
| `round-whidbey-2026-along-whidbey` | The alternate course, "along Whidbey", for a day the committee will not send the fleet out Deception Pass: three marks down the east side | SCRUM-1079 |
| `polar-sample` | The table the pseudonym importer accepts, for a section about a polar upload | SCRUM-1076 |
| `polar-sample-broken` | A table the importer must refuse, with the reason it gives | SCRUM-1076 |

The four courses and the two polar files already existed as the import's own fixtures, under
`apps/web/src/fixtures/gpx` and `apps/api/app/data/polar`. The manifest points at them rather than
copying them, so there is still one copy of each.

To use the course: start the stack with `./dev up --recorded`, run `./dev data load san-juan-offshore`
to print only the full path to its GPX file, press **Upload GPX**, then **Marks for course** on the run page, choose that path,
add a J/120 (it carries the one seeded polar), start the plan on 7 November 2026 and plan.

To use the plan instead, start the stack with `./dev up --recorded` (the plan fetches the recorded weekend), then `./dev data load san-juan-1025-plan` makes the course and
the saved plan on the running stack, and prints the label to open under **Saved plans**,
`san-juan-1025-plan — a sail change at a mark`. Run it twice and the second run stops, because the
plan is already there.

The page shows one leg — the first leg of the first event — so the plan is saved on that leg. A plan on
any other leg never appears in the list, which reads as a load that failed (SCRUM-1075). A store with no
event gets the set's own event made for it, and then that is the leg.

The recordings live in `fixtures/weather/`, and their own manifest stays there because
`RecordedSource` reads it. The depth charts live in `apps/api/app/data/depth/`.

The Bellingham Bay to Point Roberts depth box (SCRUM-1369) covers every mark of the 11 BYC course
sets, and the Admiralty Inlet and Puget Sound box covers every mark of the three Round Whidbey sets;
the manifest's `depth_chart` names the recording for each. Every mark of these 14 courses is within
20 nm of a recorded CO-OPS harmonic current station, the worst 7.1 nm at Point Roberts Buoy #4.

The `offshore-no-current-course` set is the counter-example from SCRUM-1371: its two marks lie
outside every depth box and more than 20 nm from every recorded current station, so the
`offshore-no-current-plan` saved plan shows the zero-drift warning with the water-depth sentence.

## Adding a case

1. Put the file in `fixtures/data/<kind>/`.
2. Add one entry to the manifest, with its id, files, tickets and `proves` line.
3. Run `./dev data check`.
4. Name the set in the step that needs it in [manual-checks.md](manual-checks.md).
5. Attach a copy to the ticket when a tester has to download it from the tracker. The copy in this
   repository is the live one; the attachment is a snapshot, and the step says which set it is.

Every new test case adds its data beside it. A case that needs state built by hand is the one that
goes wrong in a round. That is a rule now (SCRUM-1077): a ticket that adds or changes a screen, a plan,
a course or a step either adds its set here or names the set that already gives the state, and the same
set serves the automated test. The rule is in `AGENTS.md`, under quality gates, and the check that holds
it runs in `./dev verify`.

No manual step names data that no manifest set serves (SCRUM-1372). Each step names its data set, or
the dev ticket that writes the step adds the set in the same change. A step that loads data names a set
id in `fixtures/data/manifest.json`; the docs test fails on an unknown id.
