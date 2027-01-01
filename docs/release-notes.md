# Release notes

One section per release, newest first (SCRUM-922). A section's version names an iteration, not a
single merge: the last merge of an iteration sets `VERSION` and writes that version's section here.
The tag a release makes is named from the section that matches `VERSION`.

## 0.2.8

Built from `develop` as `0.2.8-<sha>`. Not yet released.

## 0.2.7

Built from `testing/0.2.7` at `3b407ab` as `0.2.7-3b407ab`. Released 2026-12-31 on the testing branch as `v0.2.7-<sha>`.

This is a shortened increment. It ended early to take in the significant UX changes that came from the first
delivery of the redesigned Map, Plan Setup and Plan Results screens, and to keep one tested build per release.
The cut sets `VERSION` and changes no app code (SCRUM-1404). Of the round's 20 keys (SCRUM-1436), 4 ran:
SCRUM-1434 and SCRUM-1472 failed (their fixes are in 0.2.8), and SCRUM-1473 and SCRUM-1442 passed. The other
16 keys (SCRUM-1474, 1477, 1432, 1435, 1433, 1438, 1431, 1437, 1445, 1475, 1476, 1440, 1446, 1439, 1441 and
1443) move to the 0.2.8 round. Their code is in this build and was not checked by hand.

## Fixes

- **Course provenance (official/verified) is removed end to end** (SCRUM-1454): the API no longer
  stores or returns a course `kind` or plan/route `course_kind`, and no course is refused with 409
  for not being confirmed—every stored course can be planned, routed, validated and exported. The
  "not verified by the crew" warnings, the PDF confirmation lines and `(verified)`/`(official)`
  export/print wording are gone. Saved plans stop writing the fields and still open old documents
  without confirmation text. A startup migration drops `courses.kind` from existing SQLite stores.
  Fixtures, mockups, docs and tests updated.
- **Plan Setup course rows are compact and carry no Official/Verified label** (SCRUM-1455): each
  row shows one summary line (`4 marks · 9.4 nm · v1 · stored 2026-12-29`), then the source line
  or `Placed on the map`. Mark notes are one inline comma-separated list (`M01: start, M02: no
  rounding, …`), capped at two lines' worth with `+N` and **Show all** / **Show less**. The
  duplicate-course question uses the same neutral wording.
- **Off-sheet warning and Show all marks stay pinned beside Export and Print** (SCRUM-1463): the
  warning row moved from the scrolling schedule body into the pinned Plan Results action bar above
  the export and print buttons, with the same sentence and button label. The print view and printed
  sheet are unchanged.
- **Route check reads the plan's hour, and the time bar moves to the plan start** (SCRUM-1464):
  the Route check no longer reports `No data for: wind and current series.` from the map hour's
  chart readout when the plan's own hour has the series. It still names the series when the plan
  hour lacks them. When a plan opens (fresh, replanned or saved), the footer time bar rebases to
  the plan's start hour with the first step pressed. The depth-gap line and rows are unchanged.
- **Map screen layout follows the agreed mock-up** (SCRUM-1457, covering SCRUM-1121 and
  SCRUM-1183): the top bar reads **Route Planner** beside the app glyph; **Find a place** stays on
  the left; the map picker and the weather model picker sit centred with names only; **Plan Setup**
  is the clipboard icon and word (icon only at 520 px) and **Plan Results** keeps the sailboat and
  rising bars. **Weather overlay**, **Depth (CHS bathymetry shading)**, **Seamarks (OpenSeaMap)** and
  **Weather glyphs** moved from the bar and the old top-left chart box into **Settings → Map
  layers**, with Depth and Seamarks on by default and a two-sentence soundings note. The footer
  shows the shown model's facts (`Data as of … · Refresh info: every … h (next …)`) left of the
  version. The chart fits the marks and the plan's track with room for the top bar, footer, open
  Plan Results panel and the floating cards; readout, credit, zoom column and Replan bar stay on
  the visible map and the cards reflow at narrow widths.

- **Plan Results opens narrower and its resize grip is easier to grab** (SCRUM-1456): the default
  desktop width is `min(39rem, 50% of the window)` (624 px at 1440 px, 540 px at 1080 px); the
  minimum, maximum, narrow layout, close rule and saved widths are unchanged. The left-edge drag
  handle keeps a slim visible grip line inside a 16 px hit area on desktop and a larger touch
  target on coarse pointers, with drag, focus ring and arrow-key resize kept.
- **The Replan bar hides when no waypoint edits are pending** (SCRUM-1458): with a plan and no
  waypoint edits, no bar is shown; it appears with the pending count and an enabled Replan button
  once an edit is pending and stays disabled while replanning.
- **Plan the route shows a working status while the plan runs** (SCRUM-1232): the Plan Setup bar
  says `Planning the route…` as an announced status, keeps the button disabled, and clears on
  success or failure; the modal closes and the schedule opens only when the plan answer arrives.
- **Mark and waypoint dialogs open above the Plan Results drawer** (SCRUM-1467): the mark modal,
  waypoint dialog and course-change alert render at the top layer above the drawer, floating cards
  and time bar, so Delete and Cancel stay visible and clickable with the drawer open.
- **The waypoint dialog deletes a waypoint** (SCRUM-1468): **Delete `WPnn`** asks once with Keep
  and Yes, delete. Delete removes the waypoint from the plan draft and adds the change to the
  pending edits until Replan; the id stays reserved for the next user waypoint until that Replan,
  and after Replan the waypoint is gone from the chart, the Plan waypoints table and the exports.
- **A chart click adds a waypoint, not a mark** (SCRUM-1466): with a plan on screen, a click on
  the water or the track line adds one locked user waypoint with the next free `WPnn`, and the
  course marks do not change. A click on any marker (mark, waypoint, sail-change star, finding,
  glyph, boat) adds nothing. With no plan, a bare chart click adds no mark; marks come from GPX
  import, the course editor or **Convert to Mark**. The waypoint dialog has **Convert to Mark**
  with an i note; the point becomes the next course mark `Mnn` in course order, and the
  course-change alert asks before the plan is lost.
- **Sail changes are recorded at the leg they change on** (SCRUM-1460): a leg that starts on a new
  sail records the change once at its start, on the leg that uses it; the finish has no waypoint.
- **Mark and waypoint ids are readable at 100% zoom** (SCRUM-1461): mark and waypoint labels draw
  at `0.72rem` (the lock badge at `0.65rem`) and keep the circle, star, lock, pending and selected
  states. When a waypoint shares a position with a mark, or a sail-change star shares one with a
  tack or gybe circle, one symbol is offset with a leader line so neither hides the other; the
  coordinates and the mark and waypoint data do not change. The symbol key and docs are updated.
- **The plan always routes over the water** (SCRUM-1465): the Route along the water checkbox and
  the plan request's `route` flag are removed; a request with `route: false` has no effect, and
  Show inputs no longer lists a Route line. The chart shows the track, marks and waypoints on
  every leg, including legs between marks; a plan that arrives after the chart loaded draws its
  track and leg lines then, not only when it arrives before the style loads. Straight lines between marks appear only when the
  router cannot find a route; the plan and each such leg carry a warning that says so. When the
  last mark is the finish, the last leg runs to the finish line and the track ends 0.05 nm past the
  finish mark, at the point on the line that suits the last waypoint best; there is no finish
  waypoint. With no finish mark, the track ends at the finish mark. Docs and mockups are updated.
- **Marks are `Mnn` and plan waypoints are `WPnn`** (SCRUM-1462): course marks read `M01`..`Mnn`
  in course order in the schedule, chart, exports, print and route-check messages; plan waypoints
  keep `WPnn` in track order, and a user waypoint still takes the next free `WPnn`. Marks never use
  `WP` or `W`; the finish stays a mark. Saved plans from before this change open as stored.

Review: 2026-12-31 — not run: shortened increment; the deep review moves to the 0.2.8 cut

## 0.2.6

Built from `develop` as `0.2.6-<sha>`. Released 2026-12-27 on `master` as `v0.2.6-<sha>`.

This is the frozen build tested by the 0.2.6 manual round (SCRUM-1247), which the tester ran as
`0.2.5-411d01c`. The cut sets `VERSION` and changes no app code (SCRUM-1404). Of the round's 19
keys, 10 were checked by hand. Nine were not checked to the end: 4 failed, 1 could not be tested,
and 2 carry forward to 0.2.7 (SCRUM-1103 and SCRUM-1104). The keys not closed in the round are
SCRUM-1103, 1104, 1105, 1106, 1107, 1076, 1078, 1079 and 1111; their code is in this build and was
not checked by hand. Merges after the round closed are also in this build and were not checked by
hand: SCRUM-1206, 1355, 1363, 1311, 1386 and 1383.

## Features

- **A boat has tuning fields, a boat-type link and a model version** (SCRUM-1206), and the boat
  card shows the effective values. Not checked by hand.
- **The Plan Results schedule has its agreed columns, Tack and ETA, and the pinned Leg**
  (SCRUM-1355), with a State column beside Leg (SCRUM-1383). Not checked by hand.
- **The boat selector is one type-ahead field** (SCRUM-1311). Not checked by hand.
- **An existing polar table is assigned to a boat type and its speeds are edited** (SCRUM-1363).
  API only; not checked by hand.
- **The plan goes on after a blocking route check and shows the gap legs** (SCRUM-1284).
- **The off-chart print warning sits beside the print button** on one row with Show all marks
  (SCRUM-1332, SCRUM-1334).
- **Plan Setup stays open after a file-picker backdrop click** (SCRUM-1199).
- **The boat card drops the Find at ORC and ORC/PHRF wording** (SCRUM-1213).
- **The feedback button sits above Plan Setup like the gear** (SCRUM-1242), and feedback-v0.2.6 is
  pinned (SCRUM-1246).
- **Course data: 11 2026 BYC Long-Distance Series courses load as GPX** (SCRUM-1359), and **12 GPX
  files for four SI/NOR courses** join the test data (SCRUM-1375).

## Fixes

- **The Schedule conditions line ends with one full stop** (SCRUM-1386). Not checked by hand.
- **The 0.2.6 manual checks were cleaned and given one shape:** one Goal line per section
  (SCRUM-1164), the version check in every Start line (SCRUM-1177), each Expected after its Action
  (SCRUM-1181, SCRUM-1300, SCRUM-1304, SCRUM-1305, SCRUM-1319, SCRUM-1324), the start block
  (SCRUM-1274, SCRUM-1276, SCRUM-1278), commands as one line (SCRUM-1333), and the step and setup
  fixes under SCRUM-1247.
- **`docs/data-model.md` matches the Map screen** (SCRUM-1265).
- **The README pictures were retaken at the 0.2.6 build** (SCRUM-1313).

## Rules

- **A weekly iteration checklist** (SCRUM-1167), with fix version rules (SCRUM-1168, SCRUM-1169), a
  weekly Dependabot check (SCRUM-1170), next-iteration packaging in two groups (SCRUM-1314) and the
  manual-round freeze (SCRUM-1058).
- **The release is the tested build** (SCRUM-1404): the cut takes the frozen build, the freeze ends
  at the cut, held pull requests merge after it, and a carried key is the owner's decision.
- **The manual test round has a master ticket and one key test ticket per key** (SCRUM-1348), one
  key per shared test (SCRUM-1389), and a test-step fix rides the round test ticket (SCRUM-1247).
- **The chat wrap-up guide and shared-file rules** (SCRUM-1397), chat names as `x.x.x-<role>`
  (SCRUM-1398), one shared wrap-up ticket per iteration (SCRUM-1403), and the planning and MVP
  rules (SCRUM-1343, SCRUM-1347, SCRUM-1374).
- **Tooling:** `./dev steps` takes the start block comment id (SCRUM-1273) and prints the comment
  number it added or updated (SCRUM-1161), `./dev round` takes a key in any case (SCRUM-1108),
  `./dev data load` prints the full path (SCRUM-1198, SCRUM-1307), and `./dev check` compares saved
  payloads with the step values (SCRUM-1385).
- **The 0.2.6 manual test pool is recorded** (SCRUM-1249).

## Docs

- **The 0.2.5 retrospective** (SCRUM-1250) links to ADR 0005 (SCRUM-1109), and **the data model and
  screen map** live in `docs/data-model.md` (SCRUM-1252).
- **Mock-ups:** the weather map (SCRUM-1186), what-if route planning (SCRUM-1190), the Route check
  finding cards (SCRUM-1172), the waypoint dialog with a finding at the top (SCRUM-1176), Plan
  Results (SCRUM-1312, SCRUM-1349), the Plan Setup single column (SCRUM-1256, SCRUM-1357), and the
  mock-up Tack/gybe default (SCRUM-1365).

Review: 2026-12-27 — follow-ups SCRUM-1315

## 0.2.5

Built from `develop` as `0.2.5-<sha>`. Released 2026-12-20 on `master` as `v0.2.5-<sha>`.

This is the build for the manual test round after 0.2.4. It carries the planning model of
[ADR 0005](adr/0005-use-cases.md) — wind and sail along the leg, gaps and provisional legs, and the
model with its data date — plus the browser suite, the test-data library, the polar and Plan Setup
fixes, and the manual-check tooling. The fixes found by the round are listed below.

## Features

- **The wind is sampled along the leg, at the boat's place and time** (SCRUM-1103, SCRUM-1082): the
  plan reads the wind around the boat and lets the sail change inside a leg.
- **The sail is chosen along the leg** (SCRUM-1104), and every change is named on the plan and its
  print. The search is stepped at the ground speed, so a leg can sail up-current (SCRUM-1084). A
  current that sets 360° is due north, not off the compass (SCRUM-1083).
- **A leg over land or shallow water is a gap** (SCRUM-1105, SCRUM-1107): the plan marks the gap and
  the estimated legs after it, the chart draws the three states with a key, and an export refuses a
  plan with a gap (SCRUM-1100). A rounding warning names the waypoint number, not a cardinal mark
  (SCRUM-1031), and lists only the marks the chart disagrees with (SCRUM-1033).
- **The plan and its print name the wind model and its data date** (SCRUM-1106). The plan entry
  reads Plan Setup and the results control carries a glyph (SCRUM-1035).
- **The printed plan sets its own page and margin** (SCRUM-1048), and warns when the view leaves
  marks off the sheet, with a choice of view (SCRUM-1098).
- **The sail field lists the names the plan can choose** (SCRUM-1097), with the check and its data.
- **A plan is refused for a type with no polar, and the card says so** (SCRUM-1092).
- **The polar card follows the boat** (SCRUM-1211, SCRUM-1223, SCRUM-1230, SCRUM-1236, SCRUM-1237):
  the card and readiness refresh after a polar import, the import form is aligned with a CSV table
  preview, each seeded class appears once in the Class list, the speed form sits at the top of the
  open chart, and the no-polar sentence sits under the boat selector.
- **A browser suite** (SCRUM-1060 to SCRUM-1066): a Playwright harness in Chromium with a smoke spec,
  a seed helper that creates and removes a boat and a course, a read-only map bridge behind
  `?debug-map=1`, the suite on recorded conditions at a fixed hour on its own ports, a ticket
  registry and a regression report posted as one comment, a regression-test ticket at each cut with
  an automation section in the manual checks, and five 0.2.x cases backfilled as browser specs.
- **Test data in one folder** (SCRUM-1073, SCRUM-1077): a manifest, one command (`./dev data`) and a
  rule that a new ticket brings its data or names the set. New sets: a San Juan course that changes
  sail (SCRUM-1074), a saved plan that changes sail at a mark (SCRUM-1075), the 2026 Round the County
  courses, long and short (SCRUM-1078), and the Round Whidbey course (SCRUM-1079). Each set says the
  words the app shows for it (SCRUM-1087), and the San Juan course stays in the water (SCRUM-1085).

## Fixes

- **The warning box is one plain sentence** (SCRUM-1096), not a tinted box with a marker.
- **The planning modal keeps its filter and Plan the leg on a narrow window** (SCRUM-1094), and the
  boat filter reads the class.
- **A searched place clears from the chart** (SCRUM-1095): the search field empties.
- **The chart keeps its zoom when it flies to a place** (SCRUM-986).
- **The page stays on screen while the chart layers load** (SCRUM-1115).
- **The feedback report names the window, its ratio and the screen** (SCRUM-1047).
- **The settings gear opens over Plan Setup and the boat form keeps the new units** (SCRUM-1231);
  the feedback button stays above Plan Setup like the gear (SCRUM-1242).
- **The security-header step starts the stack that serves port 8080** (SCRUM-1071).

## Rules

- **A round's pool in one command:** every key a round lists has a section of its own (SCRUM-1089),
  every section says where to start and which set to load (SCRUM-1090), the start block goes on the
  round once (SCRUM-1070), `./dev round` takes a key in any case (SCRUM-1108), and `./dev steps`
  keeps wrapped lines and inline formatting (SCRUM-1162). A test step names the control, the press
  and what appears after it (SCRUM-1128), and steps have the rule, Action and Expected shape
  (SCRUM-1238).
- **The manual checks match the current store and wording:** SCRUM-1013 (SCRUM-1215, SCRUM-1216,
  SCRUM-1217, SCRUM-1221, SCRUM-1222, SCRUM-1224, SCRUM-1225), SCRUM-1014 (SCRUM-1227, SCRUM-1228,
  SCRUM-1229), SCRUM-1015 (SCRUM-1233, SCRUM-1234), SCRUM-1002 (SCRUM-1239), SCRUM-1020
  (SCRUM-1241, SCRUM-1244), the data setup under the ticket heading (SCRUM-1235), the data each
  section reads (SCRUM-1043, SCRUM-1076), and the missing headings their own ticket (SCRUM-1089).
- **`./dev down -v` passes its flags to compose** (SCRUM-1111), and **`./dev data load` prints the
  full path** from the folder it runs in (SCRUM-1198).
- **feedback-v0.2.6 is pinned**, with the uploads manual check (SCRUM-1246).
- **Every chat reply opens with the local time** (SCRUM-1101).
- **The 0.2.6 manual test pool is recorded** (SCRUM-1249).

## Docs

- **ADR 0005 records the use cases the model must serve** (SCRUM-1100), including the export refusal
  for a plan with a gap and the wording for a provisional leg.
- **The 0.2.4 retrospective** (SCRUM-1102) and **the 0.2.5 retrospective** (SCRUM-1250) are in
  `docs/retro/`, and the 0.2.5 page links to ADR 0005 (SCRUM-1109).
- **The route planner mockup draws the Race section first** (SCRUM-1220).

Review: 2026-12-20 — follow-ups SCRUM-1054, SCRUM-1055, SCRUM-1056

## 0.2.4

Built from `develop` as `0.2.4-<sha>`. Released 2026-12-12 on `master` as `v0.2.4-<sha>`.

This is the build for the manual test round after 0.2.3. It opens with twelve refactors that put each
piece of code in one place, so the round tests the screens 0.2.3 shipped and shows any refactor that
changed something it should not have. The fixes found after the cut are listed below.

## Features

- **Nothing new on screen.** The plan, the chart, the boat card and the files read as they did in 0.2.3.
  What changed is underneath: one distance formula in `app/geo.py` (SCRUM-991), one API module per
  resource (SCRUM-993, SCRUM-999), one module per job in weather and routing (SCRUM-996), the route
  check split into its geometry and its check (SCRUM-1004), the run page split into its request, forms
  and drawer (SCRUM-997), the course map split into builders, layers, mount and effects (SCRUM-992),
  the app shell split from the feedback panes (SCRUM-1002), the intake panel's prompt and row mapping
  apart (SCRUM-1001), and the shared request helper in the polar view (SCRUM-1000).
- **Security headers on every response** (SCRUM-998), not only on the page's.
- **A manual check goes on the round ticket as a comment** (SCRUM-1052): `./dev steps SCRUM-1050 SCRUM-892`
  posts that section with its markers, and a second run updates the same comment.

## Fixes

- The README's missing-legality paragraph says what the code does now (SCRUM-994).
- The build appears once on screen, in the footer: the top bar names the page alone (SCRUM-1020).
- The chart's zoom and compass stay clear of the open panels (SCRUM-1021).
- The waypoint modal's Delete control is disabled while its own question is open (SCRUM-1022).
- A place the top bar's search found carries a clear control, and a second search replaces it rather
  than adding a mark (SCRUM-1023).
- The time bar moves the plan: the schedule names the minute and marks the leg the boat is on, and
  that leg's warnings travel with it (SCRUM-1024).
- The sail-change chip sits above its point, so the track's line runs unbroken under it, and the
  chart's key draws the same chip (SCRUM-1025).
- The boat's sail inventory offers the eight names the plan can choose, and names a typed name it
  cannot, with one press to take the nearest (SCRUM-1030).
- **A boat's sail inventory is set on the boat card** (SCRUM-1011). The form carries a comma separated
  list after the dimensions, and both a new boat and an edit send it.
- **A fresh store lists three boats, not six** (SCRUM-1012). A boat that took a crew's own table still
  counts as its class's generic boat, so an upload never grows the list.
- **Download sample is on the polar card** (SCRUM-1013), not only inside the import form.
- **The boat form's dimensions follow the type and the units** (SCRUM-1014). A hull with no measurement
  of its own leaves an empty field rather than the last class's number.
- **The polar chart draws the hull chosen, and names it** (SCRUM-1015). The card follows the boat card's
  choice, and the chart's title names the hull.
- **The line under the course list names the click** (SCRUM-1016), and the GPX note sits with the Import
  control.
- **The rounding sign keeps its letter** (SCRUM-1017). The side's letter is painted over the shape, and
  the symbol key carries the same letter.
- **The conditions panel names its source and the reading's time** (SCRUM-1018), for the live default and
  the recorded weekend, and a line says when the panel appears.
- **Every round step runs from the page alone** (SCRUM-1019): the steps that cited another ticket now
  carry them.
- **A manual step can end with a warning** (SCRUM-1053). `./dev checks` prints `✅ / ❌ / ⚠️` after every
  criterion, and `⚠️` says the step held but something needs a follow-up.

- `./dev release` reads a version's section to the next version heading, so the notes' own
  `## Features` no longer ends it and the tag finds its `Review:` line (SCRUM-1057).

Review: 2026-12-12 — follow-ups SCRUM-1054, SCRUM-1055, SCRUM-1056

## 0.2.3

Built from `develop` as `0.2.3-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

This is the build for the manual test round after 0.2.2. It carries what the 0.2.2 round asked for:
three classes on a fresh store, a polar that belongs to the hull, a shorter planning card, and sails
that warn instead of refusing a plan.

## Features

- **Three classes on a fresh store** (SCRUM-972). A new store ships the J/120, the San Juan 24 and the
  Olson 25, each with its class table, so all three plan with no upload. The two small classes say
  `estimated`; the J/120 keeps its WindRegatta table.
- **A polar belongs to the hull** (SCRUM-973). Two boats of one class read one table, and a boat whose
  own table differs becomes its own hull, `<Type> (boat name)`. A startup migration moves the stored
  copies and keeps a differing table.
- **The polar curve waits for a press** (SCRUM-964). The card opens short, **Show polar chart** draws
  the chosen table's curve, and choosing another boat or table closes it.
- **A plan warns about a sail instead of refusing it** (SCRUM-976). The class table goes in whole; a leg
  the boat has no sail for flies the nearest one the boat carries and says which sail the conditions
  called for and the wind past the chosen sail's design range.
- **A stored boat is edited and removed** (SCRUM-966). The card gains **Edit boat** and **Delete boat**
  (which asks first), Add boat stays after a save, two rows that would read the same carry their saved
  date, and the card names the other boats that read the hull's table.
- **A sample table and a Download sample link** (SCRUM-968), so a crew can see the file's shape before
  writing one.

## Fixes

- **Start from this course is removed** (SCRUM-975). The ticked row is the choice, with no second
  button under the list.
- **The route check gives one line for the marks with no rounding side** (SCRUM-965), with the API's
  sentence for each behind a press, and one sentence naming the marks that do carry a side.
- **The leftover seed button is gone** (SCRUM-970), and the sentence under the list names the way a
  mark is added.
- **The station table lists the bins CO-OPS publishes** (SCRUM-969). Deception Pass asked a bin the
  service does not offer; a test holds the table to the published bins.
- **`./dev up` plans with live weather by default** (SCRUM-974); `--recorded` opts into the fixtures,
  and `compose.yaml` keeps them for CI.
- **Every manual step runs as written** (SCRUM-971).

## Docs

- The manual checks gain a section for the new store (SCRUM-972), the sail warnings (SCRUM-976) and
  the boat card (SCRUM-966), and the steps of the other tickets are corrected where they changed.
- **The Boat and Polar card is mocked up for review** (SCRUM-967): `docs/boat-and-polar-mockup.html`.
- `docs/router.md` says what a plan says about a sail the boat does not carry.

## Rules

- No rule, gate or threshold changed. Each merge ran `rules check` and the ten pull request checks, and
  the API coverage floor stays at 100%.

## 0.2.2

Built from `develop` as `0.2.2-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

This is the build for the manual test round after 0.2.1. It carries the current of each pass, the
measurement that decided against a gridded one, and a chart folder with one recorded venue.

## Features

- **The current of each pass** (SCRUM-958). A plan blends the CO-OPS prediction stations within 20 nm
  of each mark, each read at the depth bin nearest the boat's draft, so Deception Pass and Wasp
  Passage are two vectors rather than one held over the course. Where no station reaches a point the
  route holds the series' current and says how many points that happened at.
- **The chart ships the raced water only** (SCRUM-961). The Deception and Wasp recording stays, and
  the Cattle Pass and Admiralty Inlet boxes stay in the recorder for the course that needs them, so
  the chart folder is 984 KB instead of 4.5 MB.

## Docs

- **The gridded current was measured, not assumed** (SCRUM-959). A page records the SSCOFS surface
  current against the station at Deception Pass and Wasp Passage, its 10.6 MB an hour read, and the
  1.8 ms an interpolation costs against a 30 s solve — the reasons the stations stay the router's
  current. `notes/spike-sscofs-current.md`.

## Rules

- The field bullet names `PlaceField` beside `HeldField` and `SeriesField`, and the chart bullet
  names one recorded race box (SCRUM-958, SCRUM-961).

## 0.2.1

Built from `develop` as `0.2.1-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

This is the build for the manual test round after 0.2.0. It carries the saved-polar work: tables the
crew uploads, the note that says where a table came from, and a link to ORC for a crew that holds a
certificate.

## Features

- A boat reads as its hull and then its name — `J/120 - Margaret II` (SCRUM-676).
- A boat's polar sets are rows, one per set, each naming its confidence and its source; **Add polar**
  opens the import and **Cancel** closes it (SCRUM-674).
- **No polar ships** (SCRUM-943, SCRUM-960): the two class baselines and the generic J/120 table are
  gone, with their seed route and their button. A boat starts with the upload form open and the
  sentence that says its table is missing, so every number a plan reads is a table the crew brought.
  `J/120 - Generic` is still created on a fresh store, with its dimensions and no table (SCRUM-947).
- **A chart recording for the raced water** (SCRUM-957, SCRUM-961): Deception and Wasp Passages now
  carry their depth areas and restricted areas, so the check fences the water the reference race
  sails instead of reading it as clear. Cattle Pass and Admiralty Inlet are boxes the recorder knows
  and no recording ships for them until a course sails there. `scripts/record-chart.py` makes one
  from the NOAA ENC service, and each file names its box, its cells and the day.
- **A chart feature keeps its holes and its second parts** (SCRUM-956). A depth area with islands
  cut out of it is no longer skipped: the hole is water the check may use, a `MultiPolygon` becomes
  one obstacle per part, and a malformed ring is still refused by name.
- **Add a type** stores a hull the app does not ship, with the table its boats start from. A boat of
  that type is saved with a copy of the table, and editing the type later leaves saved boats alone
  (SCRUM-951).
- A small **i** beside **Boat polar** says the saved data are estimates, points at ORC Sailor Services
  for a certified table, and says PHRF has no certified source (SCRUM-941).
- **Find at ORC** beside **Import a table** opens Sailor Services and names the hull and the boat to
  search (SCRUM-935).
- The top bar's place search looks any place up by name as the crew types, and a pick flies the
  chart to the place. Nothing is saved: the field asks OpenStreetMap's Nominatim through the API, and
  the results read their region and country (SCRUM-954, from SCRUM-737).
- **Locate me** asks the browser for one fix; a refusal says why in a notice that stays dismissed
  (SCRUM-739).
- The top bar names **Feedback** in words (SCRUM-863).
- The conditions readout draws a wind barb and a current chevron, and **Settings** has a **Bearings**
  group that sets how a direction reads (SCRUM-874).
- One **Plan the route** control starts the check and the plan, and it is absent until the course, the
  boat and the start are set (SCRUM-937).
- The modal reads as the mockup again: three cards and one bar, the polar sets inside **Boat and
  polar**, and no introduction above the courses (SCRUM-955).
- A course row carries a checkbox, ticked on the course in use. Press the ticked row again and the
  choice clears, with its marks left on the chart as the crew's own course (SCRUM-949).
- **Route planning** opens at the top of its content, with the focus on its heading, on every visit
  (SCRUM-950).
- Polar data is upload-only: the class baselines and the class search are gone, and the **i** says
  where to find ORC data and that PHRF has no official source (SCRUM-943).
- The route check is a pre-flight: it names the legs the depth recording does not cover and says
  `Route planning had insufficient data in … along the course.` A gap never blocks a plan
  (SCRUM-944).
- The top bar's **Feedback** word is now the mark wind-map uses, on the same control; the name and
  the title still say what a press does (SCRUM-948).
- A missing wind, current or depth reading says the data is not available and how long the fetch
  takes, and its control names the source: **Retry the wind**, not **Try again** (SCRUM-952).
- A fresh store starts with three generic boats, `J/120 - Generic`, `San Juan 24 - Generic` and
  `Olson 25 - Generic`, each with its hull's table; the boat form's **Class** list offers all three
  hulls (SCRUM-947).

## Fixes

- The chart's refusal lines name what the chart draws, not a finished ticket (SCRUM-740).
- The drawer's toggle and its close name the plan that is kept (SCRUM-873).
- The settings dialog closes from inside it, beside Escape and the backdrop (SCRUM-679).
- The local stack can plan for today, and a conditions window that spans now is answered in two
  halves (SCRUM-932, SCRUM-924).

## Rules

- ADR 0001 says the geometry is planar, and ADR 0002 records the hosting exchange (SCRUM-684,
  SCRUM-666).

## 0.2.0

Built from `develop` as `0.2.0-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

This is the first release cut per iteration rather than per merge (SCRUM-922). The version now moves
once, with the last merge before a manual test round, so the number names the build the crew tests.

## Features

- The planning modal's readiness bar is pinned above its footer, so the ticks and **Plan the leg** stay
  on screen (SCRUM-911).
- The chart draws the line the router solved, and the time cursor's boat walks it (SCRUM-921).
- The Round Whidbey water has a recorded depth box, Admiralty Inlet and Puget Sound, and each box
  carries its own day (SCRUM-914).
- A mark's rounding side is a diamond, a comment a square, the colour band is thicker, and the mark
  modal leads with the name and the constraint (SCRUM-912).
- The side's letter sits on the side it names: P on the left, S on the right (SCRUM-848).
- A leg names its sail plan, `Main + Genoa 1` upwind and `Main + Spinnaker light` on a run (SCRUM-867).
- The footer's version copies the build, the page, the chart's zoom, the timezone and the browser
  (SCRUM-680).
- The six-mark `small-rounding-course.gpx` fixture, whose second leg crosses Alcatraz, so the chords
  and the routed line are compared in seconds (SCRUM-916).

## Rules

- An iteration is the release unit: one version, one section of notes, one tag and one manual test
  ticket. The notes are one document, one section per release, and `./dev release` tags the section
  that matches `VERSION` (SCRUM-922).

## 0.1.22

Built from `develop` as `0.1.22-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The footer copies the build a report needs** (SCRUM-680). The version at the right of the footer
  is now a button: it copies the build, the page, the chart's zoom, the browser's timezone and the
  browser itself as one plain-text block, one field a line, and the button says "version info copied
  to clipboard" for two seconds. The `Map zoom:` line is left out while the chart has not settled,
  and a browser that refuses the clipboard gets "nothing was copied: the clipboard is blocked",
  never a false success.
- The chart reports its settled zoom to the page, the same way it reports its centre, so the copied
  block names the view the crew was looking at.

## Docs

- `README.md`'s requirements record names the reportable build, and `docs/manual-checks.md` gains the
  SCRUM-680 section.

## 0.1.21

Built from `develop` as `0.1.21-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **A leg names the sail plan it flies** (SCRUM-867). The schedule no longer says `Mainsail` on an
  upwind leg: it says `Main + Genoa 1`, because the main is up on every leg and a crew flies a
  headsail with it. Downwind reads `Main + Spinnaker light`. The crossover table's 0–52° band now
  names the largest headsail the boat carries — the one whose band starts farthest aft among the
  headsails — so a boat with J1–J4 or Genoa 1–4 reads the sail it actually hoists, and a boat with no
  headsail keeps the main alone.
- **One string for every reader.** The plan is formatted once, so the schedule, the time cursor, the
  CSV's sail column and start row, and both PDF tables name the same plan. The stored sail names are
  unchanged, so a saved plan and a boat's inventory need no migration.

## Docs

- `docs/router.md`, `docs/plan-timeline.md`, the `README.md` requirements record and the generated
  stack page say what a leg's sail is, and `docs/manual-checks.md` gains the SCRUM-867 section.

## 0.1.20

Built from `develop` as `0.1.20-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The side's letter sits on the side it names** (SCRUM-848). A mark kept to port carries its **P** at
  the mark's left edge and a mark kept to starboard carries its **S** at the right edge. The letter is
  drawn outside the frame's turn, so it stays upright on a diamond, on the screen and on the printed
  picture.

## Docs

- `docs/gpx-import.md` says where the letter goes, and `docs/manual-checks.md` gains the SCRUM-848
  section.

## 0.1.19

Built from `develop` as `0.1.19-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The mark's shapes are swapped** (SCRUM-912). A rounding side is now a diamond, the thing the
  planner acts on; a comment is a square; neither is the circle. The colour band is thicker and the
  P or S badge is larger, so both read at chart size on the screen and on the printed picture.
- **The mark's modal leads with what a crew changes.** The fields now read Name, Course routing
  constraint, Latitude and Longitude, Comments, and the no-side option is named **Rounding (either
  side)**, which stays the default.

## Docs

- `docs/gpx-import.md` names the new shapes, and `docs/manual-checks.md` gains the SCRUM-912 section
  and swaps the shapes in the import and print steps.

## 0.1.18

Built from `develop` as `0.1.18-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The Round Whidbey water is recorded** (SCRUM-914). The bundled depth grid gains a third box,
  Admiralty Inlet and Puget Sound, 66 × 72 cells over `-122.85, 47.85, -122.30, 48.45`, so a plan on
  the reference course is checked against the draft instead of reported as water not recorded. The
  extract holds 2,040 NOAA ENC depth areas fetched 2026-12-09.
- **Each box names its own day.** The grid's header now carries a `retrieved` day per box, and
  `GET /v1/depth` answers `retrieved_at` on every box. A box recorded later is not dated by the older
  ones, and the asset's own `retrieved_at` is the newest day it holds.

## Docs

- `apps/api/app/data/README.md` names the three boxes, their days and the new checksum,
  `docs/adr/0004-depth-against-draft.md` and `docs/router.md` say what the grid covers, and
  `docs/manual-checks.md`'s depth step names the three boxes and the two days.

## 0.1.17

Built from `develop` as `0.1.17-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The chart draws the line the router solved** (SCRUM-921). Each leg of a routed plan now carries its
  solved line as `points`, and the chart draws that line instead of a chord between the marks. The
  time cursor's boat walks the same line, and the printed picture carries it. A plan that walks the
  marks carries no points, so the chords are drawn as before.
- The plan's contract gains one field: `PlanLegOut.points`, empty for a chorded plan. A saved plan
  already kept the line; the plan response now does too.

## Docs

- `docs/router.md`, `docs/plan-timeline.md` and `docs/print-plan.md` say what the page draws and what
  the boat walks, and `docs/manual-checks.md` gains the SCRUM-921 section.

## 0.1.16

Built from `develop` as `0.1.16-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **A short course for the check and the route** (SCRUM-916). `small-rounding-course.gpx` is six marks
  over 4.79 nm in San Francisco Bay water the depth grid records, and its second leg is drawn straight
  across Alcatraz and a charted shoal. The straight chords give five blocking findings — four shoals
  and one land — and the routed line gives one, in 0.06 s on 2026-12-09. It replaces the 63.6 nm Round
  Whidbey course in the manual checks that only need a finding and a bend.

## Docs

- `apps/web/src/fixtures/gpx/README.md` carries the file's provenance, its measurement row and its
  checksum, `docs/gpx-import.md` counts it, and `docs/manual-checks.md` gains the SCRUM-916 section.
- The SCRUM-916 section names the checkbox as the page does, **Route along the water**.

## 0.1.15

Built from `develop` as `0.1.15-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The planning modal's bar is pinned** (SCRUM-911). The three ticks, **Plan the leg** and the line
  that says what is missing sit between the scrolling body and **Cancel** and **Done**, so the control
  that finishes the job is on screen at 1280×800 and at 1772×1700. The body is the only part that
  scrolls, and the depth notice stays in the scroll directly above the bar.
- **The hint is one line** (SCRUM-911): "Click the water to add a mark." The mark popover already says
  how a mark is edited.

## Docs

- `docs/route-planner-layout.md` records what the pinned bar changes, and `docs/manual-checks.md` gains
  the SCRUM-911 section with its two window sizes.

## 0.1.14

Built from `develop` as `0.1.14-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Rules

- **The rule copy is at `v0.2.16`** (SCRUM-905). `rules.json` and `.rules/upstream.json` name it, and
  the core rules are refetched and every generated file is re-rendered. The copy takes two new clauses:
  a ticket opened from a feedback report names the report as its parent or carries a `Relates` link,
  and the front page states its architecture decisions in five to eight bullets, each ending in the
  page that owns the detail.
- **The front page follows that rule** (SCRUM-905). The three course objects and the per-address limits
  each name their page, and the Rules section names the tag the copy carries instead of `v0.2.4`.

## 0.1.13

Built from `develop` as `0.1.13-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Rules

- **The rules tool is generator 0.2.1** (SCRUM-903). `scripts/rules.py` is now the copy of
  `generator/rules.py` that the `ai-rules` repository publishes at its latest tag, so `sync` accepts
  `v0.2.14` and above. This merge keeps the pinned ref at `v0.2.13`, the last tag the copy takes now.
  Every generated file carries the one-line header and the compact provenance the new tool writes, and
  the release override is marked with its approver and date. `docs/rules/README.md` now says how the
  generator is replaced.

## 0.1.12

Built from `develop` as `0.1.12-<sha>`. Not released yet: the release that tags it adds the date and
the `Review:` line.

## Documentation

- **The crew's choice of forecast model has a manual check** (SCRUM-902). `docs/manual-checks.md` gains
  `## SCRUM-842 — the crew's choice of forecast model`: the list and its automatic first row, the
  explanation that follows the pick, the fetch a pick makes at once, the choice as it reads in the
  plan's warnings, its GPX description and the printed sheet, a refusal that names the model, and the
  automatic chain left unlabelled.

## 0.1.11

Built from `develop` as `0.1.11-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **The rule copy is at `v0.2.13`, not `v0.2.10`** (SCRUM-850). `scripts/rules.py sync v0.2.13` refetched
  the five core rules and re-rendered every copy: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
  `.freebuff/rules.md`, `.kiro/steering/`, `docs/rules/` and `rules.json`. The wording is shorter; no
  rule changes what the project does.

`v0.2.14` and above need generator `0.2.1`; this copy vendors `0.2.0`, so `v0.2.13` is the ceiling until
the generator is upgraded (SCRUM-903).

## 0.1.10

Built from `develop` as `0.1.10-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **Three manual checks name what the page has** (SCRUM-852). The SCRUM-817 check closed with a
  dial-size stepper this app does not have, so the clause is gone. The SCRUM-823 check now says where
  the suggestion notice renders — below **Plan the leg**, under the three ticks, not over the chart —
  and the first check that presses that button says where it is.

## 0.1.9

Built from `develop` as `0.1.9-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **`docs/release.md` stops describing `0.1.0` in the present tense** (SCRUM-689). It said the routed
  course is not drawn back on the page and that "the page still posts plans rather than routes". The
  route is drawn on the chart now, so the paragraph is history: what `0.1.0` did not carry, and the
  release notes that name what carried it.

## 0.1.8

Built from `develop` as `0.1.8-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **The SI/NOR intake page no longer calls the capped API path future work** (SCRUM-686). It shipped
  with SCRUM-611 and the page calls `/api/v1/documents/extract` today; the paths table and the
  ticket list in `docs/si-nor-intake.md` now say so, and name the paste-in as the fallback it is.

## 0.1.7

Built from `develop` as `0.1.7-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **No page names a region the service does not run in** (SCRUM-685). ADR 0002 gave the service URL
  as `-uw.a.run.app` and put the custom-hostname question on `us-west1`; the service runs in
  `us-central1`, where the suffix is `-uc`. The reopen clause now gives the real reason there is no
  hostname — version 1 does not need one — and says the correction is dated.

## 0.1.6

Built from `develop` as `0.1.6-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **Every manual test plan opens with one block** (SCRUM-899). `./dev checks <section>` now prints
  `## Every test plan starts here` ahead of the steps: a fenced block to copy — `git switch develop &&
  git pull --ff-only`, `./dev up`, then the URL — and four named traps to rule out (5173 not 8080, a
  restarted dev server, a build stamp that is no proof, and the module Vite serves). The block carries
  no `✅ / ❌`: a fail there is a test setup problem, not a finding.

## 0.1.5

Built from `develop` as `0.1.5-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Fixes

- **No disabled control names a ticket that is Done** (SCRUM-740). The model selector's title said
  choosing a model for a plan arrives with SCRUM-842, which shipped: the plan's model is chosen on the
  **Start** card now. The title names the chart's one overlay control (SCRUM-709), which is what the
  selector actually waits on. The manual check asserts that every disabled title names open work.

## 0.1.4

Built from `develop` as `0.1.4-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **A stated rounding side steers the route** (SCRUM-759). A mark the course says to leave to port or
  starboard is passed on that side, 0.02 NM off the mark rather than through it, so the plan and the
  route check agree about it instead of the check calling the router's own line illegal. A mark with no
  side is not constrained, and the route names the marks it was not given a side for. The first and
  last marks are never rounded, and a side stated there is reported. `pins.route.roundings` records the
  marks that steered a saved run.

## Merges that set no version

SCRUM-894 makes every merge into `develop` move the patch digit. These four merged without one, so
their notes are recorded here rather than left out:

- **The route planning modal is one column** (SCRUM-892): the course list, the boat and polar row, the
  start card and the readiness bar, with the course panel, **Add mark** and the SI/NOR pane gone, and
  a GPX import that asks once before it replaces the marks.
- **The chart says the tiles are coming** (SCRUM-890): `Loading chart tiles…` over the water while the
  NOAA paper chart is still drawing, then a sentence naming the source and the **No chart** row.
- **The conditions readout says where its hour comes from** (SCRUM-893): `Start 21:00 · +2h`, with the
  day in front when the step falls on a later day.
- **The printed plan is named for its course and the day** (SCRUM-869): a saved PDF is offered as
  `Day one 2026-12-09` rather than the build's stamp.

## 0.1.3

Built from `develop` as `0.1.3-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **The day 2 Round the County course joins the import fixtures** (SCRUM-898):
  `apps/web/src/fixtures/gpx/2026-RTC-NOR-SI-course-day2.gpx`, built from the owner's condensed table —
  start off Battleship Island, the two starboard groups, the Patos Lighthouse short-course line, finish
  at the Lydia Shoal buoy. It reads as 14 marks, 11 of them keep-to-starboard.

## Fixes

- **The day 1 short-course mark claimed a side its table never gave** (SCRUM-898). Iceberg Point's note
  said "leave Iceberg Point to starboard"; the table gives the line and its longitude and no rounding
  side, so the note now says the line and nothing else, and the course reads 9 starboard marks instead
  of 10. The manual check says 9.

## 0.1.2

Built from `develop` as `0.1.2-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Features

- **A GPX note that names a rounding side now sets it** (SCRUM-895). "Keep to starboard", "leave
  Kellett Ledge to port" and "starboard rounding" become the mark's constraint, so an imported course
  arrives with its sides set instead of every mark plain. A note that names both sides sets none and
  says which mark it was, and the note stays as the mark's comment. The route still ignores the side
  until SCRUM-759.
- **A second real course is kept as a fixture** (SCRUM-895):
  `apps/web/src/fixtures/gpx/2026-RTC-NOR-SI-course-day1.gpx`, the Round the County day 1 course built
  from the owner's condensed NOR/SI table, with its provenance and checksum beside the other import
  fixtures.

## 0.1.1

Built from `develop` as `0.1.1-<sha>`. Not released yet: the release that tags it adds the date and the
`Review:` line.

## Rules

- **Every merge into `develop` moves the patch digit** (SCRUM-894). The pull request sets `VERSION`,
  `apps/api/pyproject.toml` and `apps/web/package.json`, and writes the notes for that version in the
  same pull request, so the number in the top bar names the merge on screen. A release tags the
  version `develop` carries and bumps nothing.

## 0.1.0

Released on `master` as `v0.1.0-<sha>`.

## Features

- **Full-bleed chart shell** — the page opens on a MapLibre chart with the wind, current and wave
  overlay; Route planning opens the setup modal and Panels opens the results drawer, and the two are
  never open at the same time (SCRUM-707).
- **Route planning modal and results drawer** — course, boat, polar and conditions are set up in a
  modal; the computed schedule, its per-leg warnings and the three exports live in the drawer
  (SCRUM-706).
- **Fixed-track evaluator** — posts a confirmed course, a polar and conditions; returns a leg-by-leg
  schedule with wind direction, current, TWA and sail at each mark (SCRUM-645).
- **Isochrone router** — solves the same course mark-to-mark and stores the result as a run whose
  pins carry the grid, the path and every warning (SCRUM-665).
- **GPX, CSV and PDF exports** — the same request body produces the cockpit sheet, a track file and
  a data file; `route: true` sends the solved line in place of the chord (SCRUM-665).
- **SI/NOR intake** — paste a JSON document or upload a PDF; every mark is confirmed before the
  course is routable; unplaced marks are reported, not silently dropped (SCRUM-681).
- **Nautical chart layers** — NOAA paper chart, Open Waters vector style, CHS NONNA depth shading
  and OpenSeaMap seamarks; the base and the overlays are chosen from the top bar (SCRUM-698).
- **Weather glyphs on the chart** — the plan's sampled wind and current are drawn on the solved legs
  (SCRUM-697).
- **Route validation** — crossing land (GLOBE 1 km grid), wrong rounding side, missed marks and line
  crossings are each a finding with its position (SCRUM-694).
- **Units preference** — nautical, metric or imperial; the API stays in SI, only the display
  converts (SCRUM-708).
- **Build stamp in the top bar** — `<VERSION>-<short sha>`, or the warning colour when the build
  cannot name its commit; a feedback link files a Jira ticket with the stamp pre-filled (SCRUM-645,
  SCRUM-650).
- **Place library** — captured mark positions are stored and offered to later races (SCRUM-690).
- **Polar import** — CSV or Excel workbook, bilinear interpolation inside the grid, clamped with a
  warning outside it (SCRUM-660).
- **Generic J/120 and parametric estimate** seeded at first run (SCRUM-660).

## Fixes

- **`VERSION` was `0.0.0`** — the top bar showed `v0.0.0-unknown` on every dev and stack build.
  `VERSION`, `apps/api/pyproject.toml` and `apps/web/package.json` are all bumped to `0.1.0`
  (SCRUM-715).
- **`-dirty` for tracked changes only** — an untracked scratch folder no longer marks a clean build
  as edited (SCRUM-714).
- **SHA from `.git` files without the CLI** — a container that mounts `.git` read-only names its
  commit even without a git binary (SCRUM-713).

## Rules

- Stack profile `python-react` adopted at ai-rules v0.2.4; gates match `.github/workflows/gates.yml`
  verbatim.
- Backend coverage gate: 100 % (`uv --directory apps/api run pytest --cov=app --cov-fail-under=100`).

Review: 2026-12-06 — clean
