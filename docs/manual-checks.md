# The manual checks

The map is the one part of the page the suite cannot see. `apps/web/src/CourseMap.tsx` never
instantiates under vitest — jsdom has no WebGL — so click versus drag, the click that opens a mark
and the click that adds one under it, where a popover lands, and whether an import moves the chart
are facts only a person's eyes settle. This page keeps them in one place, so a change is checked once,
deliberately, instead of being re-derived by feel every time (SCRUM-826).

Two rules:

- **Only what a person's eyes decide.** Anything that changes data is tested: selection state, the
  popover's edits, the duplicate question and its two answers, the notice's wording. A manual item
  never stands in for a test that could exist.
- **Only the most recent handful of changes.** An older item moves into the standing pass once it has
  held twice. The repeatable part of a case leaves this page for the browser suite in the same pull
  request that changes it; what stays here is the part only eyes settle, which is colour, legibility,
  the feel of a drag and a printed page in the hand (SCRUM-1065).

Each ticket that changes what the map does appends its own section here, in its own pull request. The
page is not rewritten wholesale. The plan itself lives in a ticket, under the change's epic; this page
is what that ticket points at and `./dev checks <section>` is what prints it.

A section that needs another section's steps copies them in full under a line that names where they
come from: `>>> SCRUM-976 — a plan never stops for a sail the boat does not carry`. A reader never
follows such a line to another ticket and never searches for the text. The tests hold every `>>>` line
to a section that exists, and hold every step to the page: nothing sends a reader elsewhere.

To turn a section into the checklist a test ticket carries, print it through `./dev checks <section>`
(`./dev checks --list` names the sections). Every criterion comes back with `✅ / ❌ / ⚠️` after it: keep
the one that matches, delete the others, and file a ticket for a failure. The page itself stays unmarked,
and the print opens with the block below, so the ticket starts with the setup it needs.

A key test ticket takes the same text in its description: `./dev steps SCRUM-1050 SCRUM-892 SCRUM-1103`
writes that section, markers and all, into the key test ticket, with a line that links to the master
test ticket's setup block, and a second run updates it (SCRUM-1052, SCRUM-1273, SCRUM-1348). The first
key is the master test ticket and the last key is the key test ticket.

`./dev round SCRUM-1088` prints the round's pool in run order, one key per line, with the section that
proves the key and the two blocks it opens with; with no round named it lists every pool key and names
any key that no heading covers (SCRUM-1089, SCRUM-1090).

Every command here that takes a ticket key — `round`, `steps` and `add-startup` — takes it in upper,
lower or mixed case, and prints it back in upper case (SCRUM-1108).

The data a step needs is in `fixtures/data`: `./dev data list` names every set, and `./dev data load
<id>` puts one on the running stack, stopping if it is already there. Start the stack and check the
version before the load: a load before the stack starts fails (SCRUM-1073, SCRUM-1291,
[test-data.md](test-data.md)).
[manual-test-steps.md](manual-test-steps.md) has the three variables it needs.

The start block goes in the master test ticket's description one time, with
`./dev add-startup SCRUM-1050`; each key test ticket links to it, so a round with thirty keys does
not carry the same setup thirty times (SCRUM-1070, SCRUM-1273, SCRUM-1348).

## Every test plan starts here

The master test ticket holds this block once in its description, and every key test ticket links to it. `./dev checks <section>` prints it ahead of the steps. It carries no `✅ / ❌ / ⚠️`, because it is not a result to report. A fail here is a test setup problem: fix it, then start again.

**A version mismatch is a stop test.** The **System setup** also names the version check (`./dev version`); a mismatch between the checkout and the page is a stop test and goes to triage.

**The round tests a `testing/<version>` branch; `develop` stays open for code.** Documentation, data, step and test fixes merge to `develop`, then into the testing branch. The release is the tested build: the cut pull request clears the freeze record. A blocker code fix merges to `develop`, then is cherry-picked into the testing branch after the owner agrees by name in chat: that change merges as the one exception, the round records its new build hash, and only the affected section runs again.

Run these commands to prepare the stack:

```sh
./dev down -v  # stop what this repository started and remove the store, so the next up is fresh
./dev reset    # pull the freeze branch (or develop), restart the API and Vite, and name the build they serve
./dev version  # the version in VERSION against the version the page serves; a mismatch stops the test
```

When the checkout already holds the branch under test and is current, `./dev up` starts the stack
in place of `./dev reset`. Then open <http://localhost:5173/> and wait for the chart to paint.

**Start the stack before the data load.** Run the commands above first, then the `./dev data load <id>` commands a step names. The load prints the path or files to choose in the page, or
it posts the course and the saved plan to the running stack; a load before the stack starts fails.
The version check comes before the load too: a mismatch between the checkout and the page is a stop
test and goes to triage.

When a command refuses or the page shows old code, see [Before you start: which port is which](#before-you-start-which-port-is-which) and [Am I testing this commit?](#am-i-testing-this-commit).

How to read a section and report what you see is in [How to follow a manual check and report a finding](https://github.com/amesclar/sailboat-race-routing/blob/develop/docs/manual-test-howto.md).

## How a test section is written

**One app state.** Every step runs from the state the above two blocks
describe. A step that needs another state — a failure, date window, place, data
set, store or browser state — either names the action that
changes it (restart the stack, stop the API, set the date or place) or is its own section with its own
two blocks. A failure the listed steps do not cause is its own section, never a conditional sentence in
a healthy step (SCRUM-1193).

**Commands that run in order share one line.** A **System setup** or step that runs shell commands in order joins them with `;` in one code span, so the tester copies and pastes the whole line: `./dev down -v; ./dev reset; ./dev version`. Notes and alternatives sit beside the line, not between its commands (SCRUM-1333).

**Name both areas.** A step says where to act and where to look. When a step checks a value in a
second area — the readout's step line against the hour the footer names, a plan's table against the
chart, the printed sheet against the screen — it names both areas before the action, so the reader
does not infer the second one (SCRUM-1194).

**A hide/show check names what is kept.** When a step hides a panel, chart or dialog and shows it
again, the Expected says what goes, what returns, and that the fields, data and state entered before
the hide are still there after the show (SCRUM-1292).

**Prepare test data before the app state.** When a check needs files or data the tester prepares
outside the app — a renamed copy, a screenshot, a plain text file — the section says how in a
**Prepare test data** block directly after **System setup** and before **Initial app state**. The
tester does the outside-app work first, then the in-app **Initial app state**. Do not put preparation
between **Initial app state** and step 1 (SCRUM-1293).

**Two blocks in a setup: stack, then data.** A **System setup** paragraph holds the data label, the
stack start and the version check in short form: `**System setup:** `Imported from <file>.gpx`.
Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is
current). Expected: versions match; a mismatch is a stop test and goes to triage.` A **Data for load**
paragraph directly after it names the load for the set the whole section uses, or says `needs no
test data set`: `**Data for load:** `./dev data load <id>` prints the path to choose in the page.` A step
that needs a different set runs its own `./dev data load <id>` in its **Action**, before the action
that uses it; the load prints the path or file to choose in the page. A set the whole section uses
is loaded once; later steps use the data already loaded. When a step needs a different set —
another course, or a file that overrides the last — that step runs its own load. The `<id>` is a
set id in `fixtures/data/manifest.json`; `./dev data list` names every set (SCRUM-1076).

**File picker actions stay together.** When a step opens a file picker, the Action says to open it,
note what the picker shows — for example files greyed out — choose the file or files, and confirm;
the Expected then reports what the picker showed and what the page shows after the choice. A result
that is visible only while the picker is open is noted in the Action, before the file is chosen
(SCRUM-1294).

**Each Expected follows its Action.** When a step has more than one action with its own result, the
step pairs each **Action:** with the **Expected:** beside it, in order. Do not put two results after
both actions, because the tester cannot check the first result at the right moment (SCRUM-1295).

**Open the Network tab before step 1.** A check that reads the browser's Network tab opens it in
Initial app state: `Open DevTools on its **Network** tab.` Steps then refer to the open Network tab
and do not tell the reader to open it again (SCRUM-1195).

**Say which DevTools click.** A step that reads the open Network tab names each click in DevTools:
press **Fetch/XHR**, type the word in **Filter**, clear the list before the action, press the row it
made, and open the tab it reads (**Payload** or **Headers**). It names the **Status** and **Method**
columns it reads a value from. The reader does not have to know DevTools (SCRUM-1196).

**A step that checks fixed values in a response names its check case.** When a step asks the tester
to compare values in a JSON response or request body with fixed words, the Expected names the case
to run: `./dev check <case> <file>`, where `<case>` is the key test ticket and the step number, such
as `SCRUM-1106.1`. The tester saves the JSON to a file: in the **Network** tab, right-click the
request, pick **Copy**, then **Copy response** (or **Copy request** for the **Payload** tab), paste
it into a file, and run the command. The Expected asks for every line to read `PASS`. A value the
tester reads on the screen against the response stays an eye check (SCRUM-1385).

**No background in a section.** A section holds the goal, the setup, the initial app state and the
steps. Do not add a paragraph that explains why the course or the data was chosen; `docs/test-data.md`
and the tickets it names hold that (SCRUM-1247).

**A step says its rule, then its Action and Expected.** A numbered step opens with a bold sentence
naming the one thing it proves. Then **Action:** says where to start and what to choose or press, in
order. Then **Expected:** says what to look for in the words the screen uses, including what must be
absent. Keep the setup out of the step, use one app state per step (SCRUM-1193), and name a second
area when the check reads it (SCRUM-1194).

For example:

```markdown
1. **The speed form waits for the chart.**
   **Action:** Choose `J/120 - Generic` in **Boat and polar** and look under **Polar sets**. Press
   **Show polar chart**.
   **Expected:** before the press the form is absent; after it, the TWA and TWS fields and
   **Predict speed** sit at the top of the open graph, above the curve.
```

**One result set, once, at the end.** A step carries one set of result glyphs, `✅ / ❌ / ⚠️`, at the end of the step after **Expected:**. Do not put glyphs in the step title or repeat the set. `./dev checks` and `./dev steps` add the set at the end when the step has none (SCRUM-1436).

**Older sections keep their wording.** The sections above SCRUM-928 keep the wording of the round that added them.

## Before you start: which port is which

`./dev up` serves Vite on `http://localhost:5173` and reloads on save. `./dev stack` builds the image
and serves the production shape on `http://localhost:8080`; it needs a rebuild after a pull, because
the bundle is baked into the image. A recorded check uses `./dev down -v; git switch testing/0.2.7; git pull --ff-only; ./dev up --recorded`, with `testing/0.2.7` replaced by the testing branch named in `docs/freeze.json` (or `develop` when no round is open), in place of `./dev reset`, not after it: `./dev reset`
starts the live stack, and `./dev up --recorded` then stops at the port guard.

A `web` container left over from an earlier `./dev stack` is the trap: it keeps 8080 on the code it
was built from, while `./dev up` starts a new `api` and `web-dev` beside it. The page then looks
current and behaves old, because the badge is read from `/health` (`apps/web/src/App.tsx`), and the
local API answers that from the mounted checkout on every call (`apps/api/app/version.py`) — so the
stamp names the repository, not the bundle the browser is running. `docker compose ps` names the
container on each port; `./dev down` stops the production shape, and
`docker compose -f compose.yaml -f compose.dev.yaml down` stops both.

`./dev up` checks 5173 and 8000 before it starts and names the process holding either one, so a host
`./dev web` left running cannot quietly be the server you are looking at (SCRUM-831). A server that
started before `npm ci` keeps serving from the tree it resolved at start: restart it, or the install
never reaches the page.

Add `?debug-map=1` to the URL for the map's trace: `window.__mapTrace` records every fit decision and
camera move.

[Am I testing this commit?](#am-i-testing-this-commit) is the short version for the start of a
session: it turns the traps above into a checklist. [Every test plan starts here](#every-test-plan-starts-here)
is the copy-paste block a test ticket opens with.

## Am I testing this commit?

The badge is not proof. On 5173 the page first paints the stamp Vite baked when it started, then
replaces it from `/health`, and `/health` reads the mounted checkout live (`APP_REPO_ROOT=/repo` in
`compose.yaml`). So the badge names the repository, not the modules the browser received: a
`web-dev` container or a host Vite that started before the pull can serve older code under a current
stamp, and 8080 serves a bundle baked when its image was built.

1. **Start clean after a pull or a branch switch.**

   ```sh
   git switch <branch-under-test>   # develop for a standing pass
   git pull --ff-only
   docker compose -f compose.yaml -f compose.dev.yaml down
   docker compose -f compose.yaml -f compose.dev.yaml ps
   lsof -nP -iTCP:5173 -sTCP:LISTEN
   ./dev up
   ```

   `./dev down` runs the base file only, so the overlay's `down` above is what stops `web-dev` too.
   `ps` and the port check must both be empty: `./dev up` refuses a host server on 5173 and names the
   process, but it reuses an already-running `web-dev` container, which is the same Vite process from
   before the pull.

2. **Test on 5173, not 8080.** 5173 is Vite over the bind-mounted `apps/web`, so it serves the
   checkout live. 8080 is nginx over a bundle baked into the image: after a pull it needs `./dev
   stack` (or `./dev up`) to rebuild, and until then it is the old front end behind a current badge.

3. **Restart Vite when its start-up state matters.** After a pull, a branch switch, a
   `vite.config.ts` change, or a `package.json`/lockfile change, restart it:

   ```sh
   docker compose -f compose.yaml -f compose.dev.yaml restart web-dev
   ```

   Configuration is read at start-up, and renamed or deleted modules can outlive HMR. `./dev web` and
   `web-dev` reinstall on a manifest change, but the running process still has to be restarted.

4. **Check the module Vite actually serves.** Grep a symbol the commit introduced out of the
   transformed source:

   ```sh
   git rev-parse --short HEAD
   curl -fsS http://localhost:5173/src/CourseMap.tsx | grep -c MapControls
   ```

   The count must be non-zero. In DevTools, disable cache, hard-reload, and open Sources → `src/`: it
   shows the same transformed module the browser executes. That is the check the badge cannot give
   you — it proves the file being served, not the checkout behind `/health`.

## SCRUM-735 — the chart's zoom and compass

**Goal:** Show that the chart zooms, turns with the compass and prints as its controls say.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set
**Start date** to today and **Start time** a few hours ahead, press **Plan the route**. The window
closes and the course and the plan are on the chart.

The data command prints the path to choose; it does not put the course on the chart. On the run page,
open **Plan Setup**, press **Upload GPX**, then **Marks for course**, and choose that path. Choose a boat with a polar
and a start time, press **Plan the route**. The course now has five marks on the
chart and the plan is on screen.

The zoom column is the vertical control at the lower right, above the chart credit: `+`, the level,
and `−`. The compass appears directly above that column when the chart has been turned. The
conditions readout (`Conditions at …`) sits at the top right below the toolbar and appears once the
chart has at least two marks.

1. **Zoom in and out.**
   **Action:** Press `+` and `−`; also use the mouse wheel, trackpad scroll and pinch.
   **Expected:** the map zooms and the number between the buttons follows each move. The range is 0
   (furthest out) to 22 (closest in): at 22, `+` is disabled; at 0, `−` is disabled. A disabled
   button stays visible, looks faded, and does nothing when pressed.
2. **The compass.**
   **Action:** Turn the chart with a right-button drag, or with two fingers and rotate. Then press the
   compass.
   **Expected:** once the chart is no longer north-up, a small square compass button appears directly
   above the zoom column, with a needle that turns with the chart. Pressing it returns the bearing
   and pitch to north and flat in one move, and the compass goes away.
3. **The print.**
   **Action:** Print the plan.
   **Expected:** neither the zoom column nor the compass appears on the printed sheet.
4. **The rest of the map.**
   **Action:** Drag a marker, and look at the conditions readout at the top right.
   **Expected:** a drag moves the marker, and a click on open water adds no mark (marks come from a GPX course or Convert to Mark). The conditions
   readout below the toolbar is fully visible; neither the zoom column nor the compass covers it.

The button states and the compass's visibility are covered by `mapCamera.test.ts` and
`MapControls.test.tsx`; the map is not instantiated in jsdom, so the camera moves themselves are a
browser check.

## SCRUM-992 — the chart draws the same course after the split

**Goal:** Show that the split chart draws the same course, glyphs and marks as before.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version` (the committed weekend, no network). The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load command prints the GPX path
to choose in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set
**Start date** to 7 November 2026 and **Start time** to 10:00, press **Plan the route**. The window
closes and the twelve marks and the route line are on the chart. Leave the **Weather glyphs** box
for step 5.

The data command prints the path to choose; it does not put the course on the chart. On the run page,
open **Plan Setup**, press **Upload GPX**, then **Marks for course**, and choose that path. Choose a boat with a polar
and a start time, press **Plan the route**. The twelve marks and the plan are now
on screen.

The zoom column is the vertical control at the lower right, above the chart credit: `+`, the level,
and `−`. The compass appears directly above that column when the chart has been turned. The
conditions readout (`Conditions at …`) sits at the top right below the toolbar and appears once the
chart has at least two marks.

>>> SCRUM-735 — the chart's zoom and compass

1. **Zoom in and out.**
   **Action:** Press `+` and `−`; also use the mouse wheel, trackpad scroll and pinch.
   **Expected:** the map zooms and the number between the buttons follows each move. The range is 0
   (furthest out) to 22 (closest in): at 22, `+` is disabled; at 0, `−` is disabled. A disabled
   button stays visible, looks faded, and does nothing when pressed.
2. **The compass.**
   **Action:** Turn the chart with a right-button drag, or with two fingers and rotate. Then press the
   compass.
   **Expected:** once the chart is no longer north-up, a small square compass button appears directly
   above the zoom column, with a needle that turns with the chart. Pressing it returns the bearing
   and pitch to north and flat in one move, and the compass goes away.
3. **The rest of the map.**
   **Action:** Click open water to add a mark, drag a marker, and look at the conditions readout at the
   top right.
   **Expected:** each click on open water adds one mark, and a drag moves the marker. The conditions
   readout below the toolbar is fully visible; neither the zoom column nor the compass covers it.

>>> SCRUM-843 — the time cursor

4. **Start from a plan on screen.** Open **Plan Setup**, press **Plan the route** so the plan covers
   the course now on the chart. Set the **Time** slider to its left end
   (`start`): the bar sits at the chart's lower left, the clock reads the start time, and **−10 min**
   is disabled.
5. **Drag from the start to the end.** The arrow walks the drawn line from the first mark to the last
   and turns at each corner; the leg label, sail and numbers change at the mark; the clock at the end
   reads the arrival time the schedule prints, and **+10 min** is disabled there. **−10 min** is
   disabled at the start.

>>> SCRUM-830 — the printed plan

6. **The wind and current glyphs.** The checkbox is at the chart's top left, labelled
   **Weather glyphs**; turn it on and a key appears under it. The chart draws a wind and a current
   glyph at each sampled point of the plan. Print, and the same glyphs are in the picture, plus the
   key's sentence in the caption. Turn the box off and print again: the picture has none.

7. **The marks keep their shapes.** The twelve markers run `WP01` to `WP12`, nine of them **S**
   diamonds with the letter on the side it names, and the rest neutral circles.

That these come from one plan is covered by `apps/web/src/timeline.test.ts`; the camera and the
controls by `apps/web/src/mapCamera.test.ts` and `apps/web/src/MapControls.test.tsx`.

## SCRUM-823 — the suggestion notice

**Goal:** Show the suggestion notice in the words the page, the print and the files carry.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`. Press **Plan Setup** so the plan's notice under
**Plan the route** and the three ticks is on screen.

With a plan on screen the run page shows the sentence below **Plan the leg** and under the three
ticks, in a `role="note"` box (`data-testid="plan-notice"`), worded in
`apps/web/src/navigationNotice.ts`: "Planned routes are suggestions, not navigation instructions…".
It is below the plan's button, not over the chart. Export
the same plan and the GPX description carries the shorter line, with no paragraph and no line
breaks. Both wordings and why they differ are [navigation-notice.md](navigation-notice.md).

## SCRUM-830 — the printed plan

**Goal:** Show that the printed plan carries the chart picture, marks, sail chips and glyphs as the sheet describes.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`; keep the schedule drawer open so
**Print the plan (map and tables)** is in it.

With the saved plan open in the schedule drawer, press **Print the plan (map and tables)** in the
schedule. In the browser's print preview:

1. **The copy.** A title with the leg, the start and arrival times, the distance and the duration; the
   not-for-navigation sentence; then the chart picture, the sail-change list, the marks table and the
   schedule's tables. No app header, footer, drawer, buttons or timeline bar.
2. **The picture.** The chart is the one on screen, with the track line, each mark's frame inside its
   shape (circle, diamond with P or S, square for a comment). The figure's caption carries the base's
   credit and "Not for navigation".
3. **A sail chip.** A chip is drawn beside the point where the plan changes sail, and it names the
   sail and the mark: `Jib at WP04`. The chip sits on the track, just off the line, at the mark the
   schedule's sail column changes at. No chip means the plan kept one sail.
4. **The marks land on the water they mark.** On the chart, pan and zoom until WP02 sits on a feature
   you can name — the tip of a point, the edge of a shoal. Print. In the picture WP02 sits on the
   same feature, at the same distance from the page's edge. If it is not, the projection is wrong and the map is not:
   open the page with `?debug-map=1` and the console logs the camera on either side of every move.
5. **The wind and current glyphs.** The checkbox is at the chart's top left, labelled
   **Weather glyphs**; turn it on and a key appears under it. The chart draws a wind and a current
   glyph at each sampled point of the plan. Print, and the same glyphs are in the picture, plus the
   key's sentence in the caption. Turn the box off and print again: the picture has none.

6. **A chart that may not be printed.** Choose **Esri Satellite** (or Google where enabled) and print
   again: there is no picture, the copy says in the service's own terms why, and the tables still
   print. Switch back to **NOAA** and the picture returns.
7. **The screen afterwards.** Close the dialog: the page is where it was, and a second print still
   works.
8. **The file name.** Save the preview as a PDF: the name the browser offers is the leg and the day
   of printing — `Day one 2026-12-09` — not the build's title. Cancel the dialog and look at the tab:
   its own title is back. (SCRUM-869)

Only the browser can judge the capture, the overlay positions and the page breaks. The copy's
numbers and lists are covered by `apps/web/src/PlanPrint.test.tsx` and `apps/web/src/printing.test.ts`.

## SCRUM-991 — every distance is the number the last build showed

**Goal:** Show that every distance on the page, the chart and the print is the same number.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`; keep the schedule drawer open and have the browser
ready to print for step 1.

>>> SCRUM-830 — the printed plan

1. **The copy.** A title with the leg, the start and arrival times, the distance and the duration; the
   not-for-navigation sentence; then the chart picture, the sail-change list, the marks table and the
   schedule's tables. No app header, footer, drawer, buttons or timeline bar.

>>> SCRUM-843 — the time cursor

2. **Start from the saved plan.** If the drawer is closed, press **Plan Results** to open it; then
   press **Open** on `san-juan-1025-plan — a sail change at a mark` under **Saved plans**. Set the
   **Time** slider to its left end (`start`): the bar sits at the chart's lower left, the clock reads
   the start time, and **−10 min** is disabled.
3. **Drag from the start to the end.** The arrow walks the drawn line from the first mark to the last
   and turns at each corner; the leg label, sail and numbers change at the mark; the clock at the end
   reads the arrival time the schedule prints, and **+10 min** is disabled there. **−10 min** is
   disabled at the start.

4. **One distance, three places.** Write down the distance and the duration in the printed title: the
   schedule's totals under the drawer name the same two numbers, and the leg lengths in the schedule's
   table add to that distance.

The eyes compare three views of one number; that the numbers come from one calculation is covered by
`apps/web/src/PlanPrint.test.tsx` and `apps/web/src/printing.test.ts`.

## SCRUM-843 — the time cursor

**Goal:** Show that the time cursor moves the boat along the track and the reading line follows.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`, so the plan and the time bar at the chart's lower
left are on screen. Open DevTools on its **Network** tab.

The data command makes the course and saved plan on the running stack; if it says the plan is
already loaded, the saved plan is still on the same leg.

1. **Open the saved plan and start at the beginning.** If the drawer is closed, press **Plan
   Results** to open it; then press **Open** on `san-juan-1025-plan — a sail change at a mark`
   under **Saved plans**, and set the **Time** slider to its left end (`start`). The chart fits the
   plan, the schedule is in the drawer, and the bar appears at the chart's lower left: a **Time**
   slider, the clock, `start` or `+n h n min`, the leg under the boat and the sail. With a saved plan
   open the wind, current, waves and ground-speed line and the note line under it are hidden, and the
   footer shows one plain line such as `Plan start 07:00 PST · Sat 7 Nov 2026` instead of the forecast
   steps and the shown-hour line (SCRUM-1498). The clock reads the start time, **−10 min** is disabled
   and **+10 min** is enabled.
2. **Drag from the start to the end.** The arrow walks the drawn line from the first mark to the last
   and turns at each corner; the leg label, sail and numbers change at the mark; the clock at the end
   reads the arrival time the schedule prints, and **+10 min** is disabled there. **−10 min** is
   disabled at the start.
3. **Match the row.** At any minute, the sail, wind, current and ground speed in the bar are the
   numbers on that leg's row in the schedule. That is the point of the cursor: one answer, two views.
4. **Fresh plan card and saved plan card.** With the saved plan open, the wind, current, waves and ground-speed line and the note line are hidden (SCRUM-1498). Open a fresh plan (plan the route): both lines show, and the note says the card shows the wind and current the plan read at the start of the leg the boat is on; the planner itself reads the weather along the track. Dragging fetches nothing; waves come from the conditions fetch, at the start mark. Without fetching conditions the waves row says `not fetched`. Fetch them, then the height walks between the report's hours and carries `ref. only`. A report whose cell was land shows `—`.
5. **Keyboard.** Tab to the slider and press the arrow keys: a minute a press, and the boat follows.
6. **The ribbon.** The last few readings are a faint dashed line with a dot at each sample, joined to
   the boat, so the trend along the leg is visible at a glance.
7. **Network.** In the open Network tab, drag: no request appears. The bar reads the plan
   (`docs/plan-timeline.md`), and a scrub must never fetch.
8. **The chart still edits.** A marker still drags, and a click on open water adds no mark —
   the bar covers only the lower left.

What the eyes settle here is the arrow's rotation, the ribbon's faintness and the bar's place over the
chart; the numbers, steps and units are covered by `apps/web/src/timeline.test.ts` and
`apps/web/src/PlanTimeline.test.tsx`.

## SCRUM-997 — the plan's numbers read the same twice

**Goal:** Show that the plan's numbers read the same after a reload and at each point of the clock.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version` (the committed weekend, no network), so the plan carries wind and current.
The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the
checkout and the page is a stop test and goes to triage. Then run `./dev data load small-clean-course`; the load
command prints the GPX path to choose in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set
**Start date** to 7 November 2026 and **Start time** to 10:00, press **Plan the route**. Press the **Plan Results** button at the top bar's right to show the schedule drawer.
Open DevTools on its **Network** tab.

>>> SCRUM-843 — the time cursor

1. **Match the row.** At any minute, the sail, wind, current and ground speed in the bar are the
   numbers on that leg's row in the schedule. That is the point of the cursor: one answer, two views.
2. **Network.** In the open Network tab, drag: no request appears. The bar reads the plan
   (`docs/plan-timeline.md`), and a scrub must never fetch.
3. **The clock at the end.** Drag the slider to the last minute: the clock reads the arrival time the
   schedule prints.

>>> SCRUM-892 — the planning modal's one column

4. **The bar.** With a course, a boat with its polar and a start time, the three ticks show a tick
   mark and **Plan the leg** is live. Clear the start time: the third tick empties, the button goes
   grey, and the sentence under the ticks says what is missing.

The number on the screen is the plan's own answer; that the bar and the row read one plan is covered
by `apps/web/src/timeline.test.ts` and `apps/web/src/PlanTimeline.test.tsx`.

## SCRUM-745, 788 and 819 together — five minutes

**Goal:** Show that the same GPX file imports once, asks about stored copies and keeps the mark edits.

**System setup:** `Imported from round-whidbey-2026-navionics-rte.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load round-whidbey-2026-navionics-rte`; the load command
prints the GPX path to choose in step 1.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**; the leg `Day one` holds the race. Choose `J/120 - Generic` in
**Boat and polar** and set **Start date** to today and **Start time** a few hours ahead so **Plan
the leg** is live. Leave **Plan Setup** open with an empty chart; step 1 imports the 20-mark
course.

Start on a leg with a race, so courses can be stored; the course is the file the load command
printed.

1. **Import it once.** Expect 20 markers, fitted into the view, and "Read 20 marks from the route."
   in the modal. Nothing floats in the chart's lower left (SCRUM-812).
2. **Import the same file again.** Expect the question "This leg already holds this course: 20
   marks · v1 · stored …", and then:
   - **Use the stored course** — the question goes, the marks stay, and nothing new appears in
     Available courses;
   - **Upload it again** — a second row does appear, with the same marks.
3. **Click a marker.** Expect a ring around it and a modal over the chart: Name, Latitude,
   Longitude, Course routing constraint, Comments, Move, Delete, Cancel, Save.
   - **edit, then Cancel**: nothing changes, and the marker's tooltip still carries the old name;
   - **edit, then Save**: every field is written at once and the modal closes;
   - **Escape** cancels the same way;
   - **drag** a marker: it moves, and no modal opens;
   - **click empty water**: exactly one mark is added, and no modal opens — the click that selected
     a marker must not also add one;
   - **Delete**: asks inside the dialog; **Keep WPnn** leaves the mark, **Yes, delete** removes it and
     the focus lands on the mark before it;
   - **Move**, then a click on the water: that mark is now there;
   - **delete down to one mark**: **Plan the leg** goes disabled, and no plan is posted. (That button
     is on the run page, in the panel with the three ticks — course, boat and polar, start time —
     under the chart. SCRUM-852)
4. **Read the symbols.** Keep to port or Keep to starboard makes the mark a **diamond** in that side's
   colour with a **P** or **S** badge; a comment alone makes it an amber **square**;
   everything else is the neutral **circle**. Add a comment to a constrained mark: it stays a diamond —
   the constraint wins — and the comment is still in its modal. Open any mark: its modal names all
   three, under the line that says what the mark reads as, and the chart's top-left box holds the
   **Weather glyphs** control alone.
5. **Round trip a constraint.** Set Keep to port, **Save**, plan the leg, then choose that
   course back from Available courses: Keep to port still shows. That is the path that had been
   silently nulled.

Open, and not this page's to report: a click outside the modal is swallowed rather than adding a waypoint
(the scrim is over the canvas, which is what closed SCRUM-825).

## SCRUM-1022 — the waypoint modal's Delete, Keep and Move

**Goal:** Show that Delete, Keep and Move in the waypoint modal ask once and leave the course as chosen.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar** and
set **Start date** to today and **Start time** a few hours ahead so **Plan the leg** is live. Press
**Done** to close **Plan Setup**, so the five marks are on the chart ready to edit.

>>> SCRUM-745, 788 and 819 together — five minutes

1. **Delete asks inside the dialog.** Click a mark and press **Delete**: the question opens inside
   the modal, not over the chart.
2. **Keep leaves the mark.** Press **Keep WPnn**: the mark stays where it was and its modal is as it
   was.
3. **Yes, delete removes it.** Press **Delete**, then **Yes, delete**: the mark goes, and the focus
   lands on the mark before it.
4. **Move puts the mark where you click.** Press **Move**, then click the water: that mark is now
   there, and no modal opens.
5. **Down to one mark.** Delete until one mark is left: **Plan the leg** goes disabled, and no plan
   is posted.
6. **The rest of the modal is unchanged.** Open any mark: the modal still holds Name, Latitude,
   Longitude, Course routing constraint, Comments, **Move**, **Delete**, **Cancel** and **Save**, and
   **Cancel** leaves the mark as it was.

## SCRUM-738 — the chart's conditions

**Goal:** Show that the conditions panel names its hour, place and source, and refuses honestly.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up` — the readout at `Now` needs live weather, which needs the
network. Do not use `./dev up --recorded`: the recording covers 7–8 November 2026 only and today's window is refused.
Course: `Imported from small-clean-course.gpx`: `./dev data load small-clean-course`. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the course
command printed (answer **Replace them** if asked), then close **Plan Setup**. Keep the
**Schedule** drawer closed and wait for the conditions readout at the chart's top right to show its
four rows. No plan is needed. Open DevTools on its **Network** tab.

The readout is the panel at the chart's **top right**, under the top bar. It reads the hour the
footer names — the bar along the bottom of the page, with the steps `Now`, `+2h`, `+4h`, `+6h`,
`+8h` and `+10h` and the line `Showing now — HH:MM local, at the chart's centre.` Leave **Route
planning** closed unless a step says to open it: none of this needs a plan.

**Before you start.** Run `./dev up`, open `http://localhost:5173/` and wait for the chart to paint.
The chart opens on the NOAA paper chart, drawn from tiles that come over the internet: the first
load can take a minute while they arrive, and until they do the water is blank. The readout's
**Try again** does not fill it — that button repeats the readout's own request, not the chart's. If
the chart is still blank after a minute, note how long it took and which requests the network tab
shows failing; a machine with no connection can still draw the course with the chart picker's
**No chart** row, which needs no tiles.

0. **The tiles.** While the chart's tiles are still coming, one line sits over the water, near the
   middle of the screen: `Loading chart tiles…`. It is not a control, it covers neither the readout at
   the top right nor the **Weather glyphs** box at the top left, and it goes when the chart has drawn.
   (SCRUM-890)

1. **The panel.** In the readout panel at the chart's top right, under the bar: `Conditions at HH:MM`,
   the place and its coordinates, then Wind, Current, Waves and Tide — each with a line under it
   naming the source, the mode and how many hours old the copy is. None of it needs a plan.
2. **The hour.** In the readout panel at the top right, the title names the clock rounded down to the
   whole hour plus the step, not the time in the app bar: at 21:23, `Now` reads `Conditions at 21:00`
   and `+2h` reads `Conditions at 23:00`. Under the title, one line says which step that hour comes
   from and the hour it counts from: at `Now`, `Start 21:00 · now`; at `+2h`, `Start 21:00 · +2h`.
   Press every step in the time bar at the bottom in turn: the footer line names the pressed button,
   and in the readout's line under the title, the start hour stays 21:00 — it is the hour the page
   opened on, not the clock. On an evening start, `+10h` falls on the next day: read the day and date
   in front, `Tue 10 Dec · start 21:00 · +10h`, and check the readout's title hour against the hour
   the footer names. Press `+2h`: the button is pressed, the footer reads `Showing +2h — 23:00 local,
   at the chart's centre.`, and the open Network tab shows one `/v1/conditions` call for that hour. Press
   `Now`: the button is pressed and the readout panel returns to the hour it opened in. (SCRUM-893)
3. **The place.** The readout names the start mark and its coordinates are that mark's. Open
   **Plan Setup**, choose a stored San Juan course, and press **Done**: the place becomes that
   course's first mark and the coordinates are its own. The readout follows the first mark while a
   course is on the chart.
4. **The values.** With the four rows showing in the readout, in the open Network tab find the
   `/v1/conditions` response for the hour in the readout's title, and compare one row of the readout
   with it: the sample nearest that hour is the number shown, in the unit the settings name. The
   waves read `ref. only` and the tide names Friday Harbor and MLLW.
5. **A refusal.** Stop the API alone: `docker compose -f compose.yaml -f compose.dev.yaml stop api`.
   The panel replaces the four rows with an alert that carries the sentence which answered, and
   **Try again**. Start it again with `docker compose -f compose.yaml -f compose.dev.yaml start api`,
   press **Try again**: the values come back in the readout for the same hour, and the open Network tab shows exactly one more `/v1/conditions` call.
6. **No overlap.** With the readout showing the four rows, check that it covers none of the
   **Weather glyphs** box at the top left or the attribution at the bottom right.
7. **The layers stay off.** Wind, Currents and the model selector are still disabled, and their
   titles name SCRUM-709 or the place search's SCRUM-737, and no control cites a ticket that is
   already Done: the model selector waits on the overlay control, and the plan's model is chosen on
   the **Start** card instead. (SCRUM-740)

## SCRUM-1018 — the conditions readout, hour by hour

**Goal:** Show that the conditions readout follows the hour the time bar names.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up` — the readout at `Now` needs live weather, which needs the
network. Do not use `./dev up --recorded`: the recording covers 7–8 November 2026 only and today's window is refused.
Course: `Imported from small-clean-course.gpx`: `./dev data load small-clean-course`. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the course
command printed (answer **Replace them** if asked), then close **Plan Setup**. Keep the
**Schedule** drawer closed and wait for the conditions readout at the chart's top right to show its
four rows. No plan is needed. Open DevTools on its **Network** tab.

>>> SCRUM-738 — the chart's conditions

1. **The panel.** In the readout panel at the chart's top right, under the bar: `Conditions at HH:MM`,
   the place and its coordinates, then Wind, Current, Waves and Tide — each with a line under it
   naming the source, the mode and how many hours old the copy is. None of it needs a plan.
2. **The hour.** In the readout panel at the top right, the title names the clock rounded down to the
   whole hour plus the step, not the time in the app bar: at 21:23, `Now` reads `Conditions at 21:00`
   and `+2h` reads `Conditions at 23:00`. Under the title, one line says which step that hour comes
   from and the hour it counts from: at `Now`, `Start 21:00 · now`; at `+2h`, `Start 21:00 · +2h`.
   Press every step in the time bar at the bottom in turn: the footer line names the pressed button,
   and in the readout's line under the title, the start hour stays 21:00 — it is the hour the page
   opened on, not the clock. On an evening start, `+10h` falls on the next day: read the day and date
   in front, `Tue 10 Dec · start 21:00 · +10h`, and check the readout's title hour against the hour
   the footer names. Press `+2h`: the button is pressed, the footer reads `Showing +2h — 23:00 local,
   at the chart's centre.`, and the open Network tab shows one `/v1/conditions` call for that hour. Press
   `Now`: the button is pressed and the readout panel returns to the hour it opened in. (SCRUM-893)
3. **The values.** With the four rows showing in the readout, in the open Network tab find the
   `/v1/conditions` response for the hour in the readout's title, and compare one row of the readout
   with it: the sample nearest that hour is the number shown, in the unit the settings name. The
   waves read `ref. only` and the tide names Friday Harbor and MLLW.

## SCRUM-1193 — the conditions readout when it cannot read

**Goal:** Show that a readout that cannot read says why and offers Try again.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded` (the recording stops at 8 November 2026, so
today's hour is refused). Course: `Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`. The
version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test
and goes to triage.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the course
command printed (answer **Replace them** if asked), then close **Plan Setup**. Keep the
**Schedule** drawer closed and wait for the alert at the chart's top right. No plan is needed. Open
DevTools on its **Network** tab.

1. **The alert.** The chart's top-right readout shows an alert and **Try again** instead of the
   four rows: write down the sentence it shows.
2. **Try again.** Press **Try again**: the open Network tab shows one more `/v1/conditions` call for the
   same hour and place, and the alert stays with the same sentence.

The alert's sentence and the retry are covered by `apps/web/src/RunPage.test.tsx` and
`apps/web/src/ChartReadout.test.tsx`; the eyes settle the alert's place and wording. Split from
SCRUM-738 and SCRUM-1018 in SCRUM-1193.

## SCRUM-1106 — the model and its data date on the plan

**Goal:** Show that the plan names its model and data date, on screen and on paper.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-conditions-2026-11-07; ./dev data load san-juan-offshore` — the first confirms the committed weekend is served (no network); the second prints the GPX path for `Imported from san-juan-offshore.gpx` once the stack runs.

**Initial app state:** Open the run page on 5173. Open DevTools on its **Network** tab and keep it
open, so it records the requests. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the course command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set
**Start date** to 7 November 2026 and **Start time** to 10:00. The page requests `/api/v1/conditions`
only when the course, the start or the model changes, not when **Plan the route** is pressed. If the
tab shows no such request, change **Start time** to another hour and back to 10:00 with DevTools
open. Press **Plan the route**. The window closes and the plan
and its conditions line are on screen.

1. **The model is named.**
   **Action:** In the **Schedule** window, read the conditions line under the heading **Schedule**, the line that starts `Wind and current:`. Then, in the open **Network** tab, right-click the `/api/v1/conditions` request for those hours, pick **Copy**, then **Copy response**, paste it into a file, and run `./dev check SCRUM-1106.1 <file>`.
   **Expected:** the line reads `Wind and current: NOAA HRRR (3 km) via Open-Meteo (archived, 3 km), retrieved <time>: wind <n> kn from <deg>°, current <n> kn setting <deg>°. Tide at <station>: <n> m. The model gives no data date.` Every line of the check reads `PASS`, and the values it prints are the ones the line shows. The wind, current and tide numbers depend on the hour and the place.
2. **The data date.**
   **Action:** Read the line from step 1 again: the line under the heading **Schedule** that starts `Wind and current:`.
   **Expected:** the line ends with one of two sentences: `Its data date is …` with the model's own run or data time, or `The model gives no data date.` With the recorded weekend and HRRR today the second one shows, because Open-Meteo publishes no run time. Write down which one you see.
3. **Not the time we asked.**
   **Action:** Compare the time after `retrieved` in the line with the `Date` header of the `/api/v1/conditions` request in the **Headers** tab, and with the race start.
   **Expected:** the time after `retrieved` is when you read the copy: the same date, hour and minute as the `Date` header. It is not the start of the race (7 November 2026, 10:00). If step 2 named a data date, that time is a different time from the time after `retrieved`, or it is the run the source published.
4. **The print agrees.**
   **Action:** In the Schedule window, press **Print the plan**, and in the print preview find the page that holds the **Schedule** heading and its conditions line `Wind and current:`.
   **Expected:** the printed line reads the same as the Schedule line on screen, including `The model gives no data date.` No line on the sheet calls the time after `retrieved` a data date.
5. **The conditions box agrees.**
   **Action:** Open **Plan Setup**, open **Tide and waves**, and find the line that starts `Recorded reading` (it starts `Live forecast` when the weather is live).
   **Expected:** it names `NOAA HRRR (3 km) via Open-Meteo`, then gives `The model gives no data date.` or a `Data date …` sentence.

The eyes settle the place of the sentence in the conditions line; the words are covered by
`apps/api/tests/test_api.py`, `apps/api/tests/test_pdf.py`, `apps/web/src/conditions.test.ts` and
`apps/web/src/RunPage.test.tsx`.

## SCRUM-892 — the planning modal's one column

**Goal:** Show that the planning modal reads as one column: the course list, the boat row and the readiness bar.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Leave **Plan Setup** open with the course on the
chart; no plan is needed.

Open **Plan Setup** with the chart on screen; none of this needs a plan.

1. **The parts.** In order: **Available courses**, **Boat and polar**, **Start**, and the bar with
   the three ticks. No **Course** panel, no **Add mark**, no SI/NOR pane, and no leg name in the
   heading.
2. **The list.** With two or more stored courses the list scrolls inside its own box, and every row
   reads its kind, its marks, its length and its version. Click a row: the whole row is the control,
   it takes the accent edge and a check, and the chart fits that course. **Delete** sits at the row's
   right and asks once.
3. **The hint.** Under the two buttons, one line: "Upload a GPX course to add marks. With a plan, click the water to add a waypoint." The line under
   **Available courses** carries the count and the length of the course on the chart.
4. **A file replaces the marks.** With marks drawn, import a `.gpx`: the modal asks "Replace the N
   marks on the chart?". **Keep them** leaves everything as it was; **Replace them** puts the file's
   marks up and stores them.
5. **The boat row.** The boat field is one type-ahead field: type `ol` and the list keeps the
   Olson 25, and Enter picks the first match. **Import polar** takes the focus to the polar
   import's file field. Narrow the window: the row wraps and the boat field and **Import polar**
   stay in reach (SCRUM-1094, SCRUM-1311).
6. **The bar.** With a course, a boat with its polar and a start time, the three ticks show a tick
   mark and **Plan the leg** is live. Clear the start time: the third tick empties, the button goes
   grey, and the sentence under the ticks says what is missing.

## SCRUM-993 — the planner, the check and a saved plan agree

**Goal:** Show that the planner, the route check and a saved plan report the same result.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set
**Start date** to today and **Start time** a few hours ahead, press **Plan the route**. Press the **Plan Results** button at the top bar's right to show the schedule drawer with
its **Saved plans** card. Open DevTools on its **Network** tab.

>>> SCRUM-892 — the planning modal's one column

1. **The parts.** In order: **Available courses**, **Boat and polar**, **Start**, and the bar with
   the three ticks. No **Course** panel, no **Add mark**, no SI/NOR pane, and no leg name in the
   heading.

>>> SCRUM-659 — the route check on the chart

2. **Press Check.** Press **Fetch/XHR**, type `validation` in **Filter**, press **Clear network log**
   (the circle with a slash), then press `Check`. One row appears with method `POST` and URL
   `/api/v1/legs/<leg>/validation`. Press it and open its **Payload** tab: it names the stored course
   (`course_id`) and the drawn marks (`positions`). On this course the `Route check` panel at the
   chart's upper left shows the verdict `No blocking findings and no warnings.` and lists no finding.

>>> SCRUM-839 — saved plans

3. **Save.** In the **Saved plans** card, in the **Plan name** field beside **Save this plan**, type
   `Saturday`. In the open Network tab press **Fetch/XHR**, type `saved` in **Filter**, press **Clear
   network log** (the circle with a slash), then press **Save this plan** in the page. One row appears
   with method `POST` and status `201`. Press it and open its **Payload** tab: `name` reads `Saturday`
   and `request` holds the plan's inputs. The new row appears in the **Saved plans** list marked
   `on screen`. Press **Clear network log**, then **Download GPX**: one row appears with method `GET`
   and URL `/api/v1/saved-plans/<id>/gpx` instead of a new plan POST.
4. **The three agree.** Reopen `Saturday` from **Saved plans**: its schedule holds the same marks and
   the same totals as the plan on screen, its check names the same verdict, and its export is the
   file it exported before the reopen.
5. **A finding is kept with the plan.** Import the land-crossing course, plan it, save it, then reopen
   it: the check still names land on the leg between West mark and East mark, and no row is lost.

The eyes settle that the three screens read the same course; the totals and the verdict are covered
by `apps/web/src/RunPage.test.tsx` and `apps/web/src/validation.test.ts`.

## SCRUM-1016 — the planner's one column, in order

**Goal:** Show that Plan Setup's cards stand in the agreed order.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Leave **Plan Setup** open with the course on the
chart; no plan is needed.

>>> SCRUM-892 — the planning modal's one column

1. **The parts.** In order: **Available courses**, **Boat and polar**, **Start**, and the bar with
   the three ticks. No **Course** panel, no **Add mark**, no SI/NOR pane, and no leg name in the
   heading.
2. **The list.** With two or more stored courses the list scrolls inside its own box, and every row
   reads its kind, its marks, its length and its version. Click a row: the whole row is the control,
   it takes the accent edge and a check, and the chart fits that course. **Delete** sits at the row's
   right and asks once.
3. **The hint.** Under the two buttons, one line: "Upload a GPX course to add marks. With a plan, click the water to add a waypoint." The line under
   **Available courses** carries the count and the length of the course on the chart.
4. **A file replaces the marks.** With marks drawn, import a `.gpx`: the modal asks "Replace the N
   marks on the chart?". **Keep them** leaves everything as it was; **Replace them** puts the file's
   marks up and stores them.
5. **The boat row.** The boat field is one type-ahead field: type `ol` and the list keeps the
   Olson 25, and Enter picks the first match. **Import polar** takes the focus to the polar
   import's file field. Narrow the window: the row wraps and the boat field and **Import polar**
   stay in reach (SCRUM-1094, SCRUM-1311).
6. **The bar.** With a course, a boat with its polar and a start time, the three ticks show a tick
   mark and **Plan the leg** is live. Clear the start time: the third tick empties, the button goes
   grey, and the sentence under the ticks says what is missing.

## SCRUM-759 — the rounding side steers the route

**Goal:** Show that a mark's rounding side steers the routed line, the check and the print.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load command
prints the GPX path to choose in the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course** and choose the path the data command
printed, answering **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar** and set
**Start date** to today and **Start time** a few hours ahead, so **Plan the route** is live; press
**Done** to close **Plan Setup**. No plan has been made yet. Open DevTools on its **Network** tab.

Plan a leg whose course has three or more marks. Open a middle mark on the chart, set **Course
routing constraint** to **Keep to port**, press **Save**, then **Plan the leg**.

1. **The line passes the mark.** It bends a few tens of metres off the mark rather than running
   through it, and it goes by on the side the constraint asks for: the mark sits on the boat's port
   side as it passes. The first leg ends and the second leg starts at that point. The schedule's
   warnings carry `<mark> must be left to port: the route rounds it 0.02 NM off the mark on that
   side, so the line passes it rather than through it`. (SCRUM-759)
2. **The other side.** Set the same mark to **Keep to starboard** and plan again: the line passes the
   mark on the other side, and the warning says starboard. Plan again with the first constraint and
   the line comes back: the same inputs give the same route.
3. **A mark with no side.** Leave another mark at no statement: no row and no sentence about it
   appears in the route check (SCRUM-1033). Most marks in a race state no side, and a list of them
   buried the marks that matter. Nothing claims such a mark was passed on either side.
4. **The marks that do carry a side.** The same panel lists the marks that do carry a side, in one
   sentence, each mark named once, and has no row for those marks (SCRUM-965).
5. **The route check agrees.** With the plan on screen press `Check` at the chart's upper left: no
   `rounding_side_mismatch` and no `mark_not_rounded` row for the constrained mark, and no red stretch
   at it.
6. **The saved run.** Read the run in the open Network tab or in **Saved plans**: `pins.route.roundings`
   names the mark, its side and the point it was rounded at.
7. **The export and the print.** The GPX, the CSV and the printed picture carry the same line, bent at
   the same point. The start and the finish mark are not bent round: a side stated for either appears
   as a warning and as the check's own finding.

Only the line's look and where the bend sits are browser facts; the geometry, the warnings and the pins
are covered by `apps/api/tests/test_routing.py` and `apps/api/tests/test_routing_api.py`.

## SCRUM-839 — saved plans

**Goal:** Show that a plan saves, reopens, renames and deletes as the list says.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`; keep the drawer open so the schedule and its
**Save this plan** field are on screen. Open DevTools on its **Network** tab.

Plan the sample course, then with the schedule open in the drawer:

1. **Save.** In the **Saved plans** card, in the **Plan name** field beside **Save this plan**, type
   `Saturday`. In the open Network tab press **Fetch/XHR**, type `saved` in **Filter**, press **Clear
   network log** (the circle with a slash), then press **Save this plan** in the page. One row appears
   with method `POST` and status `201`. Press it and open its **Payload** tab. Right-click the
   request, pick **Copy**, then **Copy request**, and paste it into a file. Run
   `./dev check SCRUM-839.1 <file>`: every line reads `PASS`, and the values it prints are the ones
   the request shows. The new row appears in the **Saved plans** list marked
   `on screen`. Press **Clear network log**, then **Download GPX**: one row appears with method `GET`
   and URL `/api/v1/saved-plans/<id>/gpx` instead of a new plan POST.
2. **A second save, unnamed.** Clear the name field and save again: the row is named `Plan <start>`
   in UTC, and the list is newest first.
3. **Reopen after an edit.** Close the drawer, change a mark or the wind, plan again, then open the
   first saved plan: its schedule and totals are the old numbers, its course is the one it was
   planned from, and its GPX is byte-identical to the file it exported before the edit.
4. **Rename.** Press **Rename** on a row, press **Rename it**: the name changes and the numbers stay. A name of
   only spaces is refused with the API's sentence.
5. **Delete.** Press **Delete**, check the row asks first, then **Delete it**: the row goes, the
   course list still holds the course it named, and a reload does not bring it back.

## SCRUM-999 — a saved plan keeps its own numbers

**Goal:** Show that a reopened saved plan shows the numbers it was saved with.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network for today's weather. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout
and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the
course and the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press the **Plan Results** button at the top
bar's right (the icon beside **Plan Setup**). Under **Saved plans**, open the card
`san-juan-1025-plan — a sail change at a mark`; keep the schedule drawer open. Open DevTools on its
**Network** tab.

>>> SCRUM-839 — saved plans

1. **Save.** In the **Saved plans** card, in the **Plan name** field beside **Save this plan**, type
   `Saturday`. In the open Network tab press **Fetch/XHR**, type `saved` in **Filter**, press **Clear
   network log** (the circle with a slash), then press **Save this plan** in the page. One row appears
   with method `POST` and status `201`. Press it and open its **Payload** tab. Right-click the
   request, pick **Copy**, then **Copy request**, and paste it into a file. Run
   `./dev check SCRUM-999.1 <file>`: every line reads `PASS`, and the values it prints are the ones
   the request shows. The new row appears in the **Saved plans** list marked
   `on screen`. Press **Clear network log**, then **Download GPX**: one row appears with method `GET`
   and URL `/api/v1/saved-plans/<id>/gpx` instead of a new plan POST.
2. **Reopen after an edit.** Close the drawer, change a mark or the wind, plan again, then open the
   first saved plan: its schedule and totals are the old numbers, its course is the one it was
   planned from, and its GPX is byte-identical to the file it exported before the edit.
3. **Rename.** Press **Rename** on a row, press **Rename it**: the name changes and the numbers stay. A name of
   only spaces is refused with the API's sentence.
4. **Delete.** Press **Delete**, check the row asks first, then **Delete it**: the row goes, the
   course list still holds the course it named, and a reload does not bring it back.

The eyes settle the row and the re-opened numbers; the store, the rename and the budget are covered by
`apps/web/src/RunPage.test.tsx` and `apps/api/tests/test_api.py`.

## SCRUM-659 — the route check on the chart

**Goal:** Show that the route check lists findings in order, marks them on the chart and keeps them after an edit.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-rounding-course`; the load command prints the GPX path
to choose in the page.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and save the race if the
**Race** card shows it unsaved. Under **Available courses**, press **Upload GPX**, then **Marks for course** and choose
the path the data command printed; if the page asks "Replace the N marks on the chart?", press
**Replace them**. The status line beside **Upload GPX**, then **Marks for course** reads `Read 6 marks from the route.`
— it is not a dialog. In **Available courses**, the new row `Imported from small-rounding-course.gpx`
is selected and marked **in use**; if it is not marked **in use**, click it once, and do not click a
row already marked **in use** because that clears the choice. Press **Done** to close Plan Setup and
count the 6 marks (`WP01` to `WP06`) on the chart; **Done** keeps the entries, while **Cancel**
restores the old state. Reopen Plan Setup, choose the boat and polar in **Boat and polar**, and set
the start date and time in **Start**. On this course the Start card shows the red warning `no
current-prediction station within 20 nm of 37.821, -122.448`, and its bottom line reads `No fetched conditions to show yet.` This is expected: the current-station table covers
Puget Sound and the San Juan Islands, not San Francisco Bay, so no start date or time clears it. It
does not block **Plan the route**: the route check runs first and its blocking findings stay on the
chart, but they do not stop the plan (SCRUM-1284). Open DevTools on its **Network** tab.

**Plan the route** runs the route check first and then sends the plan: a blocking finding no longer
stops the press, so the schedule opens with a gap for a leg the water blocks and the legs after it
estimated (SCRUM-1284, SCRUM-1105). Once an answer is back, `Route check` sits at the chart's upper
left, and its button reads **Check again**. Marks drawn but not stored are stored by the check
itself (SCRUM-885).

1. **Press Plan the route.** Press **Fetch/XHR**, type `validation` in **Filter**, press **Clear
   network log** (the circle with a slash), then press **Plan the route** once at the foot of Plan
   Setup: one row appears with method `POST` and URL `/api/v1/legs/<leg>/validation`. Press it and
   open its **Payload** tab. Right-click the request, pick **Copy**, then **Copy request**, and paste
   it into a file. Run `./dev check SCRUM-659.1 <file>`: every line reads `PASS`, and the values it
   prints are the ones the request shows. One press checks the whole
   course, not one mark per press, and each extra press adds one more validation request. Five
   blocking findings come back on the second leg across Alcatraz (four shoal crossings and one land
   crossing) and one warning. A `POST /api/v1/legs/<leg>/plans` follows and the schedule opens in the
   drawer with the leg across Alcatraz marked **Gap** and the legs after it **Estimated**, while Plan
   Setup closes. The `Route check` panel is at the chart's upper left, reads
   `5 blocking findings, 1 warning`, with a red marker at each blocking finding, the stretch of the
   line nearest them red instead of the route's orange, and the button reading **Check again**.
2. **Read the order.** Every blocking row comes before every warning, and each row names its waypoint,
   its level (`Blocking` / `Warning`), the API's code, its subject and its message word for word.
3. **Select from the list.** Press the warning row: the outline around the whole row in the panel
   gets an accent ring, the chart flies to that finding at zoom 12 or closer, and the finding's
   marker (× or !) gets the same ring. When the row names one waypoint, that mark is also selected
   and gets its own ring. Press the finding's own marker on the chart (the × or ! circle, not the
   waypoint mark): its row and the marker are ringed, and no waypoint is selected. Pressing a
   waypoint mark selects that waypoint and leaves the finding row as it was.
4. **Away and back.** Pan a mile away, then press the same row again: the chart returns. Pressing it
   twice in a row is two flights, not one.
5. **Edit a mark, after a check.** With the list on screen, drag or edit a mark: the report stays,
   the panel says *These findings describe the marks as they were checked*, and **Check again** is
   still enabled. Press **Check again**: the open Network tab shows one `POST
   /api/v1/legs/<leg>/courses` and then one `POST /api/v1/legs/<leg>/validation` for the new course
   id, the new answer replaces the list, and the stale line goes (SCRUM-885).
6. **The unchecked case.** Stop the stack, start the API with `CHART_DIR=/nonexistent` and
   `LAND_MASK_PATH=/nonexistent`, and press **Check again**: the verdict reads `Not checked against
   land`, the API's `land and shoal boundaries were not checked…` sentence sits under it, and nothing
   on the panel says the route is clear. `/health` names the chart as missing while that API runs.
7. **A refused check.** With the list on screen, stop the API with `./dev down` (or stop the host
   API). Press **Check again**: the panel shows the API's failure sentence, and the findings you
   already had stay, so the list being worked from is not lost. Start the API again (`./dev up`) and
   press **Check again**: a new answer replaces the list.
8. **The print.** With a plan on screen (import `small-clean-course.gpx`, select it in **Available
   courses**, and press **Plan the route**), print the plan: the panel is not on the sheet (it is
   `print:hidden`).

Only the markers' positions, the painted stretches and the flight are browser facts here; the order,
colours, verdicts, the unchecked sentence and the segment mapping are covered by
`apps/web/src/validation.test.ts`, `ValidationPanel.test.tsx` and `RunPage.test.tsx`.

## SCRUM-1004 — the route check names what blocks a leg

**Goal:** Show that each route check row names its waypoint and the blocker behind it.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-rounding-course`; the load command prints the GPX path
to choose in the page.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and save the race if the
**Race** card shows it unsaved. Under **Available courses**, press **Upload GPX**, then **Marks for course** and choose
the path the data command printed; if the page asks "Replace the N marks on the chart?", press
**Replace them**. Press **Done** to close Plan Setup, then reopen it, choose the boat and polar in
**Boat and polar**, and set the start date and time in **Start** (the Start card shows the red
warning `no current-prediction station within 20 nm of 37.821, -122.448`; it does not block **Plan
the route**). Open DevTools on its **Network** tab.

>>> SCRUM-659 — the route check on the chart

1. **Press Plan the route.** Press **Fetch/XHR**, type `validation` in **Filter**, press **Clear
   network log** (the circle with a slash), then press **Plan the route** once: one row appears with
   method `POST` and URL `/api/v1/legs/<leg>/validation`. Press it and open its **Payload** tab.
   Right-click the request, pick **Copy**, then **Copy request**, and paste it into a file. Run
   `./dev check SCRUM-1004.1 <file>`: every line reads `PASS`, and the values it prints are the ones
   the request shows. A marker appears at each finding's own latitude and longitude. One press
   checks the whole course, not one mark per press, and each extra press
   adds one more validation request. On the second leg across Alcatraz, five blocking findings come
   back (four shoal crossings and one land crossing), each with a red marker and the stretch of the
   line nearest it red instead of the route's orange, plus one warning. A `POST
   /api/v1/legs/<leg>/plans` follows and the schedule opens in the drawer with the leg across
   Alcatraz marked **Gap** and the legs after it **Estimated**. The `Route check` panel is at the
   chart's upper left, reads `5 blocking findings, 1 warning`, and its button reads **Check again**.
2. **Read the order.** Every blocking row comes before every warning, and each row names its
   waypoint, its level (`Blocking` / `Warning`), the API's code, its subject and its message word for
   word.
3. **Select the warning row.** Press the warning row: the outline around the whole row in the panel
   gets an accent ring, the chart flies to that finding at zoom 12 or closer, and the finding's
   marker (× or !) gets the same ring. When the row names one waypoint, that mark is also selected
   and gets its own ring. Press the finding's own marker on the chart (the × or ! circle, not the
   waypoint mark): its row and the marker are ringed, and no waypoint is selected. Pressing a
   waypoint mark selects that waypoint and leaves the finding row as it was.
4. **The blocker it names.** The four shoal rows name one of the chart shoals (`NOAA ENC US5OAKFG
   depth area 3.6-5.4 m` or `NOAA ENC US5OAKFG depth area 0-3.6 m`) and their message reads `the
   route crosses shoal at …`; the land row names the OpenStreetMap coastline way and its message
   reads `the route crosses land at …`. No other code or subject appears among the blocking rows.

The eyes settle the marker's place and the red stretch; the order, the codes and the segment mapping
are covered by `apps/web/src/validation.test.ts`, `ValidationPanel.test.tsx` and
`RunPage.test.tsx`.

## SCRUM-817 — the copyable version

**Goal:** Show that the version on the page copies as the served build.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** none — a fresh run page on 5173 with the chart on screen and the **Feedback**
link at the right of the top bar.

Open the feedback panel and press **Copy version** in the bar below the form, next to **Copy for
chat or a ticket:**. Paste somewhere: the block starts `Sailboat race routing v<version>-<hash>` and
is the same block the footer's version button copies (SCRUM-1091). After filing, the copy bar is gone
with the form, and the panel shows the answer that replaced it. (The dial-size stepper this check
used to name is not in this app: SCRUM-852 removed the clause.)

## SCRUM-1002 — the copy button gives the served version

**Goal:** Show that the copied version carries the hash the server reports.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. If the **Race** card
shows and no race is saved, press **Save the race** in it, below **Boat and polar** (the defaults
are fine); the **Available courses** list then appears. Press **Upload GPX**, then **Marks for course**, choose the
path the data command printed, answer **Replace them** if asked, and wait for the marks. Press
**Done** so the course is on the chart. No plan is needed. Press the **Feedback** link at the right
of the top bar to open the panel.

>>> SCRUM-817 — the copyable version

1. **The paste.** Press **Copy version** in the bar below the form, next to **Copy for chat or a
   ticket:**, and paste somewhere: the first line reads `Sailboat race routing v<version>-<hash>`,
   then Page, Viewport, Timezone, Browser, State, Boat, Plan inputs and Chart lines; the version is
   the one in `VERSION` and the hash is the served short hash.
2. **The hash is the served one.** `./dev version` prints the version in `VERSION`, the one the page's
   footer reads on 5173 and the checkout's short hash; the paste names the same version and the same
   hash. A paste naming any other commit is the finding.
3. **The bar goes with the form.** Type a subject in **Subject** and a comment in **What happened?**,
   press **Send**, and wait: the panel shows **Thank you** and `Your feedback has been logged.`, and
   the copy bar is gone with the form.

## SCRUM-1020 — the version appears once, in the footer

**Goal:** Show that the page shows its version once, in the footer.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the course path for the page to import.

**Initial app state:** Open the run page on 5173. On a fresh store there is no race and the store
seeds three boats, each with its class table: in **Plan Setup**, press **Save the race** in the
**Race** card below **Boat and polar** (the defaults are fine), press **Upload GPX**, then **Marks for course**,
choose the printed file, and wait for the marks. If the race and course are already on the chart,
skip that setup. If **Plan Setup** is still open, press **Done**.

1. **One version on screen.** The top bar carries no version (`v<version>-<hash>` is absent), and the
   footer shows one version button (`v<version>-<hash>`) that matches `./dev version`.
2. **The feedback path keeps it.** Press the speech-bubble icon at the right of the top bar to open
   **Feedback**, press **Close**, and the single version is still in the footer, with none in the top
   bar.

## SCRUM-812 — the chart's lower left

**Goal:** Show that the chart's lower-left controls and legend read cleanly.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and leave the chart on screen
with **Upload GPX**, then **Marks for course** offered.

Nothing floats there any more. The import's own message and the numbered markers are the whole story;
a mark's name belongs to its modal now.

## Depth coverage on the run page (SCRUM-880)

**Goal:** Show that a course outside the recorded depth boxes offers to record its own water depth.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the
page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then
run `./dev data load small-rounding-course`; the load prints the path or files to choose in the page. Keep a terminal
in the repository root for the depth request the steps name.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
printed path (answer **Replace them** if asked), open **Plan Setup**, choose `J/120 - Generic` in
**Boat and polar**, leave **Start** at today's date and 10:00, press **Plan the route**.

- Fresh stack on the sample course (San Francisco Bay): the planning modal shows no depth notice.
- Import or draw a course with a mark outside both boxes (for example round Vancouver Island): the
  notice says water depth is not checked and names San Francisco Bay and San Juan Islands as the
  recorded water.
- **How to get a recording** opens the three steps; **Copy the request** puts a sentence naming the
  race and the course's four bounds on the clipboard and says "Request copied." The page needs
  HTTPS or `localhost` for the clipboard, as any browser copy does.
- `GET /v1/depth` with the bundled asset: `available: true`, three boxes, `retrieved_at 2026-12-09`,
  and each box naming its own day (San Francisco Bay and the San Juan Islands 2026-12-08, Admiralty
  Inlet and Puget Sound 2026-12-09).
  With `DEPTH_MASK_PATH` pointing at a missing file, `available: false` and no boxes, and the page
  says the grid could not be read.
- A plan on the uncovered course still runs, and its warnings still say depth was not checked.

## SCRUM-895 — a course that carries its rounding sides

**Goal:** Show that a course file's rounding sides load, draw and survive a store round trip.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the course path for the page to
import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and leave the chart on screen
with **Upload GPX**, then **Marks for course** offered.

Run `./dev up`, open `http://localhost:5173/`, open **Plan Setup**, then **Upload GPX**, then **Marks for course**
→ `apps/web/src/fixtures/gpx/2026-RTC-NOR-SI-course-day1.gpx`, with **replace them with the file**.
The chart fits the course.

1. **The count.** The line under the control reads `Read 12 marks from the route. 9 marks took their
   rounding side from their note; check them on the chart.` and the numbered markers run `WP01` to
   `WP12`.
2. **The shapes.** Nine marks are diamonds with an **S** badge — `WP02` to `WP08`, then `WP10` and
   `WP11` — while `WP01` (Start - Lydia Shoal), `WP09` (Iceberg Point) and `WP12` (Finish - Mosquito
   Pass) are neutral circles. A diamond with a badge is a constraint, not a comment.
3. **The modal.** Open `WP02` (Blakely Island): it reads as keep to starboard and its **Comments**
   hold the same sentence. Open `WP09` (Iceberg Point): a circle, and its comment holds the
   short-course line and its longitude, which is a time to log rather than a side to round. A note
   was kept, not consumed.
4. **The day 2 course.** Import `2026-RTC-NOR-SI-course-day2.gpx`: `Read 14 marks from the route. 11
   marks took their rounding side from their note`, `WP01` (Start - Battleship Island), `WP07` (Patos
   Lighthouse) and `WP14` (Finish - Lydia Shoal) are circles, and the other eleven are **S** diamonds.
5. **Both sides.** Copy the file and put `<cmt>leave it to port or to starboard</cmt>` on one mark,
   then import the copy: that mark is a circle, and the line names it — `1 mark names both port and
   starboard, so no rounding side was set: WPnn`.
6. **A note with no side.** Import `marks-only-wpt.gpx`: `WP01` is a **P** diamond, `WP03` an **S**
   diamond, and the marks whose notes say nothing else are circles or amber squares.
7. **A stored round trip.** Plan the leg, then choose the imported course back from **Available
   courses**: the diamonds and their badges are still there.
8. **What the route does, expected.** Plan the leg: the route does not yet bend round a constrained
   island, because `app/routing.py` ignores rounding sides until SCRUM-759. This step records the
   present behaviour; it is not a failure of this change.

## SCRUM-842 — the crew's choice of forecast model

**Goal:** Show that a crew's model pick is used, named in the plan and can return to automatic.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded` for steps 1 to 4 and 6, with no network; step 5
restarts the stack live with `./dev up` (needs the network) as the step says. Course:
`Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the path the course command printed, answering **Replace them** if asked, press **Save the race** in the **Race** card, choose `J/120 -
Generic` in **Boat and polar**, and set **Start** to 7 November 2026, 10:00. Leave **Plan Setup**
open on the **Start** card with the course on the chart.

The choice is on the **Start** card, under **Plan Setup**. The contract it obeys is
[weather-sources.md](weather-sources.md), in its section on the crew's choice of model; what follows
is what the card must show. Start with a course on the chart, so a pick has something to fetch for.

1. **The list.** **Forecast model** reads `Automatic — HRRR, then GFS` first, then one row for each
   model `GET /v1/forecast-models` returns, each by its own label. Under the select, the automatic
   sentence: fetched wind comes from the first model that answers, and choosing one asks it alone and
   records which it was.
2. **The explanation follows the pick.** Choose a model: the line under the select names that model's
   area, its grid in kilometres, how often a new run comes and how many days ahead it forecasts. It
   does not keep the automatic sentence.
3. **A pick fetches at once.** Change the model with a course on the chart: one `GET /v1/conditions`
   request carrying `model=<id>` appears, and the line under **Fetch wind and current** ends
   `…; the crew chose this model rather than the planner's own chain`.
4. **The choice is in the plan.** Plan the leg: the same sentence is in the schedule's warnings, in
   the exported GPX's description and on the printed sheet, and `conditions_source.model` in the plan
   JSON names the id. A plan made on the automatic chain carries none of it.
5. **A refusal names the model.** Restart the stack live with `./dev up` (needs the network). Set the
   start date about five days ahead with HRRR chosen and fetch: the error names HRRR and says it
   cannot serve that window — HRRR forecasts 48 h — and no GFS numbers appear in its place. Choose
   GFS for the same window: it answers.
6. **Back to automatic.** Choose `Automatic — HRRR, then GFS` and fetch: the numbers come back and no
   sentence claims a choice.

What the eyes settle is the list's order and wording, the explanation under it and where the chosen
model's sentence shows up afterwards. The query, the refusals and the recording are covered by
`apps/api/tests/test_weather.py` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-916 — the short course, for the check and the route

**Goal:** Show that the short rounding course teaches chords, the routed line and rounding sides.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-rounding-course`; the load prints the course path for
the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in
**Boat and polar**, set **Start** to today's date, 10:00, and leave **Plan Setup** open with the
chart on screen. Import the course on the chart with **Upload GPX**, then **Marks for course** when step 1 starts.

`small-rounding-course.gpx` from `apps/web/src/fixtures/gpx` is the course to use when the 20-mark
Round Whidbey course is too slow: six marks, 4.79 nm, all in water the depth grid records, with its
second leg drawn straight across Alcatraz and across a charted shoal. Import it and plan it.

1. **The import.** Six markers, fitted to the chart, and "Read 6 marks from the route." in the modal.
   The four marks that carry a description keep it as the mark's comment.
2. **The routed line.** Press **Plan the route** (the plan always routes over the water; there is no
   Route along the water box, SCRUM-1465). The line bends round the island, and the route check
   reports **one blocking finding**: `crosses_shoal` on the 0–5.4 m area the 1 km depth grid
   cannot resolve. The plan is five legs and 48 minutes at six knots, 4.83 nm; on 2026-12-09 the router
   solved it in 0.06 s, which is why this course exists.
3. **The rounding sides the file states.** `Alcatraz West` says "leave the island to starboard" and
   `Alcatraz East` says "leave the island to port", and the import reads each as the mark's rounding
   side (SCRUM-895). With both, the plan is 4.83 nm; with neither it is 4.79 nm, so the sides moved the
   line. Open **Alcatraz West**, set **Keep to port**, and plan: the line moves to the other side of
   that mark, and the check reports no wrong-side finding either way — the route is moved to the side
   the mark states (SCRUM-759).
5. **The print.** Print the plan: six marks fit one sheet, with nothing clipped.

The plan time in step 3 was measured on the API with a flat six-knot polar and one held wind reading;
the number a slower machine gives is larger, and any value over ten seconds means the course has
stopped being short.

## SCRUM-911 — the planning modal's pinned bar

**Goal:** Show that Plan Setup's pinned bar stays in view while the body scrolls.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-rounding-course`; the load prints the course path for
the page to import.

**Initial app state:** Open the run page on 5173 at 1280×800 (run the section again at 1772×1700).
Press **Plan Setup**, press **Upload GPX**, then **Marks for course** and choose the path the load command printed
(answer **Replace them** if asked), press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set **Start**
to today and a few hours ahead. Leave **Plan Setup** open with the course on the chart and the modal
scrolled to the top.

Open **Plan Setup** with the chart on screen. This is a layout check, so the window size is part
of it: run it once at 1280×800 and once at 1772×1700.

1. **The bar is on screen.** The three ticks and **Plan the leg** sit in a bar above **Cancel** and
   **Done**, and they are visible without scrolling, at both window sizes.
2. **The body scrolls, the bar does not.** Scroll the modal's body to the bottom: the heading, the
   bar and the footer stay where they are, and only the panels move.
3. **The depth notice is just above the bar.** Drag one mark well outside the recorded depth boxes:
   the notice says water depth is not checked, and it is the last thing in the scroll, directly above
   the bar, not pinned. Drag the mark back inside: the notice goes.
4. **The sentence stays with the button.** Clear the start time: the line that says what is missing
   is in the bar under the ticks, not left behind in the scroll.
5. **The hint.** Under **Upload GPX**, then **Marks for course**, one line: "Upload a GPX course to add marks. With a plan, click the water to add a waypoint." It no
   longer mentions clicking a mark to edit it.

What the eyes settle is the position of the bar and the scroll. That the bar is outside the scrolling
body is covered by `apps/web/src/PlanningModal.test.tsx` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-921 — the chart draws the line the router solved

**Goal:** Show that the chart draws the routed line, the boat walks it and Print carries it.

**System setup:** `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-rounding-course`; the load prints the course path for
the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in
**Boat and polar**, and set **Start** to today's date, 10:00. Import the course on the chart with
**Upload GPX**, then **Marks for course** when step 1 starts, and leave **Plan Setup** open.

Use `small-rounding-course.gpx` (SCRUM-916): six marks, and its second leg is drawn straight across
Alcatraz. Start with a boat and a polar, so the leg can be planned.

1. **The routed line.** Import the file and press **Plan the route**. The plan always routes over
   the water (SCRUM-1465): there is no Route along the water box. The chart draws a line that bends
   round the island; it does not cross the land.
2. **The boat walks it.** Drag the time cursor to the middle of the plan. The boat sits on the routed
   line and its arrow follows the segment it is on. The track, marks and waypoints show on every
   leg, including legs between marks.
3. **The print.** Print the plan: the picture carries the same line as the screen.

What the eyes settle is the line and the boat on it. That the plan carries the points and the walk
uses them is covered by `apps/api/tests/test_routing_api.py` and `apps/web/src/timeline.test.ts`.

## SCRUM-912 — the mark's shape and the modal's order

**Goal:** Show that the mark shapes and the waypoint modal's fields stand in the agreed order.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to today's date, 10:00, press **Plan the route**.

Open a course with a few marks on the chart, at chart size.

1. **The shapes are swapped.** On the chart, Keep to port or Keep to starboard is now a **diamond**
   in that side's colour with a **P** or **S** badge; a comment alone is an amber **square**; neither
   is the neutral **circle**. Open a mark's modal: its key names the same three.
2. **The band reads.** The colour band round each shape is visibly thicker than before, and the P or S
   badge is readable without zooming in.
3. **The modal's order.** Open a mark: **Name**, then **Course routing constraint**, then **Latitude**
   and **Longitude**, then **Comments**.
4. **The default.** A mark with no side opens with the constraint set to **Rounding (either side)**, and
   saving it that way leaves it unconstrained.
5. **The print.** Print the plan: the picture's shapes and the marks table show the same swap, and the
   P or S is still readable on paper.

What the eyes settle is the shapes at chart size and the order of the modal's fields. That the symbol
and the key come from one rule, and that the fields are in that order, is covered by
`apps/web/src/markSymbol.test.ts` and `apps/web/src/MarkModal.test.tsx`.

## SCRUM-848 — the side's letter on the side it names

**Goal:** Show that the P and S letters sit on the side they name and print the same way.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to today's date, 10:00, press **Plan the route**.
Leave the chart at its default view.

Import a course whose notes name sides (for example `2026-RTC-NOR-SI-course-day1.gpx`) and look at the
marks at chart size.

1. **P is on the left.** A mark kept to port carries its **P** at the mark's left edge, not at its
   bottom right.
2. **S is on the right.** A mark kept to starboard carries its **S** at the mark's right edge.
3. **The letters stay upright.** On a diamond the frame turns 45 degrees and the letter does not: it
   reads level, on the side it names.
4. **The print agrees.** Print the plan: in the picture, and in the marks table's **Constraint**
   column, the P or S is the side the mark has.

What the eyes settle is where the letter sits. That the rule behind it is P left and S right is
covered by `apps/web/src/markSymbol.test.ts`.

## SCRUM-1017 — the P or S sits on the side it names

**Goal:** Show that the P or S letter sits on the side it names, upright, on screen and on paper.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to today's date, 10:00, press **Plan the route**.
Leave the chart at its default view.

>>> SCRUM-848 — the side's letter on the side it names

1. **P is on the left.** A mark kept to port carries its **P** at the mark's left edge, not at its
   bottom right.
2. **S is on the right.** A mark kept to starboard carries its **S** at the mark's right edge.
3. **The letters stay upright.** On a diamond the frame turns 45 degrees and the letter does not: it
   reads level, on the side it names.
4. **The print agrees.** Print the plan: in the picture, and in the marks table's **Constraint**
   column, the P or S is the side the mark has.

What the eyes settle is where the letter sits. That the rule behind it is P left and S right is
covered by `apps/web/src/markSymbol.test.ts`.

## SCRUM-867 — the sail plan a leg flies

**Goal:** Show that each leg names its sail the same way on screen, in the files and on paper.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version` (the recorded weekend, no network needed). The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load san-juan-offshore`; the load prints the course path for the page to
import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to 7 November 2026, 10:00, press **Plan the route**. Press the **Plan Results** button in the top bar to open the schedule drawer.

Plan a leg with the stock J/120 and a course that runs both upwind and downwind.

1. **Upwind.** A leg inside 52° TWA reads `Main + Genoa 1` in the schedule drawer. No leg reads
   `Mainsail` alone.
2. **Downwind.** A leg at 120–180° reads `Main + Spinnaker light`, or the kite that wind speed calls
   for.
3. **A boat with fewer sails.** A boat whose inventory holds Mainsail, Genoa 2 and Genoa 3 plans its
   upwind leg as `Main + Genoa 2`. A boat carrying only a main plans that leg as `Main` and is not
   refused.
4. **The same string everywhere.** The CSV's sail column and its start row, both PDF tables (the
   cockpit sheet's Sail column and the segment sail plan) and the time cursor's Sail reading name the
   same plan for the same leg.
5. **The change still earns its place.** A leg whose plan changes carries the PDF's change mark and
   the schedule's sail reading changes at that mark, not before.
6. **A table that names a sail the boat lacks** is accepted, and the leg warns (SCRUM-976, below).

What the eyes settle is the string on the screen and on the sheet. That the plan is formatted once and
that the upwind band names the biggest headsail carried is covered by
`apps/api/tests/test_evaluate.py`.

## SCRUM-976 — a plan never stops for a sail the boat does not carry

**Goal:** Show that a leg flies the nearest sail the boat carries and says so in both sentences.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. Start with a fresh store: `./dev down -v; ./dev up --recorded`; no network needed. The version check passes (`./dev version` agrees with the page footer
and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose `Imported from san-juan-offshore.gpx` (answer **Replace them** if asked), and leave
**Plan Setup** open with the course on the chart.

1. **Make the boat.** In the boat card, choose the J/120, press **Edit boat**, and change **Sail
   inventory** to `Mainsail, J1, J2`. Press **Save the changes**: the row still reads `J/120 - Generic`
   and the plan reads those three sails. ✅ / ❌ / ⚠️
2. **Pick the hour.** In **Start**, keep the date and set the start time to an hour the readout above
   the chart shows at 26 kt or more. The readout names the hour's wind at the first mark, so the hour
   is chosen on that number, not on a guess. ✅ / ❌ / ⚠️

3. **No refusal.** The plan is made. No leg is missing and no 422 names a sail.
4. **The sail the leg flies.** The run's row reads `Main + Spinnaker medium` — the nearest kite the boat
   has, not the heavy one the wind calls for.
5. **Both sentences.** The leg's warnings, in the schedule drawer and in the plan's list, read
   `this leg flies Spinnaker medium instead of Spinnaker heavy, which is not in the boat's inventory`
   and `the wind is 26 kt, past the 20 kt design range of Spinnaker medium`.
6. **The files.** The CSV's warnings strip, the GPX's description and both PDF tables carry the same
   two sentences, and the cockpit sheet marks the leg with its `!`.
7. **A crew table.** Paste a crossover table naming `Code zero` for a boat without one: the plan is
   made and the leg says `Code zero` is not in the boat's inventory.
8. **No new noise.** A boat that does carry the heavy kite plans the same run as
   `Main + Spinnaker heavy` with neither sentence.

The eyes check the two sentences on the screen and on the sheet; the choice of the nearest sail, the
design range and the acceptance of a crew table are covered by `apps/api/tests/test_evaluate.py` and
`apps/api/tests/test_api.py`.

## SCRUM-973 — a store kept from before a change

**Goal:** Show that a store from an older build opens and keeps its boats and tables.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`; no network needed. Keep a terminal in the
repository root on the branch under test, with the store the build before this one left on the stack's volume (step 1
builds it). The version check passes (`./dev version` agrees with the page footer and the checkout); a version
mismatch is a stop test and goes to triage.

**Initial app state:** none — no page state is needed before step 1; the run page opens on the old
store when the new build starts.

1. **Make the old store.** In a terminal, run `git stash; git switch develop; git log --oneline -1; ./dev down -v; ./dev up --recorded`: the run page opens on
   a fresh store of the build before the change. Add a boat (`Margaret II`, `J/120`) and upload a table
   on it, so the store holds a boat with its own numbers. Stop the stack with `./dev down`. ✅ / ❌ / ⚠️
2. **Come back to the change.** `git switch <branch-under-test>; ./dev up --recorded`. The
   stack starts on the store the old build left, and the startup says nothing about a failure. ✅ / ❌ / ⚠️
3. **The boat is still there.** The boat list holds `Margaret II`, with the table you uploaded and its
   own source line. Nothing was replaced by a shipped table. ✅ / ❌ / ⚠️
4. **A moved table names its hull.** If the boat's table differed from its class's, the boat now reads
   `J/120 (Margaret II)` as its hull, and the class hull keeps the shipped table: **Add boat** still
   offers `J/120`, and this boat keeps its own numbers. ✅ / ❌ / ⚠️
5. **The class's table is untouched.** Choose a J/120 you saved after the change and press **Plan the
   route**: the plan reads the class table, not `Margaret II`'s. ✅ / ❌ / ⚠️

The migration itself is covered by `apps/api/tests/test_upgrade.py`; this section is the store a crew
really keeps, which no test can hold.

## SCRUM-969 — the station table's bins

**Goal:** Show that the station table publishes the hourly tide bins the page reads.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`; no network needed. Keep a terminal in the
repository root for the curl request in step 1. The version check passes (`./dev version` agrees with the page footer
and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose `Imported from san-juan-offshore.gpx` (answer **Replace them** if asked), press **Save the race** in the **Race** card, choose `J/120 -
Generic` in **Boat and polar**, and set **Start** to 7 November 2026, 10:00. Leave **Plan Setup**
open with the course on the chart.

1. **The bins the service publishes.** In a terminal, `curl -s http://localhost:8000/v1/tide-stations |
   head -c 400`, or read the API's own answer for the leg: every station in the table names a bin the
   service lists, and `Deception Pass` carries the bin CO-OPS publishes for it, not a made-up one.
   ✅ / ❌ / ⚠️
2. **The tide list is hourly and marked.** On the panel below **Start**, the tide rows are one per hour
   and the high and low waters are marked. ✅ / ❌ / ⚠️

The table and the bins are covered by `apps/api/tests/test_tide.py`; this section is the answer the
service really gives.

## SCRUM-680 — the version a report copies

**Goal:** Show that the Feedback copy button copies the served version and confirms it.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the course path for the page to import.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
printed path (answer **Replace them** if asked). Close any modal so the chart is on screen and the
right end of the footer shows the build.

With the chart on screen and no modal open, look at the right end of the footer.

1. **The button.** It reads `v<version>-<hash>`, the version the page serves and its commit, matching
   the build the header's stamp names.
2. **The copy.** Click it and paste somewhere: the block starts `Sailboat race routing v…`, then
   `Page:`, `Viewport:`, `Timezone:`, `Browser:`, `State:`, `Boat:`, `Plan inputs:` and `Chart:`
   lines. No blank lines and nothing truncated. The same block is what **Feedback** copies
   (SCRUM-1091).
3. **The acknowledgement.** The button's own label reads "version info copied to clipboard" for about
   two seconds, and then goes back to the build.

What the eyes settle is the button's words and the block it pastes. That the block is built from one
formatter is covered by `apps/web/src/versionInfo.test.ts`, and that the footer copies it by
`apps/web/src/App.test.tsx`.

## SCRUM-849 — a mark's hover text matches its modal

**Goal:** Show that a mark's hover text matches its modal, for the mouse and the keyboard.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
printed path (answer **Replace them** if asked), and leave the chart at its default view with a
pointer free to hover a mark.

Hover a mark on the chart, then click it. Do this for a plain mark, a kept-to-port mark and a
commented mark.

1. **It sits on its mark.** The box appears just above the mark it names and does not cover another
   mark. The browser's own grey tooltip is gone.
2. **The same three facts.** The heading is the frame and the name the modal's name field shows, the
   second line is the side the modal's constraint select shows, and the third line is the latitude
   and longitude the modal's two fields show.
3. **One mark at a time.** Move between two marks close together: each tooltip names the mark under
   the pointer, not its neighbour.
4. **The keyboard gets it too.** Tab to a mark: the same box appears while the mark has focus.

## SCRUM-862 — a leg's warning wraps

**Goal:** Show that a long leg warning wraps inside its row without leaving its leg.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load san-juan-offshore`; the load prints the course path for the page to
import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to an hour that gives a leg a long warning, press **Plan the route**.
Press the **Plan Results** button in the top bar to open the schedule drawer,
and drag its edge narrow.

Plan a leg whose warning is long: an upwind leg inside the polar's edge, or a start time outside the
posted series. Open the schedule drawer and make it narrow.

1. **The whole sentence.** The red note under its leg wraps onto several lines and every word is
   there. Nothing runs off the drawer's edge and nothing is cut at the last column.
2. **The row stays with its leg.** The note sits under the leg it names, not at the bottom of the
   table.
3. **The course warnings wrap too.** A long course warning above the table wraps the same way.

What the eyes settle is the wrap at a narrow drawer. The text itself is asserted by
`apps/web/src/Schedule.test.tsx`; the layout is not, because jsdom has none.

## SCRUM-909 — the printed plan draws the chart's own symbols

**Goal:** Show that the printed plan draws the chart's own mark shapes and weather glyphs.

**System setup:** `Imported from 2026-RTC-NOR-SI-course-day1.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load 2026-RTC-NOR-SI-course-day1`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat
and polar**, set **Start** to today's date, 10:00, press **Plan the route**. The plan is on the chart and the export row holds **Print**.

Plan a course with four marks: one plain, one kept to port, one kept to starboard and one with a
comment. Print the plan (`Print` in the export row) and put the paper beside the screen.

1. **The same shapes.** The plain mark is a circle on both, a kept-to mark is a diamond with P or S on
   both, and the commented mark is a square on both. No chevron stands where a mark should be.
2. **The weather glyph is off the mark.** Each wind barb and current chevron sits up and to the right
   of its mark, not on top of it, so the mark's outline and letter are readable.
3. **A mark reads over the chart.** Where a glyph or a chart line runs behind a mark, a thin white
   ring keeps the mark's black outline clean.

## SCRUM-908 — a route check row names its waypoint, and keeps the evidence behind Why

**Goal:** Show that each route check row names its waypoint and keeps the evidence behind Why.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load small-land-crossing-course`; the load prints the
course path for the page to import.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the printed path (answer **Replace them** if asked), and create a race in the **Race**
card if the leg has none. Press **Done**, and keep the
`Route check` panel at the chart's upper left on screen.

Plan a route that crosses land more than once, then press `Check` at the chart's upper left.

1. **The line under the heading.** It reads `Checked on the marks on screen. A mark change needs Check
   again.` Move a mark: the line stays, and the list stays until you press again.
2. **Every row starts with a waypoint.** `WP03`, then Blocking or Warning, then the code and the
   subject. Each waypoint exists in the course. Two rows on the same shore show different waypoints
   when the crossings are near different marks.
3. **The row is one sentence.** The land row reads `The route crosses land.` — no grid, no citation.
4. **Why opens.** Press `Why` under a row: the grid or polygon name the check used appears, with the
   waypoint, its position and the code. The row's own text does not change.
5. **The chart still agrees.** A click on a row flies to its marker, as before.

## SCRUM-876 — the time cursor stops at the finish

**Goal:** Show that the time cursor stops at the start and at the finish.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load san-juan-1025-plan`; the load makes the course and the plan on the running stack and
prints the plan's label.

**Initial app state:** Open the run page on 5173, press the **Plan Results** button in the top bar,
and under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`. The plan is on the
chart with the time bar at the lower left.

Plan a leg whose duration is not a whole number of minutes (most are not: 76 min 40 s is one), then
drag the time slider to its far right end.

1. **The clock at the end.** It reads the arrival minute, e.g. 11:16 for an 11:16:40 arrival.
2. **`+10 min` is off.** The button is greyed out and does nothing at the end. `−10 min` still
   steps back ten minutes.
3. **`−10 min` is off at the start.** Unchanged.
4. **The thumb ends at the right.** The slider's thumb sits at the far right and does not stop short
   of it.

## SCRUM-847 — the mark modal ends with the position

**Goal:** Show that the waypoint modal ends with the position and keeps the symbol key at the top.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the course path for the page to import.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
printed path (answer **Replace them** if asked), then click a mark so its modal opens over the
chart.

Click a mark on the chart.

1. **The order.** Name, then Course routing constraint, then Comments, then Latitude and Longitude
   side by side. The position is last, not between the constraint and the comment.
2. **Nothing moved into hiding.** Both position fields still show the mark's numbers, and Save still
   writes a changed latitude.
3. **The symbol key stays at the top**, under the heading.

## SCRUM-907 — the water is never blank without a sentence

**Goal:** Show that the chart's lower-left line always carries a sentence while it loads or fails.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the path or files to choose in the page. The chart tiles come
from NOAA over the internet.

**Initial app state:** open the run page on 5173; in the chart picker choose **NOAA**, open DevTools on its **Network** tab, and import `small-clean-course.gpx` with **Upload GPX**, then **Marks for course** (answer **Replace them** if asked) for step 3; step 4 needs no course on the chart. Leave the chart on the paper chart for step 1.

Open the page on the paper chart, then turn the connection off and reload.

1. **The line stays.** `Loading chart tiles…` stays over the water while the chart has not drawn. It
   does not vanish on the first failed request.
2. **It turns into the answer.** After about twenty seconds, or as soon as a tile request fails, it
   says the tiles come from NOAA over the internet and to choose **No chart** in the chart picker.
3. **With a course open**, the sentence says **No chart** draws the course without tiles.
4. **With no course open**, it says **No chart** has nothing to draw until a course is open.
5. **Online, it still goes** when the tiles arrive, and choosing **No chart** shows no line at all.

## SCRUM-872 — the print button says what it carries

**Goal:** Show that the print button names the picture it can copy and the tables it always prints.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the
plan is already there.

**Initial app state:** open the run page on 5173; press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark`; press **Show panels** so the schedule drawer is open and **Print the plan** is on screen.

Plan a leg, then open the schedule drawer.

1. **On the paper chart.** The button reads `Print the plan (map and tables)`.
2. **On Esri or Google.** The button reads `Print the plan (tables)` and it is **enabled**: the press
   opens the print dialog and the sheet carries the tables, with one sentence where the picture would
   be, naming the chart. Nothing of the licensed map is copied.
3. **The sheet reads the same on both.** The plan, the schedule and the mark list print; the map
   section either has the picture or the sentence.

## SCRUM-846 — the "already stored" question goes with the course

**Goal:** Show that a duplicate GPX file asks about the stored course inside the import.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the path or files to choose in the page.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), then press **Upload GPX**, then **Marks for course** and choose `small-clean-course.gpx` so **Available courses** holds one stored course. Leave **Plan Setup** open.

Import a course the leg already holds, then delete that stored course from **Available courses**.

1. **The question goes.** `This course is already stored` disappears with the course it named. No
   stale `Delete it` or `Use the stored course` buttons stay on screen.
2. **The same file imports.** Upload the same `.gpx` again: it is stored without a question, because
   nothing with those marks is stored any more.

## SCRUM-900 — `./dev down` stops the dev stack

**Goal:** Show that `./dev down` stops the dev stack and refuses to start over a stranger on the port.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. A terminal in the repository root, with the
dev stack running in another terminal. The version check passes (`./dev version` agrees with the page footer and the
checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — the steps run commands from the terminal, not the page.

Start the dev stack and leave it running.

1. **Stop it.** `./dev down`: both containers go, `api` and `web-dev`, and the network with them. The
   output names `web-dev` among the removed containers.
2. **Start it again.** `./dev up` starts both without the `port 5173 already in use` guard, because
   nothing holds 5173 any more.
3. **The production-shaped stack still stops.** After `./dev stack`, `./dev down` stops that too.
4. **A stranger on the port still stops the start.** With `./dev web` on the host, `./dev up` still
   refuses 5173 and names the holder; only this repository's own container is stopped by the down.

## SCRUM-906 — one button checks and plans

**Goal:** Show that one press checks the course and plans when the course is clean.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load small-land-crossing-course`; the load prints the path or files to choose in the
page.

**Initial app state:** open the run page on 5173 on a cold load (refresh the page); open **Plan Setup** and save a race in the Race card (name it, set its date and leg, press **Save the race**). Leave **Plan Setup** open with no course, boat or start set.

Open the page on a cold load, then open Plan Setup with a saved race.

1. **The cold page shows no numbers.** No `Conditions at` readout and no Route check panel: the
   chart, the legend and the empty-state sentence, nothing that claims to read conditions.
2. **The button is absent, not grey.** With no course, no boat or no start time there is no
   `Plan the route` button; one line names what is missing, and it changes as you set each input.
3. **One press does both.** Import the land-crossing course (press **Upload GPX**, then **Marks for course** and choose
   the path the load command printed, answering **Replace them** if asked), choose `J/120 - Generic` in
   **Boat and polar**, set **Start** to today and a few hours ahead, and press `Plan the route`: the
   check runs first and the findings appear. No schedule and no plan draw. The button is not a separate
   `Check` any more.
4. **A clean course plans.** Replace it with a course the check passes and press once: the
   schedule appears, and `Plan the route` is the only button that started it.

## SCRUM-923 — one reset, and the build it serves

**Goal:** Show that `./dev reset` names the build it serves and stops on a dirty tree.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. A terminal in the repository root, with the
stack running and a commit of `develop` behind the checkout. The version check passes (`./dev version` agrees with the
page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — the steps run from the terminal, not the page.

1. **It names both lines.** With the stack running and a merge behind `develop`, run `./dev reset`.
   It pulls, restarts and ends with `checkout:` and `served:` on the same hash. The page's footer
   shows that hash too.
2. **A dirty tree stops it.** Change one tracked file and run it again: it prints the changed files
   and exits before it switches or pulls, so the change is still there.

## SCRUM-924 — a window that spans now is answered

**Goal:** Show that the conditions window around now answers a cold page and a single series.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up` — the window near now needs live weather, which needs the
network. Do not use `./dev up --recorded`: today's hour is refused. The version check passes (`./dev version` agrees
with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** open the run page on 5173; open **Plan Setup**; leave the chart with no course.

1. **A cold page has conditions.** Load the page with no course and open Plan Setup. Set a
   start time a little before now and press **Get wind and current**. The panel answers with wind,
   current and tide instead of `the window spans this moment`. Its warnings name the hour where the
   archive stops and the forecast starts.
2. **One series still answers alone.** A start wholly in the past shows `(archived)`; a start
   wholly in the future shows the forecast, and the form still moves a straddling start to the next
   whole hour and says it moved.

## SCRUM-925 — a routed plan steps far enough to move

**Goal:** Show that a routed plan steps far enough to move and refuses a step that cannot.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load san-juan-offshore`; the load prints the path or files to choose in the page. A terminal in the
repository root for the route call in step 2.

**Initial app state:** open the run page on 5173; press **Upload GPX**, then **Marks for course** and choose `san-juan-offshore.gpx` (answer **Replace them** if asked); open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), choose a boat with its polar and set a start, so **Plan the route** is offered. Leave **Plan Setup** open.

1. **A routed plan answers.** Plan a stored course with **Plan the route**. It no longer says
   `the frontier did not reach ... in 2700 steps of 5 s`: the route takes the shortest step its
   0.1 NM grid can record, so the frontier moves.
2. **A step that cannot move is refused by name.** A route posted with `step_seconds: 5` on a polar
   whose fastest speed covers less than 0.1 NM in that step is a 422 that says the step is shorter
   than the grid and names the shortest step the grid can record.

## SCRUM-926 — two small courses for a round

**Goal:** Show that the clean small course passes the check and the land-crossing course fails.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`. Second course: `Imported from small-land-crossing-course.gpx`:
`./dev data load small-land-crossing-course`; the load prints the path or files to choose in the page.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card
(name it, set its date and leg, press **Save the race**) so **Upload GPX**, then **Marks for course** is offered, choose
`J/120 - Generic` in **Boat and polar**, and set **Start** to today and a few hours ahead. Leave
**Plan Setup** open with no course on the chart; steps 1 and 2 import the two files.

Both files are printed by their load commands. They are invented, not a race's marks.

1. **A clean course passes.** Import `small-clean-course.gpx` (five marks, 3.4 nm). **Plan the route**
   runs the check, it passes, and the schedule appears.
2. **A course across land is a gap.** Import `small-land-crossing-course.gpx` (five marks, 4.9 nm),
   choosing the path its load command printed, and press **Plan the route**. The plan still runs: leg 2
   (West mark to East mark) shows **Gap** in the State column with shallow water (5.4 m, shallower than the 6.4 m this boat
   needs) and land, and legs 3 and 4 show **Estimated** in the State column
   (SCRUM-1284). The plan always routes over the water (SCRUM-1465): there is no Route along the
   water box. On a course the router can solve, the line goes round the shallow water and the
   island, and straight lines show only when the router cannot route, with a leg warning.

## SCRUM-1076 — the small courses, and the finding each one shows

**Goal:** Show that each small test course loads and shows the finding it was made for.

**System setup:** `Imported from small-land-crossing-course.gpx`, `Imported from small-clean-course.gpx` and `Imported from small-rounding-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), and choose a boat whose polar view offers **Import**. Leave **Plan Setup** open with no course on the chart; steps 1 to 3 import the courses and steps 4 and 5 import the polar tables.

>>> SCRUM-926 — two small courses for a round

1. **A clean course passes.**
   **Action:** Run `./dev data load small-clean-course`, then import `small-clean-course.gpx` (five marks, 3.4 nm) and press **Plan the route**.
   **Expected:** the check runs, it passes, and the schedule appears.
2. **A course across land is a gap.**
   **Action:** Run `./dev data load small-land-crossing-course`, then import `small-land-crossing-course.gpx` (five marks, 4.9 nm). If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. In **Available courses**, the row `Imported from small-land-crossing-course.gpx` is marked **in use** (click it once if it is not), then press **Plan the route**.
   **Expected:** the schedule still comes back: leg 1 (Start -> West mark) is planned, leg 2 (West mark -> East mark) shows **Gap** in the State column with a warning that names shallow water (5.4 m, shallower than the 6.4 m this boat needs) and land, and legs 3 and 4 show **Estimated** in the State column. The plan always routes over the water (SCRUM-1465): press **Plan the route** to get the routed line round the shallow water and the island, and no leg shows **Gap** in the State column; straight lines show only when the router cannot route, with a leg warning.
3. **The rounding course.**
   **Action:** Run `./dev data load small-rounding-course`, then import `small-rounding-course.gpx` (six marks; the row reads 6 marks · 4.7 nm). If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. In **Available courses**, the row `Imported from small-rounding-course.gpx` is marked **in use** and the header reads `6 marks on the chart · 4.7 nm` (do not press a row already marked **in use**). Press **Plan the route** (the plan always routes over the water; there is no Route along the water box).
   **Expected:** the check names the island and the charted shoal on the second leg. The plan comes back with zero drift (the CUR drift on every leg reads 0.00) and the warning `Water current data is not available for this area. No water current station is within 20 nm of this course. The plan uses wind and wave data only and assumes zero drift.` With no depth sentence after it, because the course lies inside the San Francisco Bay depth box. Close the schedule drawer with its **×** and look at the chart: the routed line goes round Alcatraz and the shoal.
4. **A good polar table loads.**
   **Action:** Run `./dev data load polar-sample; ./dev data load polar-sample-broken`; each load names the file to pick in the boat's polar view. In the boat's polar view, choose **Import** and pick `polar-sample.csv`.
   **Expected:** the row appears with its source and confidence.
5. **A broken polar table is refused.**
   **Action:** In the boat's polar view, choose **Import** and pick `polar-sample-broken.csv`.
   **Expected:** the importer refuses it and names the reason.

Step 3 proves the SCRUM-1368 retest on `small-rounding-course`: the check names Alcatraz and the shoal, the plan runs with zero drift, the warning ends at `assumes zero drift.` inside the San Francisco Bay depth box, and the routed line goes round both. The outside-depth-box wording is read in SCRUM-1371 below. The chart's three states are read on `small-land-crossing-course` in SCRUM-1107, below.

## SCRUM-1371 — recorded no-current set outside the depth boxes

**Goal:** Show that the recorded no-current set, on a course outside every depth box, gives the Plan Setup notice and the plan-results warning with the water-depth sentence and zero drift.

**System setup:** `Imported from offshore-no-current-course.gpx`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` in place of the down and up pair when the recorded stack is already current). The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **Outside the depth boxes the notice adds the depth sentence.**
   **Action:** Run `./dev data load offshore-no-current-course`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), press **Plan the route**, and read the bar under the chart.
   **Expected:** the Plan Setup bar shows the notice `Water current data is not available for this area. No water current station is within 20 nm of this course. The plan will use wind and wave data only. Water depth data is not available for this area, so shallow water is not warned.` and no plan opens.
2. **The saved plan keeps the warning, the depth sentence and zero drift.**
   **Action:** Run `./dev data load offshore-no-current-plan`, open **Saved plans**, and open `offshore-no-current-plan — zero drift outside the depth boxes`.
   **Expected:** the schedule opens with the warning `Water current data is not available for this area. No water current station is within 20 nm of this course. The plan uses wind and wave data only and assumes zero drift. Water depth data is not available for this area, so shallow water is not warned.` The leg's CUR drift reads 0.00, and the plan finishes without a hang or crash.

Covered by `apps/api/tests/test_api.py` and `apps/api/tests/test_water_coverage.py` for the warning and the zero-drift plan; `scripts/tests/test_testdata.py` holds the set in the manifest.

## SCRUM-928 — the bars and the start card

**Goal:** Show that the readiness bar names its ticks and the start card names the model.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** open the run page on 5173; open **Plan Setup** and save a race in the Race card (name it, set its date and leg, press **Save the race**), and leave the chart with no course so the bar under the planning modal's cards shows its three ticks.

SCRUM-937 replaced this section's grey button: the plan control is absent until the three are set, and
that step is read from the SCRUM-937 section. The ticks and the start card still stand.

1. **The bar names its ticks.** `Course chosen · N marks`, `Boat and polar`, `Start time`, each tick
   filled as its input is set. ✅ / ❌ / ⚠️
2. **The start card names the model.** `Wind, current and waves are read at the start and at each
   point along the route — automatic model, HRRR then GFS.` ✅ / ❌ / ⚠️

## SCRUM-910 — the panel names the coverage, not the models

**Goal:** Show that the panel names what the stack's weather covers, or its refusal.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. Course:
`Imported from small-clean-course.gpx`, `./dev data load small-clean-course`. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), press **Upload GPX**, then **Marks for course** and choose `small-clean-course.gpx` (answer **Replace them** if asked), and press **Done** so the course is on the chart.

1. **A stack on recordings says what it holds.** With `CONDITIONS_RECORDINGS` set, ask for an hour
   outside the recorded days. The alert is one sentence — `the offline recording covers
   2026-11-07–2026-11-08 only, and has no wind for …` — and names the window it was asked for. It no
   longer repeats the whole recording index twice, once per model. ✅ / ❌ / ⚠️
2. **A stack on the live sources still names its refusal.** Start the stack live with `./dev up`
   (needs the network), set the start about a month ahead, and fetch: `no wind source answered:` and
   the reason from each model. ✅ / ❌ / ⚠️

## SCRUM-927 — a mark the check names can be moved on the chart

**Goal:** Show that a mark a check names can be moved on the chart by drag, click or keyboard.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page
footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`; the load prints the path or files to choose in the page.

**Initial app state:** open the run page on 5173; press **Upload GPX**, then **Marks for course** and choose `small-clean-course.gpx`; open **Plan Setup**, save a race in the Race card, choose a boat and a start, and drag one mark onto the shore; press **Plan the route** so the check reports a blocking finding, then press **Done** so the list and the red leg are on screen.

1. **The zoom picks the mark.** Click the finding's row. The chart flies to it, the row is marked,
   and the mark the row names is ringed. ✅ / ❌ / ⚠️
2. **A drag moves that mark.** Drag the ringed mark a short distance. It stays where you let go, the
   line follows it, and the check is not run again on its own. ✅ / ❌ / ⚠️
3. **The bar says the course changed.** The check panel still shows the old list, under a line that
   says it is for the marks as they were checked. ✅ / ❌ / ⚠️
4. **A right click opens the modal.** Right click the mark: the mark modal opens for that mark, with
   its name, position, rounding side and comments. Left click only rings the mark. ✅ / ❌ / ⚠️
5. **The keyboard path.** With a mark clicked, press an arrow key four times: the mark steps a few
   hundred feet and keeps the focus. Press Escape: the ring goes. ✅ / ❌ / ⚠️
6. **A save closes it.** Change the rounding side in the modal and save. The marker's shape and side
   letter change, the modal closes, and the focus goes back to the mark. ✅ / ❌ / ⚠️

## SCRUM-932 — a plan for today can read the weather

**Goal:** Show that a plan for today reads live weather and the recorded stack refuses honestly.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. Step 4 starts it again with `./dev up --recorded`.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), press **Upload GPX**, then **Marks for course** and choose `small-clean-course.gpx` (answer **Replace them** if asked), so the course is on the chart.

1. **Live is the default.** `./dev up` asks Open-Meteo with no flag, and `./dev up --recorded` prints
   `dev: recorded weather — the API reads the committed weekend, 7-8 November 2026` (SCRUM-974).
   ✅ / ❌ / ⚠️
2. **Today's hour is answered.** Set a start a few hours ahead on today's date: the line under the
   model names the reading and its provenance, and no refusal appears. ✅ / ❌ / ⚠️
3. **A plan for today runs.** Import `small-clean-course.gpx`, set the start, and press **Plan the
   route**: the schedule appears. ✅ / ❌ / ⚠️
4. **The recorded stack still refuses honestly.** On `--recorded`, the same start is refused, and the
   sentence names the days the recording holds. ✅ / ❌ / ⚠️

## SCRUM-891 — the start card reads the weather, it does not type it

**Goal:** Show that the start card reads the forecast and the plan posts no wind.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), press **Upload GPX**, then **Marks for course** and choose `small-clean-course.gpx` (answer **Replace them** if asked), choose a boat in **Boat and polar**, and set a start date and time in **Start**. Leave **Plan Setup** open. Open DevTools on its **Network** tab.

1. **No number boxes.** The Start card holds the forecast model, the date, the time and two lines of
   copy. There is no wind field, no current field and no **Fetch wind and current** button. ✅ / ❌ / ⚠️
2. **The line says what the hour holds.** Change the start time by an hour: within a moment the
   line under the model names the source, the hour, the wind and the current, without a press. ✅ / ❌ / ⚠️
3. **The plan posts no wind.** Press **Plan the route**, and in the open Network tab read
   the POST to `/plans`: it carries `starts_at`, `change_margin` and the model when one is chosen, and
   no `conditions`, `conditions_source` or `conditions_series`. ✅ / ❌ / ⚠️
4. **Every leg uses its own hour.** The schedule's rows name different wind as the boat sails on, and
   the plan's warning says each leg is sampled from the series at its own start time. ✅ / ❌ / ⚠️
5. **A refusal names the window.** Set a start the source cannot answer (a date outside the forecast
   horizon) and press **Plan the route**: the panel shows the API's sentence naming the window, not a
   plan with a guessed wind. ✅ / ❌ / ⚠️

## SCRUM-917 — a course outside every box records its own water depth

**Goal:** Show that a course outside every depth box records its own water depth once.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** open the run page on 5173; open **Plan Setup**, save a race in the Race card (name it, set its date and leg, press **Save the race**), and draw a course in water no recorded box holds, such as one mark near 56.0 N, 3.0 E, so the depth notice is on screen.

1. **The notice offers the action.** The depth notice names the recorded water, shows the box it will
   record (`Box: west …, south …, east …, north …`), the line "About 1 to 3 minutes. You can close
   this page; the recording continues." and the button **Record water depth for this course**. ✅ / ❌ / ⚠️
2. **The press names its stage.** Press it: within a second the line starts with `Recording:` and
   names the stage — asking NOAA for the box's depth areas, then building the 1 km grid. ✅ / ❌ / ⚠️
3. **The notice is replaced.** After about one to two minutes the notice reads "Water depth is now
   checked for this course (NOAA ENC DEPARE, <day>)." The same sentence names the deployment limit
   below it. ✅ / ❌ / ⚠️
4. **The box is live.** `GET /v1/depth` lists the new box with its day, and the same course planned
   again no longer warns that depth was not checked. ✅ / ❌ / ⚠️
5. **A second press builds nothing.** Press again on the same course, or reload and press: the
   already recorded box answers at once, and no second grid is built. ✅ / ❌ / ⚠️

Measured on 2026-12-10 from the laptop, over a course box at Round Whidbey's water padded by 0.05°:
2,649 depth areas fetched in 88.6 s (three answers of the service's 1,000-area pages) and the grid
built in 8.6 s over 78 × 84 = 6,552 cells. The page's promise is 1 to 3 minutes; a job that runs
longer names its stage instead of counting down.

## SCRUM-709 — one overlay control in the top bar

**Goal:** Show that one overlay picker in the top bar keeps its choice across a reload.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — the run page on 5173, with the top bar on screen.

1. **No Wind/Currents pair.** The bar beside the location search holds one control labelled
   **Overlay**, with Wind, Current and Waves in its list. There is no Wind button and no Currents
   button anywhere. ✅ / ❌ / ⚠️
2. **The choice is marked.** Wind is the value on a fresh browser. Choose Current: the control shows
   Current, and nothing on the chart claims to draw it. ✅ / ❌ / ⚠️
3. **A reload keeps it.** Reload the page: the control still shows Current. ✅ / ❌ / ⚠️
4. **The reason is read, not only hovered.** The line the control points at (`aria-describedby`) says
   the chart does not draw that layer yet and names SCRUM-693 and SCRUM-697. A screen reader reads it
   with the control; hovering the control shows the same sentence as a tooltip. ✅ / ❌ / ⚠️
5. **The rest of the bar is unchanged.** The title, the build stamp, **Plan Setup**, **Panels** and
   the gear are in their old order, and the stamp still opens feedback where the endpoint can file. ✅ / ❌ / ⚠️

## SCRUM-840 — the plan's sail changes are marked on the chart

**Goal:** Show that sail-change chips on the chart match the schedule words and clear with their toggle.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the
plan is already there.

**Initial app state:** open the run page on 5173; press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark`. The plan's legs change sail; if every leg keeps one sail, move the start an hour so the wind changes.

1. **The chips are on the chart.** Each change draws a white chip with a dark edge, `▾`, the sail's
   name and the minutes from the start, at the point the leg starts. ✅ / ❌ / ⚠️
2. **The words match the sheet.** Print the plan: the sheet's chips name the same sails in the same
   order as the chart's chips, and the schedule's legs name the same sail at each change. ✅ / ❌ / ⚠️
3. **The toggle clears them.** Untick **Sail changes** beside **Weather glyphs**: the chips go, the
   course and the track line stay. Tick it again: they return. ✅ / ❌ / ⚠️
4. **No plan, no control.** Clear the plan: the chips and the tick box both go, because there is no
   change to show. ✅ / ❌ / ⚠️
5. **A hover and a screen reader say the same.** Hover a chip: it names the sail, the minutes from the
   start and the mark. A screen reader reads the same sentence for the chip. ✅ / ❌ / ⚠️

## SCRUM-740 — the chart's reasons name open work, not done tickets

**Goal:** Show that the chart's reasons name open work and the key is the legend.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the
plan is already there.

**Initial app state:** open the run page on 5173; press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark` so the top bar is on screen and a course is on the chart.

This section replaces step 4 of the SCRUM-709 list: the picker's sentence no longer says the layers
are not drawn.

1. **The picker's sentence is true.** Hover **Overlay** on Wind: it says wind is drawn as barbs on the
   plan's legs and that the picker does not change it yet. Choose Current and Waves: each names what
   the chart does with that layer. ✅ / ❌ / ⚠️
2. **No reason names a done ticket.** Hover the picker, the model selector and the location search:
   none of the three says SCRUM-693 or SCRUM-697. The search names SCRUM-737, which is still open.
   A screen reader reads the picker's line with the control, not only on hover. ✅ / ❌ / ⚠️
3. **The key is the legend.** Plan a course with **Weather glyphs** on: the legend under the toggle
   names the units and the source, and it goes with the glyphs. ✅ / ❌ / ⚠️

## SCRUM-873 — the drawer's controls say the plan is kept

**Goal:** Show that the drawer's bar and close button say the plan is kept.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the
plan is already there.

**Initial app state:** open the run page on 5173; press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark`, so the plan is on the chart and the top bar shows **Show panels**.

1. **The bar names the state.** With the drawer closed, the top bar's button reads **Show panels**;
   press it and it reads **Hide panels**, and a screen reader reads the same words. ✅ / ❌ / ⚠️
2. **The × says what it does.** Hover the drawer's **×**: its title says it hides the schedule and the
   plan is kept, and its accessible name is `Hide the schedule`. ✅ / ❌ / ⚠️
3. **Nothing is lost.** Press **×**, then **Show panels**: the schedule, its warnings and the saved
   plans are as they were, and the plan still draws on the chart. ✅ / ❌ / ⚠️

## SCRUM-679 — the settings dialog closes from inside it

**Goal:** Show that the Settings dialog closes from Done, the close button and the keyboard.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — the run page on 5173, in any state, with the gear at the top bar's right end on screen.

1. **Done closes it.** Open the gear, choose Imperial, press **Done**: the dialog goes and the boat
   form reads feet. ✅ / ❌ / ⚠️
2. **The × closes it.** Open the gear again and press the **×** in its upper-right corner: the dialog
   goes, and the units are still Imperial. ✅ / ❌ / ⚠️
3. **The old ways still work.** Open it and press Escape; open it and click the page behind it. Both
   close it. ✅ / ❌ / ⚠️
4. **Keyboard alone is enough.** Tab to **Done** and to the **×**: each shows a focus ring, and Enter
   closes the dialog. A screen reader names the **×** as `Close settings` and the other control as
   `Done`. ✅ / ❌ / ⚠️

## SCRUM-674 — the boat's polar sets are a list

**Goal:** Show that a boat's polar sets are a selectable list and an import lands selected.

**System setup:** `polar-sample.csv`: in the boat's polar view choose **Import** and pick the file. Stack: `./dev up`. The version check
passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to
triage.

**Initial app state:** open the run page on 5173; open **Plan Setup**, press **Save the race** in the **Race** card, and choose `J/120 - Generic` in **Boat and polar** (or another boat that holds a polar set). Leave **Plan Setup** open; step 5 imports a second table into the list.

1. **Every set is a row.** **Polar sets**, inside **Boat and polar**, lists both, each with its name,
   its confidence and its source. The set the plan reads is marked as chosen. ✅ / ❌ / ⚠️
2. **A row selects it.** Click the other row: the badge and the source line under the list change to
   that set. Press **Show polar chart** and the curve is the new set's (SCRUM-964). ✅ / ❌ / ⚠️
3. **Add polar opens the form.** The import form is closed when the boat has a set. Press **Add
   polar**: the form appears. Press **Cancel**: it goes, and the list is unchanged. ✅ / ❌ / ⚠️
4. **A boat with no set opens the form.** Choose a boat with no polar: the form is open and there is
   no **Add polar** button. ✅ / ❌ / ⚠️
5. **An import lands selected.** Import a CSV from **Import polar** (the button beside the boat):
   the form opens if it was closed, the new set is added as a row, and it is the chosen one. ✅ / ❌ / ⚠️

## SCRUM-676 — the boat reads as `<type> - <name>`

**Goal:** Show that a boat reads as type minus name in the list and the form has a class.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. On a fresh seeded store (`./dev down -v`
first); no network is needed. The version check passes (`./dev version` agrees with the page footer and the checkout);
a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card. No course or plan is needed.

1. **The list names the hull.** The boat list leads with `J/120 - Generic`, and every row reads its
   hull and then its name. ✅ / ❌ / ⚠️
2. **The form has a class.** **Add boat** offers a **Class** list of `J/120`, `San Juan 24` and
   `Olson 25`. Choosing `San Juan 24` seeds that hull's dimensions (7.32 m LOA); saving a boat named
   Margaret II puts `San Juan 24 - Margaret II` in the list and selects it. ✅ / ❌ / ⚠️

## SCRUM-737 — the top bar's place search

**Goal:** Show that the top bar's place search finds a place, says what it is and flies the chart there.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The API answers on 8000 and the page on 5173.
The version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop
test and goes to triage.

**Initial app state:** none — a fresh run page on 5173 with the chart on screen and **Search a place** in the top bar.

1. **The field works.** **Search a place** in the top bar takes typing, and its hover title names no
   ticket. Two letters or more ask the library; a single letter asks nothing. ✅ / ❌ / ⚠️
2. **A result says what it is.** Typing a saved place's name lists it with its code, its venue and
   its precision — `±3 m, from a zoom 14 capture`, or `precision unknown`, or `needs a second look`.
   Typing words that match nothing says `No saved place matches …`. ✅ / ❌ / ⚠️
3. **The keyboard works.** ArrowDown and ArrowUp move the highlight, Enter picks it, Escape closes
   the list and leaves the words in the field. ✅ / ❌ / ⚠️
4. **A pick flies the chart.** The chart centres on the place and a pill names it with its precision;
   picking a second place replaces the pill. The page does not reload. The chart keeps the zoom it
   had: use the mouse wheel, trackpad scroll or a pinch to zoom out to a wide view first, then pick
   a place, and the level stays where it was rather than closing in to 12 (SCRUM-986). ✅ / ❌ / ⚠️
5. **A failure is said.** Stop the API and type: the list says the search failed rather than sitting
   on `Reading the saved places…` for ever. ✅ / ❌ / ⚠️

## SCRUM-739 — the chart opens where the crew is

**Goal:** Show that the chart opens at the crew's position once, or says why not.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. Course:
`Imported from small-clean-course.gpx`: `./dev data load small-clean-course`. Use a fresh browser profile; no course
is stored and no position choice has been made yet. The version check passes (`./dev version` agrees with the page
footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — open the run page at 5173 in the fresh browser profile.

1. **A fresh browser is asked once.** With no stored course and no stored choice, the page asks for
   a position on load; **Allow** centres the chart there, and **Locate me** at the lower left asks
   again later. ✅ / ❌ / ⚠️
2. **A refusal says so.** In the browser's site settings, reset the location permission, reload and
   choose **Block**: a notice names the refusal and says the chart opens on Puget Sound. **Got it**
   closes it, and a reload does not ask again. ✅ / ❌ / ⚠️
3. **A course wins.** Clear the page's site data (or open a fresh browser profile), import the
   course with **Upload GPX**, then **Marks for course** (the path the course command printed) and reload: the chart
   fits the course and no prompt appears, because there is nothing to ask. ✅ / ❌ / ⚠️
4. **Slow is said, not hung.** In the browser's site settings, allow location and throttle the
   network (or set the browser to delay the position answer): after eight seconds the notice says
   the browser did not answer in time, and the chart is usable throughout. ✅ / ❌ / ⚠️
5. **The map moved, not only the pill.** The centre really moves: pan away, press **Locate me**, and
   the chart returns to the crew's position. ✅ / ❌ / ⚠️

## SCRUM-863 — the Feedback link in the top bar

**Goal:** Show that the Feedback link opens the pane and closing it is clean.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The version check passes (`./dev version`
agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — open the run page on 5173 in any state, with the top bar on screen.

1. **The bar names it.** The top bar carries a **Feedback** button at its right end, beside Show
   panels and the gear, on every screen where the bar shows. ✅ / ❌ / ⚠️
2. **The build cannot file a report.** This local build holds no tracker credentials: the button
   opens a panel that says this build cannot file a report and offers the copyable version block.
   There is no Send button to press. ✅ / ❌ / ⚠️
3. **Closing is clean.** Close and Escape both close the panel, and the focus comes back to the
   button that opened it. ✅ / ❌ / ⚠️
4. **The stamp still works.** The version badge beside the title keeps its own job: it copies the
   version report. ✅ / ❌ / ⚠️

## SCRUM-874 — the readout's glyphs and the bearings setting

**Goal:** Show that the readout glyphs, the bearings setting and its print follow the crew's choice.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. The readout needs a course, not only a plan.

**Initial app state:** Open the run page on 5173. Press **Upload GPX**, then **Marks for course** and choose the path the load command
printed (answer **Replace them** if asked). Leave the course on the chart with no plan. Open DevTools
on its **Network** tab.

1. **The glyphs are there.** With no plan, the conditions readout shows a wind barb beside **Wind**
   and a chevron beside **Current**. The barb turns to the side the wind comes from; the chevron
   points where the water sets. ✅ / ❌ / ⚠️
2. **Degrees by default.** Wind and current read a speed and a three-digit bearing in degrees
   (`212°`, `020°`), with no compass point, and both match the `/v1/conditions` answer in the
   open Network tab for the hour in the readout's title. ✅ / ❌ / ⚠️
3. **Cardinal.** Settings → **Bearings** → Cardinal: the readout's Wind and Current rows read a
   compass point (`SSW`) and carry no padded degrees. ✅ / ❌ / ⚠️
4. **Barbs.** Settings → **Bearings** → Barbs: in the readout, the direction becomes the glyph, the
   speed stays, and a screen reader still reads the degrees and the compass point. ✅ / ❌ / ⚠️
5. **The setting survives a reload,** and a page stored before this change opens in degrees. ✅ / ❌ / ⚠️
6. **The values do not move.** With the same course, open **Plan Setup**, choose the boat and set a
   start, press **Plan the route**, then **Done**; read the plan, the schedule and the exports in all
   three bearings modes: the numbers stay the same, and only the words and the drawing change.
   ✅ / ❌ / ⚠️
7. **The schedule and its print follow the choice.** With the plan in the drawer, change Settings →
   **Bearings**: in degrees the schedule's **Wind °** and **Current** columns read padded degrees;
   in Cardinal the headings read **Wind (cardinal)** and **Current (cardinal)** and the rows read
   compass points with no degrees; in Barbs the headings read **Wind (barb)** and **Current (barb)**
   and the direction is the wind barb and the current chevron, with the speeds beside them. Press
   **Print the plan (map and tables)**: the sheet's schedule carries the same words or glyphs.
   ✅ / ❌ / ⚠️

## SCRUM-937 — one Plan the route control

**Goal:** Show that Plan the route appears only when all three ticks are set and gives one press.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-land-crossing-course`; the load prints the path or files to choose in the page.

**Initial app state:** Open the run page on 5173 on a fresh page, before a race, a course or a boat is chosen, and open
**Plan Setup**.

1. **Nothing to press.** No **Plan the route** anywhere on the page: not in the bar, not in the
   drawer. No **Check** control either, because there is no course to check. A fresh page plans
   nothing. ✅ / ❌ / ⚠️
2. **Each missing piece is named, and where it is chosen.** Save a race with no marks: the bar names
   **Available courses** as the piece to fill. Choose a boat with no polar set: its line names **Boat
   and polar**. Clear the start time: its line names **Start**. Each line goes the moment its piece
   is set. ✅ / ❌ / ⚠️
3. **One control once the three are set.** With a course of two marks or more, a boat with a polar
   and a start time, exactly one control appears at the bar's right: **Plan the route**. Nothing else
   on the page plans, and the ticks all carry a tick mark. ✅ / ❌ / ⚠️
4. **The check is the first press, and it does not refuse the plan.** Draw a course that crosses
   land and press **Plan the route**: the check runs first, the plan posts, and the drawer opens with
   the schedule, its land leg marked **Gap** and the legs after it **Estimated** (SCRUM-1284). The
   Route check lists the blocking finding with its mark and reason. ✅ / ❌ / ⚠️
5. **A clean check plans.** Fix the mark, then press **Plan the route** again: the check runs, the
   plan posts, and the drawer opens with the schedule. ✅ / ❌ / ⚠️
6. **Check the route stays the re-check.** With a plan on screen, the drawer's **Check the route**
   still checks the marks on screen. It never plans a leg. ✅ / ❌ / ⚠️

Steps 1 to 4 and 6 are asserted in `apps/web/src/RunPage.test.tsx`; the chart's marker and the gap
line are browser facts only a person sees.

## SCRUM-938 — the Olson 25 class baseline

**Goal:** Show that the Olson 25 class seeds its own polar table with the class sheet's numbers.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. On a fresh seeded store (`./dev down -v`
first); no network is needed. The version check passes (`./dev version` agrees with the page footer and the checkout);
a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. No course or plan is needed.

1. **A boat of that class seeds its own table.** `Olson 25 - Generic` is in the list on a fresh
   store, with `Olson 25 class baseline`; a boat added with **Class** `Olson 25` gets the same table,
   its confidence reads estimated, and its source says it is not a measurement. ✅ / ❌ / ⚠️
2. **The numbers are the class sheet.** At 90° and 12 kt the speed reads 6.92 kn; at 180° and 6 kt
   it reads 2.75 kn. ✅ / ❌ / ⚠️
3. **The class boat is unchanged.** A `J/120` boat still seeds `J/120 generic` with the generic
   confidence. ✅ / ❌ / ⚠️
4. **Another hull is refused, not guessed.** A `Melges 24` boat gets a refusal naming the hull and
   offering an import or an estimate; no other class's numbers are attached. ✅ / ❌ / ⚠️
5. **No key, no network.** Seeding works with the network off, and the panel names no service.
   ✅ / ❌ / ⚠️

## SCRUM-939 — the San Juan 24 class baseline

**Goal:** Show that the San Juan 24 class seeds its own polar table with the class sheet's numbers.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. On a fresh seeded store (`./dev down -v`
first); no network is needed. The version check passes (`./dev version` agrees with the page footer and the checkout);
a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. No course or plan is needed.

1. **It seeds its own table.** A boat with **Class** `San Juan 24` seeds `San Juan 24 class baseline`,
   with the estimated confidence and a source that says it is not a measurement. ✅ / ❌ / ⚠️
2. **The numbers are the class sheet.** At 180° and 6 kt the speed reads 2.50 kn; at 90° and 12 kt
   it reads 6.30 kn. ✅ / ❌ / ⚠️
3. **No key, no network.** It seeds with the network off, and the panel names no service. ✅ / ❌ / ⚠️

## SCRUM-941 — the polar's source, behind the i

**Goal:** Show that the polar source note sits behind the i icon and opens and closes on a press.

**System setup:** `polar-sample.csv`: in the boat's polar view choose **Import** and pick the file. Run the stack from `./dev up` (live
weather, needs the network). The version check passes (`./dev version` agrees with the page footer and the checkout);
a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card, then choose a boat in **Boat and polar** and import
`polar-sample.csv` in its polar view with **Import**, so **Polar sets** shows its heading and one row.

1. **The glyph is beside the polar sets' heading.** In **Boat and polar**, look at **Polar sets**: a
   small round **i** sits at the right of that heading, and no note is open on arrival. ✅ / ❌ / ⚠️
2. **A press opens the note.** It names three things: saved polar data are estimates, the class
   baselines came from published figures on the internet, and PHRF has no certified source. ✅ / ❌ / ⚠️
3. **The ORC line links out.** `ORC Sailor Services` opens `https://sas.orc.org/` in a new tab, and
   the app sends nothing to ORC. ✅ / ❌ / ⚠️
4. **A second press closes it**, and a keyboard can reach the glyph with Tab and press it with
   Enter. ✅ / ❌ / ⚠️

## SCRUM-943 — polar data is upload-only

**Goal:** Show that no class table is offered and a boat with no polar cannot be planned.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. On a fresh stack (`./dev down -v` first). The
version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test
and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card, then open the **Polar sets** area of **Boat and
polar**.

1. **One generic boat.** The boat list holds `J/120 - Generic` and no `San Juan 24 - Generic` or
   `Olson 25 - Generic`. ✅ / ❌ / ⚠️
2. **A new boat has no polar.** **Add boat** for a hull nobody stored: the boat is saved, and above
   the open upload form the panel says `This boat has no polar set yet: upload its ORC or PHRF table
   to plan with it.` ✅ / ❌ / ⚠️
3. **A boat with no polar plans nothing.** Choose that boat and press **Plan the route**: the plan is
   refused or absent, naming the missing polar, not planned on another hull's numbers. ✅ / ❌ / ⚠️
4. **The i gives the owner's words.** Press **i** beside **Polar sets**: it reads `If your boat is not
   listed, please locate ORC or PHRF polar data and upload it. ORC data can be found ORC Sailor
   Services. No official PHRF polar data is known at this time.` and the link opens
   `https://sas.orc.org/`. ✅ / ❌ / ⚠️
5. **No class table is offered.** Nothing on the page offers an Olson 25 or San Juan 24 table to
   download, search or seed. ✅ / ❌ / ⚠️

## SCRUM-944 — the pre-flight names the data gaps along the course

**Goal:** Show that the pre-flight names data gaps along the course and still offers the plan.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. Course: `Imported from san-juan-offshore.gpx`:
`./dev data load san-juan-offshore`. The version check passes (`./dev version` agrees with the page footer and the
checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173. Open **Plan Setup**, press **Save the race** in the **Race** card, import a course with two or more marks inside the
recorded depth boxes with **Upload GPX**, then **Marks for course** (choose the path the course command printed), choose
a boat with a polar, and set a start on 7–8 November 2026. Leave **Plan Setup** open on the confirmed
course. For step 4, drag one mark well south of the recorded water, near 47.0 N, 122.5 W.

1. **A covered course says nothing.** With a course inside the recorded depth boxes, press
   **Check**: no gap line appears, and the panel reads as it did before. ✅ / ❌ / ⚠️
2. **A gap is named, at its place.** With a mark outside the recording, the panel shows one amber
   line: `Plan Setup had insufficient data in <waypoint> along the course.`, and the same row
   appears in the list with the code `depth_gap`. ✅ / ❌ / ⚠️
3. **The chart shows it.** The stretch of the drawn line the gap belongs to is amber, and the row's
   marker sits where the data stops, not at a waypoint. ✅ / ❌ / ⚠️
4. **The plan is still offered.** **Plan the route** still runs and returns a schedule; nothing about
   the gap blocks it. ✅ / ❌ / ⚠️
5. **A missing series is named.** With the wind or current series for the plan's own hour
   refused, the same line adds `No data for: wind and current series.` With the plan hour holding
   data, no `No data for` line appears even when the map hour (Now) is offline. When a plan opens,
   the time bar moves to the plan start (SCRUM-1464). ✅ / ❌ / ⚠️
6. **One live region, and it clears.** With a screen reader the sentence is read once when the check
   returns; delete the course and the line goes with the panel. ✅ / ❌ / ⚠️

## SCRUM-954 — the place search looks a place up and moves the chart

**Goal:** Show that the place search looks up any place, moves the chart and names its failure.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The API answers on 8000, and its host can
reach `nominatim.openstreetmap.org` (needs the network). The version check passes (`./dev version` agrees with the
page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173 with the chart on screen; any course, or none. Open
DevTools on its **Network** tab.

1. **Any place is found.** Type `Portland` in **Search a place**: the list names two places, each
   `Portland · <region>, <country>`, and the licence line under them names OpenStreetMap and
   ODbL. ✅ / ❌ / ⚠️
2. **No library words are left.** The list never says `saved place`, never shows a code, a venue or a
   precision such as `±3 m`, and typing words that match nothing says `No place matches “…”`. ✅ / ❌ / ⚠️
3. **The keyboard works.** ArrowDown and ArrowUp move the highlight, Enter picks it, Escape closes
   the list and leaves the words in the field. ✅ / ❌ / ⚠️
4. **A pick moves the chart.** The chart centres on the place and a pill names it with its region and
   country; picking a second place replaces the pill. The page does not reload. ✅ / ❌ / ⚠️
5. **A failure is said.** Stop the API (or block the host's internet) and type: the list says
   `The lookup failed: …` rather than sitting on `Looking the place up…` for ever. ✅ / ❌ / ⚠️
6. **One letter asks nothing.** Type `P` alone in the place search: the open Network tab shows no request. ✅ / ❌ / ⚠️

## SCRUM-948 — feedback is the mark, not the word

**Goal:** Show that the top bar's Feedback is a mark with its name kept.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173 and press **Upload GPX**, then **Marks for course**; choose the path the load command
printed (answer **Replace them** if asked), so a course is on the chart. A build that can file a
report is not needed: the control opens either pane.

1. **The bar carries a mark.** The top bar's right-hand row shows a message square with lines beside
   the gear, and no **Feedback** word. It sits in a square button the same size as the gear. ✅ / ❌ / ⚠️
2. **The name stays.** Hover it: the tooltip says `Send feedback`.
   With a screen reader the button reads **Send feedback**, not the shape. ✅ / ❌ / ⚠️
3. **A press opens the pane.** Click it, or Tab to it and press Enter: the feedback pane opens. ✅ / ❌ / ⚠️
4. **Close returns the focus.** Close the pane (or press Escape): the focus is back on the mark. ✅ / ❌ / ⚠️

## SCRUM-952 — a missing value says what it is fetching and how long it takes

**Goal:** Show that a missing value names what it is fetching, where from, how long and the next step.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`, so a start outside the recorded days is
refused. Course: `Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173 and press **Upload GPX**, then **Marks for course**; choose the path the course command
printed (answer **Replace them** if asked), so a course is on the chart. Open **Plan Setup** and
choose a boat with a polar. Leave the start unset; step 1 sets it.

1. **The readout says what is missing.** Set the start to an hour the recording cannot answer, then
   read the conditions panel: it says `Required data not currently available. Retrieving data should
   take approximately a minute.`, not an empty row. ✅ / ❌ / ⚠️
2. **The control names its source.** The button under the sentence reads **Retry the wind**, not
   **Try again**. A screen reader reads the same words. ✅ / ❌ / ⚠️
3. **The wait is said while it runs.** Press it: the panel says `Retrying the wind. Retrieving data
   should take approximately a minute.`, and the button cannot be pressed twice. ✅ / ❌ / ⚠️
4. **A refusal names the next step.** With the hour still outside the recording, the panel keeps the
   API's sentence and adds that the wind is asked again for this hour, and to move the hour or the
   place if it keeps failing. ✅ / ❌ / ⚠️
5. **Depth says its own wait.** Draw a course outside the recorded depth box (one mark near 56.0 N,
   3.0 E): the depth notice says `Required data not currently available. Retrieving data should take
   approximately 2 minutes.`, then that the page can be closed while it records. ✅ / ❌ / ⚠️
6. **One live region, read once.** With a screen reader on the readout, the missing sentence is read
   once when it appears, not again on every render. ✅ / ❌ / ⚠️

## SCRUM-950 — the planner opens at its top

**Goal:** Show that Plan Setup opens at its top and returns focus on close.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173 in a window shorter than the modal's content, with a saved race and a
course on the chart (press **Upload GPX**, then **Marks for course** and choose the path the load command printed;
answer **Replace them** if asked). Leave **Plan Setup** closed.

1. **The first visit starts at the top.** Open **Plan Setup**: the heading sits at the top of
   the modal, and the first card — **Available courses** — starts directly under it. ✅ / ❌ / ⚠️
2. **The focus is on the heading.** Without pressing Tab, the focus ring is on the modal's title, not
   on a control part way down. A screen reader reads the title first. ✅ / ❌ / ⚠️
3. **A second visit still starts at the top.** Scroll the modal to the boat card, close it, then open
   it again: it opens at the top, not where the last scroll left it. ✅ / ❌ / ⚠️
4. **Closing returns the focus.** Close with **Done**: the focus goes back to the control that opened
   the modal. ✅ / ❌ / ⚠️
5. **The keyboard still stays inside.** Tab from the last control comes back to the first, and
   Escape closes the modal. ✅ / ❌ / ⚠️

## SCRUM-949 — the chosen course row clears on a second press

**Goal:** Show that a second press on the chosen course row clears it and keeps the marks.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173. Press **Plan Setup** and, if the **Race** card
shows, press **Save the race**. Press **Upload GPX**, then **Marks for course**, choose the path the load command
printed (answer **Replace them** if asked), then press **Upload GPX**, then **Marks for course** again with the same
file and choose **Upload it again**, so the leg holds two stored courses. Open **Plan Setup** with
the course list on screen and the chart behind it.

1. **The row carries a checkbox.** Each row has a small square at its left. The chosen row's square
   shows a tick and the row reads `in use`; no other row is ticked. ✅ / ❌ / ⚠️
2. **A second press clears the choice.** Press the ticked row: the tick and `in use` go, no row is
   ticked, and no question appears. ✅ / ❌ / ⚠️
3. **The marks stay.** The chart keeps the course, the header still names its marks and length, and
   the bar still offers **Plan the route** — the marks are the crew's own course now, not a stored
   one. ✅ / ❌ / ⚠️
4. **A cleared row can be chosen again.** Press the row again: it is ticked and `in use` comes back.
   ✅ / ❌ / ⚠️
5. **One row at a time.** With one row ticked, press another: the first loses its tick and the new
   row gains it. Two rows are never ticked together. ✅ / ❌ / ⚠️
6. **A plan made after a clear stores the marks.** With the choice cleared, press **Plan the route**:
   the plan is posted against a newly stored course, and the list shows it. ✅ / ❌ / ⚠️

## SCRUM-951 — a type of your own, with its default polar

**Goal:** Show that a boat type of the crew's own, with its default polar, saves and seeds measurements.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`; the command prints the file path to choose in the boat's polar view.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. Make sure **Add a type** is offered under the
boat row and that a table file is to hand.

1. **The form opens beside the boat row.** Press **Add a type**: a form named **Add a type** appears
   under the row, with a type name, three measurements, a table file, a source and the header row and
   angle column. ✅ / ❌ / ⚠️
2. **A type is stored and joins the Class list.** Fill the name `Express 37`, LOA `11.28`, the file
   and the source `express37.csv`, then press **Add the type**: the form closes and **Class** offers
   `Express 37` after the three hulls. ✅ / ❌ / ⚠️
3. **The choice seeds the measurements.** Choose `Express 37`: LOA reads `11.28` in the page's
   units, and the same in feet when **Settings** → **Units** is set to `Imperial — feet, knots,
   nautical miles`. ✅ / ❌ / ⚠️
4. **A boat of the type starts with its table.** Save a boat named `Margaret II` with Class
   `Express 37`: its polar sets hold one row, `Express 37 default polar`, with the generic confidence
   and a source naming `express37.csv` and the day. ✅ / ❌ / ⚠️
5. **A bad file is refused and stores nothing.** Press **Add a type**, name it `Broken 30`, choose a
   file with a word where a speed should be: the panel shows the API's sentence naming the cell, and
   `Broken 30` is not in **Class**. ✅ / ❌ / ⚠️
6. **A later edit leaves saved boats alone.** Change the type's table with
   `PUT /v1/boat-types/<id>` (there is no edit form yet): the new table is what the next
   `Express 37` boat starts from, and `Margaret II` still reads `express37.csv` and its old numbers.
   ✅ / ❌ / ⚠️

There is no edit or delete button for a stored type on the page yet, and the type's table is not
shown beside the boat's copy; both wait for a later ticket.

## SCRUM-960 — no polar ships

**Goal:** Show that no polar ships with a new boat and the upload is the way in.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page footer and the
checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load polar-sample`; the command prints the file path to choose in the boat's polar view.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**, press **Save the race** in the **Race** card. Choose a boat of a type that ships no table in
**Boat and polar**. No course or plan is needed for step 1; steps 3 and 4 need a course and a start,
chosen in **Available courses** and **Start**.

1. **The boat starts with no table.** `J/120 - Generic` is in the boat list, and **Polar sets** is
   empty under `This boat has no polar set yet: upload its ORC or PHRF table to plan with it.` The
   bar under the cards says the same in its own words, `This boat has no polar set yet: upload its
   ORC or PHRF table in Boat and polar, then plan.` (SCRUM-970) ✅ / ❌ / ⚠️
2. **No seed button.** There is no **Seed the J/120 polar** button on the page, and the panel does not
   draw a curve: there is no **Show polar chart** button either, because no set exists. ✅ / ❌ / ⚠️
3. **The route is refused by name.** With a course and a start set, **Plan the route** is absent or
   the plan answers with the sentence naming the missing polar, not a plan on invented numbers.
   ✅ / ❌ / ⚠️
4. **The upload is the way in.** Import the file: the row appears with its confidence and source, and
   the plan runs. Press **Show polar chart**: the curve draws (SCRUM-964). ✅ / ❌ / ⚠️
5. **The API refuses the old route.** `POST /v1/boats/1/polar-sets/seed` answers 404 or 405, so a
   script written against the old build fails loudly rather than storing a table nobody brought.
   The command, and the number it must print: `curl -s -o /dev/null -w '%{http_code}' -X POST
   localhost:8000/v1/boats/1/polar-sets/seed` (SCRUM-971). ✅ / ❌ / ⚠️

## SCRUM-1013 — the sample download, and a type with no table

**Goal:** Show that the sample download gives a file that imports and a type with no table says so.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`, and the clean course `Imported from small-clean-course.gpx`:
`./dev data load small-clean-course`; the commands print the file each set gives.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. A fresh store has no race,
so first press **Save the race** in the **Race** card below **Boat and polar** (the defaults are
fine); the **Available courses** list then appears. Press **Upload GPX**, then **Marks for course**, choose the file
that `./dev data load small-clean-course` printed (`apps/web/src/fixtures/gpx/small-clean-course.gpx`),
and wait for the marks to show on the chart: the new row
`Imported from small-clean-course.gpx` is in **Available courses** and is chosen. Choose
`J/120 - Generic` in **Boat and polar** and set **Start date** and **Start time**. Under **Polar
sets**, `J/120 class table` is shown and chosen, with the import form closed.


1. **The course is on the chart, and the link is on the polar card.** A fresh store has no race, so
   first press **Save the race** in the **Race** card below **Boat and polar** (the defaults are
   fine); the **Available courses** list then appears. Press **Upload GPX**, then **Marks for course**, choose the file
   that `./dev data load small-clean-course` printed
   (`apps/web/src/fixtures/gpx/small-clean-course.gpx`), and wait for the marks to show on the
   chart: the new row `Imported from small-clean-course.gpx` is in **Available courses** and is
   chosen. Choose `J/120 - Generic` in **Boat and polar** and set **Start date** and **Start
   time**. Under **Polar sets**, `J/120 class table` is shown and chosen, with the import form
   closed. The line `No table yet? Download a sample — a four-row CSV the importer accepts it as
   it stands.` is on screen. Press **Download a sample**: the browser saves `polar-sample.csv`.
   Press **Add polar**: the same line is still on screen beside the open form.
2. **The saved file imports without an edit.** In the import form choose the downloaded
   `polar-sample.csv`, type `shared class file` in the **Source** field, and press **Save polar**.
   The set's row and the line above the chart read `source: shared class file · loaded <today>`,
   the provenance line ends with `· type: J/120 (Generic)`, the polar strip names `polar-sample`,
   and the same-table line in the **Boat and polar** card, above `Sail-change margin, %`, reads
   `No other boat reads J/120 (Generic)'s table.` Press **Plan the route**: the plan runs. Press
   **Show polar chart**: the curve draws.
3. **A type with no table says so.** Create a boat whose type has no polar table through the API:
   `curl -s -X POST http://localhost:8000/v1/boats -H 'content-type: application/json' -d '{"name":"No polar test","type":"J/105"}'`.
   Reload 5173, open **Plan Setup**, choose `J/105 - No polar test` in **Boat and polar**, set
   **Start date** and **Start time** again, and press `Imported from small-clean-course.gpx` in
   **Available courses** if the marks are not on the chart. **Polar sets** reads `The type J/105 has no polar. Load a
   table below, or choose a boat of a type that has one: without a polar no plan can be made.`
   There is no **Show polar chart** button and no **Seed the J/120 polar** button. The sentence
   under the ticks reads `The type J/105 has no polar set yet: load its table in Boat and polar, or
   choose a boat of a type that has one, then plan.` and **Plan the route** is absent.
4. **The upload is the way in.** On `J/105 - No polar test` the import form is already open under
   **Polar sets**. Choose `polar-sample.csv`, type `shared class file` in **Source**, and press
   **Save polar**: the row appears, the **Boat and polar** tick fills, the sentence goes and
   **Plan the route** appears without a reload. Press **Plan the route**: the plan runs. Press
   **Show polar chart**: the curve draws, and the line above the chart ends with `· type: J/105`.
5. **The API refuses the old route.** `POST /v1/boats/1/polar-sets/seed` answers 404 or 405, so a
   script written against the old build fails loudly rather than storing a table nobody brought. The
   command, and the number it must print: `curl -s -o /dev/null -w '%{http_code}' -X POST
   localhost:8000/v1/boats/1/polar-sets/seed`.

Steps 2 and 4 need SCRUM-1211 (PR #365): before it, a reload was needed for the card, the type
label, the tick and **Plan the route** to follow the upload.

## SCRUM-955 — the modal's three cards

**Goal:** Show that the planning modal's three cards and one bar read as agreed.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173 and press **Upload GPX**, then **Marks for course**; choose the path the load command
printed (answer **Replace them** if asked), so a saved race and the course are on the chart. Open
**Plan Setup** on a desktop window.

1. **Three cards and one bar.** Open **Plan Setup**: **Available courses**, **Boat and polar** and
   **Start** are three cards in that order, and the bar with the three ticks sits under them. There is
   no introduction line above the courses and no second polar card. ✅ / ❌ / ⚠️
2. **The polar is inside the boat card.** **Polar sets**, its rows, **Add polar**, the **i**, **Show
   polar chart** and the speed form sit inside **Boat and polar**, under the sail-change margin. The
   curve and the speed form appear only after the press, and the form sits at the top of the open
   graph, above the curve (SCRUM-964, SCRUM-1236). ✅ / ❌ / ⚠️
3. **One row of two ways.** The boat field and **Import polar** stand on one row. ✅ / ❌ / ⚠️

## SCRUM-1015 — three cards, and no polar shipped

**Goal:** Show that the three cards read as agreed with no polar shipped and no seed button.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173 and press **Upload GPX**, then **Marks for course**; choose the path the load command
printed (answer **Replace them** if asked), so a course is on the chart. Open **Plan Setup** on a
desktop window and choose a boat whose type ships no table in **Boat and polar**. The version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

>>> SCRUM-955 — the modal's three cards

Run the command before step 1: it prints the path of the clean course file. A fresh store has no
race and seeds three boats, each with its class table: in **Plan Setup**, press **Save the race** in
the **Race** card below **Boat and polar** (the defaults are fine), press **Upload GPX**, then **Marks for course**,
choose the printed file, and wait for the marks. Choose `J/120 - Generic` in **Boat and polar**; it
has the `J/120 class table`.

1. **Three cards and one bar.** With `J/120 - Generic` chosen, **Available courses**, **Boat and
   polar** and **Start** are three cards in that order, and the bar with the three ticks sits under
   them. There is no introduction line above the courses and no second polar card.
2. **The polar is inside the boat card.** **Polar sets** lists `J/120 class table`; **Add polar**,
   the **i**, **Show polar chart** and the speed form sit inside **Boat and polar**, under the
   sail-change margin. The curve itself appears only after the press (SCRUM-964).
3. **One row of two ways.** The boat field and **Import polar** stand on one row.

>>> SCRUM-960 — no polar ships

Add a boat whose type has no table:
`curl -s -X POST http://localhost:8000/v1/boats -H 'content-type: application/json' -d '{"name":"No polar test","type":"J/105"}'`.
Reload 5173, open **Plan Setup**, and choose `J/105 - No polar test` in **Boat and polar**.

4. **A boat with no table.** With `J/105 - No polar test` chosen, **Boat and polar** shows `The
   type J/105 has no polar: load a table with Import polar, or choose a boat of a type that has
   one. No plan can be made without it.` directly under the boat selector, above the ORC note
   (SCRUM-1237). **Polar sets** has no rows and
   its import form is already open under `The type J/105 has no polar. Load a table below, or
   choose a boat of a type that has one: without a polar no plan can be made.` The bar under the
   cards says `The type J/105 has no polar set yet: load its table in Boat and polar, or choose a
   boat of a type that has one, then plan.` (SCRUM-1041)
5. **No seed button, and no curve.** There is no **Seed the J/120 polar** button on the page, no
   **Add polar** button while the import form is open, and no **Show polar chart** button: no set
   exists and the panel does not draw a curve.

## The standing pass, before a release cut

**Goal:** Show that the page passes the standing checks before a release cut.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the command makes the course and the saved
plan on the leg and prints the label to open under **Saved plans**.

**Initial app state:** Open the run page on 5173, press **Saved plans** and open
`san-juan-1025-plan — a sail change at a mark`, so the race, the course and the saved plan are on
the chart and the schedule offers **Print the plan**. Press **Show panels** to open the schedule
drawer. Step 1 is run after a cold load with no course.

- Cold load with no course: the chart draws at its default view, with no error toast. ✅ / ❌ / ⚠️
- Import the 20-mark course on a cold page: the fit happens **after** the chart draws. The symptom to
  watch for is a course that stays off screen until you touch the map (SCRUM-789, 814, 815).
  ✅ / ❌ / ⚠️
- `?debug-map=1`, then an import: `window.__mapTrace` records `fit:apply` with a camera that actually
  changed. ✅ / ❌ / ⚠️
- Plan, then the schedule appears; the GPX and the CSV export name the same marks in the same order,
  and the GPX description carries the shorter notice. ✅ / ❌ / ⚠️
- Choose a boat whose polar list cannot be read: the error names it, and the bar says a polar set is
  needed in **Boat and polar**. Nothing is stuck behind a disabled button, because there is no plan
  control until the three are set (SCRUM-878, SCRUM-937). A plan call that never answers gives up
  inside a minute and says so rather than leaving the panel waiting for ever. ✅ / ❌ / ⚠️
- Set the start to the current hour and read the line under the model: the values arrive, and the
  provenance line says the window starts at the next whole hour (SCRUM-858). A start time that is
  wholly in the past still asks the archive, with no note. ✅ / ❌ / ⚠️
- Print the plan on a chart that may be copied: the sheet under **The chart** carries the picture,
  the track line, the marks in their shapes and the sail chips, after a pan as well (SCRUM-877).
  The dialog waits for the picture to decode, and prints without it after a moment and a half if
  the browser never says it loaded. ✅ / ❌ / ⚠️
- Print the plan, close the dialog, then print again: the second press opens the dialog too, and
  the copy still comes off the page after the close (SCRUM-875). ✅ / ❌ / ⚠️
- Refresh, open route planning, choose a course from the leg's list: the chart moves to that course
  rather than staying at the default view (SCRUM-861). Choosing a second stored course moves it
  again. ✅ / ❌ / ⚠️
- With the schedule drawer open, open a saved plan: the chart fits its course and every mark stays
  clear of the drawer's left edge, with no mark under the panel (SCRUM-1039). Pan away and zoom out
  afterwards: the fit was a starting view, not a lock, and the marks still answer drags. ✅ / ❌ / ⚠️
- Feedback → a ticket: reading the filed issue shows `System` as this repository and the three browser
  lines — timezone, user agent, viewport — as real values rather than `unknown`, both filled by the
  dialog and the configured pair rather than typed by anyone (SCRUM-854). The viewport line reads
  `<width>x<height> @<ratio>, screen <width>x<height>` for the window, its pixels per CSS pixel and
  the screen it sat on, so a report alone says what display it came from (SCRUM-1047). `[agent]` only on agent
  writes, and the estimate, are still a person's to confirm. A subject of about 90 characters is
  fully visible while it is typed and arrives as the issue's summary: the field and the endpoint
  both stop at 100 (SCRUM-865). ✅ / ❌ / ⚠️
- Save the plan: type a name under the schedule and press **Save this plan**. The row appears in
  **Saved plans** with its date, distance and warning count, and reopening it shows the same numbers
  (SCRUM-839, SCRUM-971). ✅ / ❌ / ⚠️
- `./dev verify`, and the stack smoke test (POST a boat through `/v1`, read it back through nginx).
  ✅ / ❌ / ⚠️

## SCRUM-1039 — a saved plan fits clear of the drawer

**Goal:** Show that the chart fits a saved plan clear of the drawer and the fit is not a lock.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan,
and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 and press **Saved plans** so
`san-juan-1025-plan — a sail change at a mark` is listed. Press **Show panels** to open the schedule
drawer over the chart, and leave the plan unopened for step 1.

>>> The standing pass, before a release cut

1. **The fit starts clear.** With the schedule drawer open, open the saved plan: the chart fits its
   course and every mark stays clear of the drawer's left edge, with no mark under the panel.
2. **The fit is not a lock.** Pan away and zoom out afterwards: the fit was a starting view, not a
   lock, and the marks still answer drags.

## SCRUM-956 — a hole is water

**Goal:** Show that a hole in a chart polygon is water and a route through it is clear.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: no stack and no browser are needed; the shipped San Juan chart comes
with the repository and the geometry is unit-tested. A terminal in the repository root is all this section needs. The
version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test
and goes to triage.

**Initial app state:** none — no page is used; run the API's geometry tests from a terminal in the
repository root.

1. **A hole is kept.** `read_noaa` of a feature whose `coordinates` hold a second ring returns one
   obstacle with one hole, and the hole's first corner is the ring's first corner in latitude first.
   ✅ / ❌ / ⚠️
2. **A route through the hole is clear.** With a shoal that has a hole, a route drawn wholly inside
   the hole has no finding, and one that leaves the hole for the ring is blocked where it leaves.
   ✅ / ❌ / ⚠️
3. **A second part is its own area.** A `MultiPolygon` becomes one obstacle per part, named
   `part 1`, `part 2`, so a finding says which part the route crossed. ✅ / ❌ / ⚠️
4. **A broken ring is refused, not read.** A ring with two corners, a hole outside its own ring, and
   a hole that crosses itself each answer with a refusal naming the ring. ✅ / ❌ / ⚠️

## SCRUM-957 — a chart recording for the raced water

**Goal:** Show that a chart recording for the raced water loads, fences Deception Pass and needs no network.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. Work from a terminal in the API's folder, with
the network on for the recording step only and the stack running so step 3 can make a plan. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** none — no page is needed until step 3, which plans a leg through Deception
Pass on the run page at 5173.

1. **The boxes are named.** `uv run python scripts/record-chart.py --list` prints
   `deception-wasp`, `cattle-pass` and `admiralty-inlet` with their extents, and an unknown name
   answers which boxes exist and exits 2. ✅ / ❌ / ⚠️
2. **The recorded set loads.** `uv run python -c "from app import chart_data; print(len(chart_data.load().obstacles))"`
   prints 233 in under a second, and the source line names every cell of every recording. ✅ / ❌ / ⚠️
3. **Deception Pass is fenced.** Plan a leg through Deception Pass: the check reports the charted
   shoal or land it crosses, with the cell and the day in the warning, rather than clear water. This
   step needs a plan, so its start is inside the recorded days or the stack is live: see the block
   above (SCRUM-971). ✅ / ❌ / ⚠️
4. **A recording is made and written.** `uv run python scripts/record-chart.py cattle-pass` writes
   `app/data/chart/noaa-enc-cattle-pass.geojson` and prints its size, which is the box a course there
   would need; `git status` shows one untracked file, deleted after the check (SCRUM-961). ✅ / ❌ / ⚠️
5. **No test needs the network.** `uv run pytest -q tests/test_record_chart.py` passes with the
   network off. ✅ / ❌ / ⚠️

## SCRUM-1074 — the recorded weekend answers offline

**Goal:** Show that the recorded weekend answers the readout and a plan offline.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`, with the network off. The course is
`Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`; the load command prints the GPX path to
choose in the page. The version check passes (`./dev version` agrees with the page footer and the checkout); a version
mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173. Open **Plan Setup**, press **Upload GPX**, then **Marks for course**
and choose the path the course command printed (answer **Replace them** if asked), press **Save the race** in the **Race** card, choose
`J/120 - Generic` in **Boat and polar**, and press **Done** so **Plan Setup** is closed and the
conditions readout sits at the chart's top right. No plan is needed until step 2. Open DevTools on
its **Network** tab.

1. **The readout answers with no network.** The conditions readout at the chart's top right shows
   Wind, Current, Waves and Tide, each with its source line, and no alert. The waves read
   `ref. only` and the tide names Friday Harbor.
2. **A plan on the recorded day.** Open **Plan Setup**, choose a start on 7 November 2026, and
   press **Plan the route**: the schedule appears, and every leg carries a wind and a current.
3. **A day past the recording is refused.** Set the start to a day after 8 November 2026 and plan:
   the answer names the days the recording holds, and no plan is drawn.
4. **No request leaves the machine.** In the open Network tab, the readout and the plan make
   no request that leaves localhost: every call goes to 8000 or 5173.
5. **The same numbers twice.** Reload and plan the same leg again: the wind and current are the same
   values, because the recording answers both times.

## SCRUM-959 — the SSCOFS measurement

**Goal:** Show that the page says what SSCOFS measured and routes on none of it.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: the station's own rows are in this weekend. No stack and no browser
are needed: have the SSCOFS note `notes/spike-sscofs-current.md` open in an editor, and the host on the internet for
the CO-OPS page in step 2. The note's hours are UTC with their date: the same two hours in Pacific time are 2026-12-05
19:00 and 2026-12-06 01:00. The version check passes (`./dev version` agrees with the page footer and the checkout); a
version mismatch is a stop test and goes to triage.

**Initial app state:** none — no page is used; the note is open in an editor.

1. **The page says what it measured.** Open `notes/spike-sscofs-current.md`: it names the station
   (`PUG1701`, Deception Pass, bin 18), the two hours with their date, and the two readings, the
   model's and the station's. ✅ / ❌ / ⚠️
2. **The numbers are the station's.** Ask CO-OPS for the same station, bin and day:
   `curl -sS "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=currents_predictions&application=sailboat-race-routing&begin_date=20261206&end_date=20261206&station=PUG1701&time_zone=gmt&units=english&format=json&bin=18&interval=60"`.
   The rows at `03:00` and `09:00` read 1.94 kn towards 270° and 2.45 kn towards 96°: the note's two
   station rows. The station's own page is
   [tidesandcurrents.noaa.gov/noaacurrents/?id=PUG1701](https://tidesandcurrents.noaa.gov/noaacurrents/?id=PUG1701).
   ✅ / ❌ / ⚠️
3. **Nothing routes on it.** In the repository root, `grep -rn SSCOFS apps/api/app apps/web/src`
   prints nothing: no field, no route and no plan reads it. The note says what was not measured.
   ✅ / ❌ / ⚠️

## SCRUM-958 — the current of each pass

**Goal:** Show that each pass reads its current and the readout still answers offline.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded` (the recorded weekend, no network), or
`./dev up` with the network on. The version check passes (`./dev version` agrees with the page footer and the
checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. Make a course whose marks
lie near Wasp Passage and near Deception Pass: import a course and move its marks into place. Choose a boat whose draft is on file
(`J/120 - Generic`) and set the start to 7 November 2026, so **Plan the route** is live.

1. **The field names its stations.** Plan the route, then open the schedule (the drawer on the
   right, headed **Schedule**): the notes above the legs carry `current: the CO-OPS prediction
   stations within 20 nm of each point, blended as vectors at the hour the boat is there, each at
   the bin nearest the boat's draft`. Nothing on screen says one station stood for the whole
   course. ✅ / ❌ / ⚠️
2. **Two passes, two currents.** The current at a mark near Wasp Passage and the current at a mark
   near Deception Pass are different vectors at the same hour, and each is the set its own station
   publishes. The schedule's per-leg readings show it. ✅ / ❌ / ⚠️
3. **A gap is named.** Plan a course well outside every station's 20 nm: the field line says no
   station was within range at N point(s) and that the series' current was held there, rather than
   showing a held vector as a sampled one. ✅ / ❌ / ⚠️
4. **The conditions readout still answers.** The readout is the panel at the top right, **Conditions
   at HH:MM**. It reads the course's start mark, or the chart centre when no course is drawn: to
   read a point in the San Juans, draw the course from a mark there, or leave the course empty and
   pan the chart until the point is in the middle. Its **Current** row names the station and the age
   of the reading, at the station's shallowest published bin, because the readout carries no boat.
   ✅ / ❌ / ⚠️
5. **Offline, every pass still reads a current.** On `./dev up --recorded`, plan a course from
   2026-11-07 with marks near Deception Pass, Wasp Passage and Cattle Point: each point reads a
   current, and the field line names the station that answered it (SCRUM-969). ✅ / ❌ / ⚠️

## SCRUM-972 — three classes on a fresh store

**Goal:** Show that three seeded boats plan on a fresh store and a crew's own boat gets no table.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load small-clean-course`. The upload is `polar-sample.csv`: `./dev data load polar-sample`; the command
prints the file path to choose in the boat's polar view.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
course the set names (answer **Replace them** if asked), then open **Plan Setup** and set the start
in **Start** to 7 November 2026, 10:00.

1. **Three boats are there.** The boat list holds `J/120 - Generic`, `San Juan 24 - Generic` and
   `Olson 25 - Generic`, and the J/120 leads. ✅ / ❌ / ⚠️
2. **Each one plans without an upload.** Choose each boat in turn and press **Plan the route**: the
   schedule appears, with no **Import polar** step first. A pass reads three things for each boat:
   the schedule's heading names that boat, its first row names a sail (the main plus a headsail or a
   kite), and no leg carries a sail warning. A boat that shows an empty schedule, a `422` or a sail
   warning has failed this step. ✅ / ❌ / ⚠️
3. **Each table says what it is.** Under the polar, the J/120's source names WindRegatta; the other
   two name the owner's estimate and say they are not an ORC or ORR certificate. The confidence
   reads `generic` for the J/120 and `estimated` for the other two. ✅ / ❌ / ⚠️
4. **A boat a crew adds is not given a table.** Add a boat of a hull no crew stored (`J/105`): it
   shows `This boat has no polar set yet: upload its ORC or PHRF table in Boat and polar, then
   plan.` ✅ / ❌ / ⚠️
5. **A table a crew uploaded is kept.** Upload the file the polar command printed on `Olson 25`
   from the hull's page, restart the stack (`./dev down; ./dev up --recorded`), and the hull
   still shows the uploaded source, not the shipped one. ✅ / ❌ / ⚠️

## SCRUM-1012 — the three seeded boats plan on a fresh store

**Goal:** Show that the three seeded boats plan on a fresh store and their tables say what they are.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load san-juan-offshore`. The upload is `polar-sample.csv`: `./dev data load polar-sample`; the command
prints the file path to choose in the boat's polar view.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
course the set names (answer **Replace them** if asked), then open **Plan Setup** and set the start
in **Start** to 7 November 2026, 10:00.

>>> SCRUM-972 — three classes on a fresh store

1. **Three boats are there.** The boat list holds `J/120 - Generic`, `San Juan 24 - Generic` and
   `Olson 25 - Generic`, and the J/120 leads.
2. **Each one plans without an upload.** Choose each boat in turn and press **Plan the route**: the
   schedule appears, with no **Import polar** step first. A pass reads three things for each boat:
   the schedule's heading names that boat, its first row names a sail (the main plus a headsail or a
   kite), and no leg carries a sail warning. A boat that shows an empty schedule, a `422` or a sail
   warning has failed this step.
3. **Each table says what it is.** Under the polar, the J/120's source names WindRegatta; the other
   two name the owner's estimate and say they are not an ORC or ORR certificate. The confidence
   reads `generic` for the J/120 and `estimated` for the other two.
4. **A boat a crew adds is not given a table.** Add a boat of a hull no crew stored (`J/105`): it
   shows `This boat has no polar set yet: upload its ORC or PHRF table in Boat and polar, then
   plan.`
5. **A table a crew uploaded is kept.** Upload the file the polar command printed on `Olson 25`
   from the hull's page, restart the stack (`./dev down; ./dev up --recorded`), and the hull
   still shows the uploaded source, not the shipped one.

## SCRUM-966 — a stored boat, edited and removed

**Goal:** Show that a stored boat saves, edits, deletes after a question and leaves saved plans untouched.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
course the set names (answer **Replace them** if asked), then open **Plan Setup**, press **Save the race** in the **Race** card, choose
`J/120 - Generic` in **Boat and polar**, and set the start in **Start** to today and a time a few
hours ahead. Leave the plan unmade.

1. **Add boat after a save.** The card's **Add boat** is there with a boat chosen. Press it, name the
   boat `Margaret II`, keep `J/120`, and press **Save the boat**: the list holds two boats and the new
   one is chosen. ✅ / ❌ / ⚠️
2. **Two rows that would read the same.** Save a second `J/120` called `Margaret II`: both rows read
   `J/120 - Margaret II — saved <date>`, each with its own date, and every other row stays short.
   ✅ / ❌ / ⚠️
3. **Edit.** Press **Edit boat**: the form opens on the chosen boat's own values. Change the draft to
   `2.20` and press **Save the changes**: the row keeps its place, the polar is the same table, and the
   depth notice reads the new draft. ✅ / ❌ / ⚠️
4. **Delete asks first.** Press **Delete boat**: the card asks `Delete J/120 - Margaret II? A saved
   plan keeps its own numbers.` Nothing is removed until **Delete it**. ✅ / ❌ / ⚠️
5. **A saved plan is untouched.** Plan a leg with the boat, save the plan, then delete the boat: the
   saved plan still opens with its own numbers and its own boat name. ✅ / ❌ / ⚠️
6. **The table's other readers.** With two boats of one hull, the card's line reads
   `Also read by J/120's table: <the other boat>`. Delete one and the line says no other boat reads
   it. ✅ / ❌ / ⚠️

The eyes settle the rows and the question; the label rule, the edit, the delete and the empty store are
covered by `apps/web/src/RunPage.test.tsx`, `apps/web/src/boats.test.ts` and
`apps/api/tests/test_api.py`.


## SCRUM-1014 — the boat form's dimensions follow the class and the units

**Goal:** Show that the boat form's dimensions follow the class and the units setting.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173 and open **Plan Setup** on a desktop window. A
fresh store has no race: press **Save the race** in the **Race** card below **Boat and polar** (the
defaults are fine), press **Upload GPX**, then **Marks for course**, choose the path the load command printed, and
wait for the marks. The row `Imported from small-clean-course.gpx` is in **Available courses** and
is chosen. The boat form follows the unit in **Settings**: a fresh browser opens on Nautical (`m`);
a browser that saved Imperial reads `ft`. A fresh store does not reset **Settings**.

>>> SCRUM-966 — a stored boat, edited and removed

4. **Delete asks first, and a saved plan is untouched.** With **Start date** and **Start time** set,
   choose `J/120 - Margaret II` in **Boat and polar**, press **Plan the route**, and save the plan
   under the schedule. Press **Delete boat**: the card asks `Delete J/120 - Margaret II? A saved plan
   keeps its own numbers.` Press **Delete it**: the boat goes from the list, the three seeded boats
   remain, and the saved plan still opens with its own numbers and its own boat name.

Covered by `apps/web/src/RunPage.test.tsx` (the class values, the units and a stored boat's own
values), `apps/web/src/boats.test.ts` and `apps/api/tests/test_api.py` (the edit and delete).

## SCRUM-1043 — one line about the weather, and no box

**Goal:** Show that one plain weather line replaces the box and the print carries it.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up --recorded`. The stack seeds three boats, one per class
table. The course is `Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`. Nothing is made by
hand: every file this section needs is in the repository. The version check passes (`./dev version` agrees with the
page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card, then open **Boat and polar**.
choose `J/120 - Generic`, which reads the `J/120 class table`. In **Available courses**, press
**Upload GPX**, then **Marks for course**, choose the path the course command printed, and answer **Replace them with
the file** when the chart already holds marks. In **Start**, set the start to 7 November 2026 and
press **Plan the route**: **Plan Setup** closes and the schedule opens in the drawer.

1. **No box, no red squares.** The schedule opens with no warning-coloured paragraph: no `Illustrative` box, no polar badge or margin sentence above the table, and no tinted panel with markers. The conditions sentence above the table is one plain sentence, with no box and no marker (SCRUM-1096). ✅ / ❌ / ⚠️
2. **One plain line.** A muted line reads `Wind and current: <the source and the hour>, read at …`,
   with no other fallback line. ✅ / ❌ / ⚠️
3. **Where the rest is read.** Open **Plan Setup** again: the polar's name and source stand on the
   polar card, and the sail-change margin with its own sentence on the boat card. Press **Done** to
   close it again. ✅ / ❌ / ⚠️
4. **The sheet carries the same line.** Print the plan: the printed plan shows the same weather
   line, word for word. ✅ / ❌ / ⚠️

Covered by `apps/web/src/Schedule.test.tsx`, `apps/web/src/PlanPrint.test.tsx` and
`apps/web/src/RunPage.test.tsx`.

## SCRUM-996 — the weather on the chart is the weather on the sheet

**Goal:** Show that the weather read on the chart is the weather printed on the sheet at that hour.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`: `./dev up` — the readout at the page's opening hour needs live
weather, which needs the network. The course is `Imported from san-juan-offshore.gpx`:
`./dev data load san-juan-offshore`, which prints the GPX path after the stack runs. The version check passes
(`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

**Initial app state:** Open the run page on 5173. Open **Plan Setup**. On a fresh store the **Race**
card shows below **Boat and polar**: press **Save the race** in it (the defaults are fine). Press
**Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if
asked), choose `J/120 - Generic` in **Boat and polar**, and press **Done** so **Plan Setup** is
closed and the conditions readout at the chart's top right shows its four rows. No plan is needed
until step 2.

>>> SCRUM-738 — the chart's conditions

1. **The panel.** Top right, under the bar: `Conditions at HH:MM`, the place and its coordinates,
   then Wind, Current, Waves and Tide — each with a line under it naming the source, the mode and how
   many hours old the copy is. Write down the hour, the wind and the current.
2. **The plan at that hour.** Open **Plan Setup**, set **Start date** to today and **Start time** to
   the hour the readout names, and press **Plan the route**: the schedule opens in the drawer. Close
   the drawer with its **×** to see the plan: a drawn line runs from the start mark to the last
   mark.

>>> SCRUM-830 — the printed plan

3. **The glyphs.** The checkbox is at the chart's top left, labelled **Weather glyphs**; turn it on
   and a key appears under it. The chart draws a wind and a current glyph at each sampled point of
   the plan.
4. **The sheet carries the same hour.** Press **Print the plan (map and tables)** in the schedule
   drawer: the sheet's weather line names that hour and that source, and the picture carries the
   glyphs and the key's sentence in the caption.
5. **One reading, two views.** Close the schedule drawer with its **×** so the readout at the top
   right is visible. Compare a glyph beside a mark with the readout: the wind's direction and speed
   are the readout's for that hour, not another hour's. Turn the box off, press **Plan Results** in
   the top bar to open the drawer again, press **Print the plan (map and tables)** and print again:
   the picture has no glyphs and the weather line is unchanged.

What the eyes settle is that the chart and the sheet show one weather; the line's words are covered
by `apps/web/src/PlanPrint.test.tsx`.

The two polar files, `polar-sample` and `polar-sample-broken`, belong to SCRUM-951 and SCRUM-960, not
to this section: a polar is what makes a plan run, not what this line says.

## SCRUM-1042 — the polar's planning-only sentence

**Goal:** Show that the polar's planning-only sentence shows on the card and the sheet.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. Press
**Upload GPX**, then **Marks for course** and choose the course the set names (answer **Replace them** if asked),
press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set a start in **Start**. Leave **Plan Setup**
open.

1. **The card carries it.** Under **Polar sets**, below the chart, the card reads `The boat and polar
   data are used for planning purposes only and are not certified to be correct.` No confidence badge
   sits beside the set, and no screen reads `generic seed — not verified`. ✅ / ❌ / ⚠️
2. **The sheet carries it.** Press **Plan the route** (the schedule opens in the drawer), then press
   **Print the plan (map and tables)**: the same sentence stands at the foot of the printed plan,
   word for word. ✅ / ❌ / ⚠️

The two copies are one constant; `apps/web/src/PolarView.test.tsx` and
`apps/web/src/PlanPrint.test.tsx` hold each end of it.

## SCRUM-1041 — a type with no polar cannot be planned

**Goal:** Show that a type with no polar names both ways out and stays unticked.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
course the set names (answer **Replace them** if asked), then open **Plan Setup**, press **Save the race** in the **Race** card. In
**Boat and polar**, press **Add boat**, name the boat, choose a hull nobody stored a table for (e.g.
`J/105`), and press **Save the boat** so the new boat is chosen. In **Start**, set the start to
today and a time a few hours ahead so the start tick is set.

1. **The card names the type and both ways out.** In **Boat and polar**, directly under the boat
   selector and above the ORC note, the card says `The type <name> has no polar: load a table with
   Import polar, or choose a boat of a type that has one. No plan can be made without it.`
   **Polar sets** says `The type <name> has no polar.` then names the upload below and the choice
   of a boat of a type that has one (SCRUM-1237). No curve and no **Show polar chart**. ✅ / ❌ / ⚠️
2. **The tick stays empty.** With two marks drawn and a start set, **Boat and polar** stays an open
   circle, the list under it names the type with no polar, and **Plan the route** is absent. ✅ / ❌ / ⚠️
3. **A table makes it ready.** Load a table for that type: the circle fills, the sentence goes, and
   **Plan the route** appears. The card names the type whose polar it reads. ✅ / ❌ / ⚠️

The gate and the two sentences are covered by `apps/web/src/RunPage.test.tsx` and
`apps/web/src/PolarView.test.tsx`.

## SCRUM-1092 — the schedule card names the type with no polar too

**Goal:** Show that the empty schedule card names the type with no polar and no plan reaches the chart.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. Create a boat whose type holds no polar table through the API:
`curl -s -X POST http://localhost:8000/v1/boats -H 'content-type: application/json' -d '{"name":"No polar test","type":"J/105"}'`.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race**
card. Press **Upload GPX**, then **Marks for course** and choose the course the set names (answer **Replace them** if asked). In
**Boat and polar**, choose `J/120 - Generic`; in **Start**, set a start date and time. Press **Plan the route**. In
**Saved plans**, in the **Plan name** field, type `Round 1092` and press **Save this plan**; the row `Round 1092` is in
the list and marked `on screen`. In **Boat and polar**, choose `J/105 - No polar test`. Press **Done** to close
Plan Setup. If the schedule drawer is closed, press **Plan Results** in the top bar to open it.

1. **The card says why it is empty.**
   **Action:** Look at the schedule drawer.
   **Expected:** the drawer reads **No plan yet** and, under it, `The type J/105 has no polar set yet: load its table in Boat and polar, or choose a boat of a type that has one, then plan.`
   **Action:** Open **Plan Setup** and read the line under the ticks.
   **Expected:** the line under the ticks is the same no-polar warning.
2. **Nothing puts a plan on the chart.**
   **Action:** In **Plan Setup**, look for **Plan the route**.
   **Expected:** **Plan the route** is absent.
   **Action:** In **Saved plans**, press **Open** on `Round 1092`.
   **Expected:** Pressing **Open** puts no track over the water, and the schedule drawer keeps the warning that the type has no polar set.

The refusal, the sentence and the two states are covered by `apps/api/tests/test_api.py` and
`apps/web/src/RunPage.test.tsx`.

## SCRUM-1040 — every polar says where its numbers come from

**Goal:** Show that every polar names its source and day on the card and in the plan's files.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`; the command prints the file path to choose in the boat's polar view.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card, then open **Boat and polar**.
choose a boat whose type carries a table (`J/120 - Generic`); **Add polar** is offered under its
polar set. A course is needed only at step 4.

1. **The upload asks for the source.** Open **Add polar**: the Source field asks for one line, and its
   placeholder names a designer's table, a measurement run or a rating office. ✅ / ❌ / ⚠️
2. **The card names it, with its day.** Import with `ORC 2026 certificate` in Source: the set's row
   and the line above the chart read `source: ORC 2026 certificate · loaded <day>`. ✅ / ❌ / ⚠️
3. **An empty source reads in words.** Import a second table with Source left empty: the row reads
   `source: source not given`, never a blank. ✅ / ❌ / ⚠️
4. **The plan's files carry the line.** Plan a leg with that table and export the CSV and the PDF: the
   CSV's last line starts `# polar: ..., source: source not given`, and the PDF's summary prints the
   same source. ✅ / ❌ / ⚠️

The storage, the empty line and the exports are covered by `apps/api/tests/test_api.py`,
`apps/api/tests/test_exports.py`, `apps/api/tests/test_pdf.py` and `apps/web/src/PolarView.test.tsx`.

## SCRUM-1000 — a polar names its source

**Goal:** Show that a polar upload asks for its source and the card and the paper name it.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`. The course is `Imported from small-clean-course.gpx`:
`./dev data load small-clean-course`; the command prints the file path to choose in the boat's polar view. The polar
command prints the file path to import in the boat's polar view, and the course command prints the GPX path to import.

**Initial app state:** Open the run page on 5173 and open **Plan Setup**. Press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked), so the
marks are on the chart. Press **Save the race** in the **Race** card. In **Boat and polar**, choose a boat whose type carries a table (`J/120 -
Generic`), and set a start in **Start** to today and a time a few hours ahead. No plan is needed.

>>> SCRUM-1040 — every polar says where its numbers come from

1. **The upload asks for the source.** Open **Add polar**: the Source field asks for one line, and its
   placeholder names a designer's table, a measurement run or a rating office.
2. **The card names it, with its day.** Import with `ORC 2026 certificate` in Source: the set's row
   and the line above the chart read `source: ORC 2026 certificate · loaded <day>`.
3. **An empty source reads in words.** Import a second table with Source left empty: the row reads
   `source: source not given`, never a blank.

>>> SCRUM-1041 — a type with no polar cannot be planned

4. **The card names the type and both ways out.** Add a boat of a hull nobody stored, then open
   **Plan Setup** on it: **Polar sets** says `The type <name> has no polar.` then names the upload
   below and the choice of a boat of a type that has one. No curve and no **Show polar chart**.
5. **The tick stays empty.** With two marks drawn and a start set, **Boat and polar** stays an open
   circle, the list under it names the type with no polar, and **Plan the route** is absent.
6. **A table makes it ready.** Load a table for that type: the circle fills, the sentence goes, and
   **Plan the route** appears. The card names the type whose polar it reads.

The gate and the two sentences are covered by `apps/web/src/RunPage.test.tsx` and
`apps/web/src/PolarView.test.tsx`.

## SCRUM-998 — security headers

**Goal:** Show that the page and the proxied health route carry the security headers and the map still draws.

**System setup:** `Imported from small-clean-course.gpx`. Start the plain composed stack with `./dev down -v; ./dev stack` (or
`docker compose up --build`) and open the page at 8080, not 5173: `./dev up` serves 5173, and Vite adds no page
headers. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between
the checkout and the page is a stop test and goes to triage. Then run `./dev data load small-clean-course`; the load
prints the course path for the page to import.

**Initial app state:** Open the page at 8080, press **Upload GPX**, then **Marks for course** and choose the course
the set names (answer **Replace them** if asked), then open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic`
in **Boat and polar**, set a start, and press **Plan the route**: the schedule opens in the drawer.
Close the drawer with its **×** to see the plan drawn on the chart.

1. **The page carries the four headers.** In a terminal,
   `curl -sI http://localhost:8080/` names `Content-Security-Policy`, `X-Content-Type-Options:
   nosniff`, `Referrer-Policy: no-referrer` and `X-Frame-Options: DENY`, each once. ✅ / ❌ / ⚠️
2. **The proxied health route carries them too, once.** `curl -sI http://localhost:8080/health`
   shows the same four and no second `Content-Security-Policy` line. ✅ / ❌ / ⚠️
3. **The map still draws under the policy.** On the page, switch the base to **NOAA**, then
   **OpenWater**, then **Esri Satellite**, and tick **Depth** and **Seamarks**: each draws, the
   next tile loads as the chart moves, and the browser's console shows no refusal naming this page.
   ✅ / ❌ / ⚠️

The header values, the single copy and the bundle route are covered by `apps/api/tests/test_web.py`
and the stack smoke test in `.github/workflows/images.yml`; this section is the policy's effect on the
map, which only a browser shows.

## SCRUM-1021 — the zoom control clears the panels

**Goal:** Show that the zoom control clears the panels and no panel overlaps another.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and
the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173 at the owner's window, press **Saved plans** and
open `san-juan-1025-plan — a sail change at a mark`, so its course and plan are on the chart. Leave
the drawer closed until step 1 presses **Show panels**.

1. **Open the panels.** Press **Show panels**: the `+`/`−` group and the compass step left of the
drawer's edge, both fully on screen, and the drawer covers neither. ✅ / ❌ / ⚠️
2. **They still work.** With the drawer open, press `+` and `−` twice each: the level between them
   moves, and the chart zooms behind the drawer. ✅ / ❌ / ⚠️
3. **Narrow the window.** Drag the window to the narrowest width the planner accepts, the drawer
   still open: the group stays clear of it. ✅ / ❌ / ⚠️
4. **Close the panels.** Press **Hide panels**: the group returns to the chart's right edge, where it
   was before, and `+` still zooms. ✅ / ❌ / ⚠️
5. **No third overlap.** With the drawer open, the group covers neither the chart credit below it nor
   the conditions readout above it. ✅ / ❌ / ⚠️

The eyes settle where the group sits; the drawer's width and the group's two offsets are covered by
`apps/web/src/MapControls.test.tsx`.

## SCRUM-1023 — a searched place can be cleared

**Goal:** Show that the search control clears a place from the chart and a second search replaces the first.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page.

**Initial app state:** Open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the
course the set names (answer **Replace them** if asked), so the course is on the chart. The
**Location search** field is in the top bar.

1. **A search marks the place.** Type a place in **Location search** and pick a result: the chart
   flies there, rings the place and names it in a pill, and the bar carries a control reading
   `× <the place>`. ✅ / ❌ / ⚠️
2. **The control clears it.** Press that control: the pill and the ring go, the chart stays where it
   was, and the course's marks and any plan are unchanged. ✅ / ❌ / ⚠️
3. **A second search replaces the first.** Search again for a different place: one pill is on the
   chart, not two, and the bar's control names the new place. ✅ / ❌ / ⚠️
4. **The control is in the bar, not over the water.** With a place marked, the pill covers no mark's
   frame, and the bar's row still fits at the owner's window. ✅ / ❌ / ⚠️

The eyes settle the pill, the ring and the bar's fit; the clear and the replacement are covered by
`apps/web/src/App.test.tsx`.

## SCRUM-1024 — the time bar moves the plan

**Goal:** Show that the time bar moves the boat and the schedule row agrees while the drawer keeps the hour.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and
the saved plan, and stops if the plan is already there.

**Initial app state:** Open the run page on 5173, press **Saved plans** and open
`san-juan-1025-plan — a sail change at a mark`, then press **Show panels** so the schedule drawer is
open over the chart.

1. **The bar names a leg.** Under the schedule's heading, one line reads `Reading at HH:MM — leg 1
   of N: WP01 → WP02`, and that leg's row carries the lighter ground. ✅ / ❌ / ⚠️
2. **A drag moves it.** Drag the bar to the middle of the plan: the line names the leg the boat is on,
   the marked row moves to it, and the warning under that leg stays with it. ✅ / ❌ / ⚠️
3. **The bar and the row agree.** The clock in the time bar and the clock in the schedule's line read
   the same minute, and the sail in the bar is that row's Sail column. ✅ / ❌ / ⚠️
4. **The end of the plan.** Drag to the far end: the last leg is marked, and its arrival is the time
   the line names. ✅ / ❌ / ⚠️
5. **The drawer keeps the hour.** Close the panels and press **Show panels** again: the line and the
   marked row are the ones the bar still names. ✅ / ❌ / ⚠️
6. **The print carries none of it.** Print the plan: the sheet has no reading line and no marked row,
   because paper has no clock. ✅ / ❌ / ⚠️

The eyes settle the marking and the fit; the leg the minute falls in and both states are covered by
`apps/web/src/Schedule.test.tsx` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1025 — the sail-change chip sits off the line

**Goal:** Show that a sail-change chip clears the line and the mark and the print keeps the chip.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` checks live weather and needs the network. The version
check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the
page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and
the saved plan, and stops if the plan is already there. A fresh seeded store with its three boats; no other set is
loaded.

**Initial app state:** open the run page on 5173, press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark`, then press **Show panels** if the schedule drawer is closed. The chart offers the **Sail changes** box at the top left; leave it off until step 1.

1. **The chip clears the line.** Turn **Sail changes** on: each chip sits above its point, and the
   track's line runs unbroken under it. ✅ / ❌ / ⚠️
2. **It clears the mark.** At the mark a change names, the chip covers neither the mark's shape and
   badge nor its leg label `WPnn`. ✅ / ❌ / ⚠️
3. **The key draws the same chip.** Under the box, one line shows the chip's own box and words, and
   says the chip sits above the line. ✅ / ❌ / ⚠️
4. **The print is unchanged.** Print the plan: the sheet's chip still sits just off the line, as
   SCRUM-830's step 3 describes. ✅ / ❌ / ⚠️
5. **Zoom.** Zoom in two steps at a chip: it keeps its gap, and it turns with no mark. ✅ / ❌ / ⚠️

The eyes settle the gap and what the chip covers; the holder and the key's words are covered by
`apps/web/src/sailMarkers.test.ts` and `apps/web/src/MapToggles.test.tsx`.

## SCRUM-1075 — the plan set loads once

**Goal:** Show that the plan test set loads once, puts the routed plan on the card and stops a second load.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the plan is already
there. The store's first leg must be the one the page opens.

**Initial app state:** open the run page on 5173 and wait for the chart to paint; the loaded course is on the chart. Leave **Saved plans** closed until step 2.

1. **One command makes the state.** `./dev data load san-juan-1025-plan` prints the set's id, the
   saved plan's name, its leg and its number of legs. The course and the plan are made, and nothing
   else is needed.
2. **The card is where the set says.** Under **Saved plans** the card reads
   `san-juan-1025-plan — a sail change at a mark`.
3. **The plan is the routed one.** Open it: the chart draws its solved line, the schedule holds
   three legs, and the sail changes at two marks.
4. **A second load stops.** Run the same command again: it stops with a sentence saying the plan is
   already saved on that leg, and no second copy appears under **Saved plans**.
5. **A deleted set loads again.** Delete the saved plan, then load the set again: one card comes
   back, not two.

## SCRUM-1030 — the sail names the plan can choose

**Goal:** Show that the boat's sail field suggests the table's names and names any name it lacks.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. A fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked), then open **Plan Setup** and press **Save the race** in the **Race** card. The boat card offers **Add boat**.

1. **The field suggests the table's names.** Press **Add boat** and put the cursor in **Sail
   inventory**: the browser offers `Mainsail`, `Genoa 1` to `Genoa 4`, `Spinnaker light`,
   `Spinnaker medium` and `Spinnaker heavy`. ✅ / ❌ / ⚠️
2. **A name the table lacks says so.** Type `Mainsail, J1`: one note appears under the field. It
   names `J1`, says the plan cannot choose it, lists the sails it can choose, and ends by saying the
   name is kept as typed. ✅ / ❌ / ⚠️
3. **One press fixes it.** Press **Use Genoa 1 for J1**: the field reads `Mainsail, Genoa 1`, and
   the note goes. ✅ / ❌ / ⚠️
4. **A name that is not close is still kept.** Type `Code zero`: the note names it and offers no
   button, and **Save the boat** keeps it in the inventory. ✅ / ❌ / ⚠️
5. **Nothing was renamed on its own.** Save a boat with `J1` still typed: the boat's row and its
   next edit show `J1`, not a sail the crew did not choose. ✅ / ❌ / ⚠️
6. **The plan still runs.** Plan a leg with the saved boat: no leg is refused, and the leg that
   cannot fly `J1` says which sail it flies instead. ✅ / ❌ / ⚠️

The eyes settle the note's wording and where it sits; the names, the folding and the suggestion are
covered by `apps/web/src/sailNames.test.ts` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1080 — the plan on the box goes round the water

**Goal:** Show that a routed plan from the box stays in water and its line carries tacks upwind.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load san-juan-1025-plan`; the load posts the course and the saved plan, and stops if the plan is already
there.

**Initial app state:** open the run page on 5173, press **Saved plans** and open `san-juan-1025-plan — a sail change at a mark`. The chart draws the routed plan on the four-mark course with the J/120. Press **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026, 10:00; leave **Plan Setup** open for step 1.

1. **There is no box.** Open **Plan Setup**: there is no Route along the water checkbox
   (SCRUM-1465); the plan always routes over the water. ✅ / ❌ / ⚠️
2. **The plan routes.** Press **Plan the route**: a plan comes back with
   no error over it, and the line on the chart is the one the router solved, not straight lines. ✅ / ❌ / ⚠️
3. **The line stays in water.** Zoom in on each leg: the line crosses no land and no charted shoal,
   and the depth notice names no gap under it. ✅ / ❌ / ⚠️
4. **A leg upwind shows its tacks.** Look at the second leg of the set's plan: it lies almost head
   to wind, so the line turns back on itself several times instead of running straight, and each
   turn is a tack. ✅ / ❌ / ⚠️
5. **The loaded plan is the routed one.** Open the set's plan under **Saved plans**: the chart draws
   its solved line, the schedule has three legs, and the sail changes at two marks. ✅ / ❌ / ⚠️

Every step is a plan with a different body, so the eyes settle the line and the water, and the body
is something the tests decide: `apps/api/tests/test_routing.py` holds the step a slow leg gets, and
`apps/api/tests/test_routing_api.py` holds the same for a plan posted at the route switch.

## SCRUM-1011 — the sail list a boat offers

**Goal:** Show that the boat's sail list offers the names the plan can choose and keeps a name typed by the crew.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`; the command prints the file path to choose in the boat's polar view.
Course: `Imported from small-clean-course.gpx`: `./dev data load small-clean-course`. A fresh seeded store with its
three boats; the polar load command prints the file to import in the boat's polar view and the course command prints
the GPX path to import.

**Initial app state:** open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked). Open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set **Start** to today and a time a few hours ahead so **Plan the route** is live. The boat card offers **Add boat** and the polar view offers **Import**. The version check passes (`./dev version` agrees with the page footer and the checkout); a version mismatch is a stop test and goes to triage.

>>> SCRUM-1030 — the sail names the plan can choose

1. **The field sits at the foot of the form.** Press **Add boat** and scroll to the bottom of the
   form: **Sail inventory** is a two-row box under the measurements, and `Comma separated list` sits
   under it.
2. **The page lists the names the plan can choose.** Under the box, the pick **The sails the plan
   can choose** holds `Mainsail`, `Genoa 1` to `Genoa 4`, `Spinnaker light`, `Spinnaker medium` and
   `Spinnaker heavy`, and the line beside **Add the sail** reads `Adds it to the list above.`
3. **A name the table lacks says so.** Type `Mainsail, J1`: one note appears under the pick. It opens
   `The plan cannot choose J1: the table it reads holds no sail by that name.`, lists the eight names
   it can choose, and ends `A name is kept as it is typed.`
4. **One press fixes it.** The note carries **Use Genoa 1 for J1**. Press it: the box reads
   `Mainsail, Genoa 1` and the note goes.
5. **A name that is not close is still kept.** Type `Code zero`: the note names it, offers no
   **Use … for …** press, and **Save the boat** keeps it in the inventory.
6. **Nothing was renamed on its own.** Save a boat with `J1` still typed: the boat's row and its next
   edit show `J1`, not a sail the crew did not choose.
7. **The plan still runs.** Click the stored course row once, set the start date and time in **Start**,
   then read the foot of the panel: the three ticks read `✓ Course chosen · 6 marks`, `✓ Boat and
   polar` and `✓ Start time`, and **Plan the route** sits at their right, beside **Cancel**. Press it:
   no leg is refused, and the leg that cannot fly `J1` says which sail it flies instead. While a tick
   is `○`, no button is shown and the line under the ticks names the piece that is missing.

>>> SCRUM-966 — a stored boat, edited and removed

8. **The edit keeps the list.** Press **Edit boat** on the saved boat: the form opens with its sail
   inventory as the crew typed it, and **Save the changes** writes it back with no note under the
   field.

The eyes settle the note's wording and where the pick sits; the names, the folding and the suggestion
are covered by `apps/web/src/sailNames.test.ts` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1085 — the offshore chords stay in water

**Goal:** Show that the offshore course's chords stay in deep water and the sheet draws the same course.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run
`./dev data load san-juan-offshore`; the load prints the path or files to choose in the page.

**Initial app state:** open the run page on 5173, press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked). The chart draws the four-mark offshore course, and the `Route check` panel sits at the chart's upper left. Open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026; leave it open for step 4.

1. **The marks are deep enough.** The four marks round Cattle Point all sit in water 18 m deep or
   more, and the depth notice under the chart names no gap under a mark.
2. **The check is clean.** Pressing `Check` names nothing blocking on this course.
3. **No leg warns about draft.** The legs run south, east and north, and no leg warns about water
   shallower than the J/120's 2.13 m draft.
4. **The routed line keeps to the water.** Press **Plan the route** (the plan always routes over the
   water, SCRUM-1465): the line follows the water on every leg, and the schedule changes sail at two marks.
5. **The sheet draws the same course.** Print the plan: the picture carries the course, and no mark
   sits on land.

## SCRUM-1078 — the four Round the County courses

**Goal:** Show that the four Round the County courses import and a plan runs on the weekend.

**System setup:** `Imported from day-1-long.gpx`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and the checkout); a
mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load day-1-long`;
the load prints the path or files to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. Do not import a course yet; step 1 imports the first one.

1. **The Saturday course, full.**
   **Action:** In **Upload GPX**, then **Marks for course**, choose the path the load command printed.
   **Expected:** the modal reads 12 marks, nine of them stating a rounding side, and the finish off Mosquito Pass. On the chart the nine starboard roundings are green squares, the start and finish are flag lines labelled Start and Finish, the Iceberg Point log is a thin dashed line with a clock, and no line joins the marks.
2. **The Saturday course, short.**
   **Action:** Run `./dev data paths day-1-short` and import the path it prints (`day-1-short.gpx`) in **Upload GPX**, then **Marks for course**. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**.
   **Expected:** nine marks, seven of them green squares kept to starboard, and the finish on the Iceberg Point line at 122 53.656 W. Its marks are the long course's first eight.
3. **The Sunday pair.**
   **Action:** Run `./dev data paths day-2-long` and import the path it prints (`day-2-long.gpx`) in **Upload GPX**, then **Marks for course**. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**.
   **Expected:** 14 marks, eleven of them green squares kept to starboard, the Patos Lighthouse line and the finish at the Lydia Shoal buoy.
   **Action:** Run `./dev data paths day-2-short` and import `day-2-short.gpx` in **Upload GPX**, then **Marks for course**. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**.
   **Expected:** seven marks, five of them green squares kept to starboard, finishing on the Patos Lighthouse line.
4. **A plan runs on the weekend.**
   **Action:** For each course, click its row in **Available courses** so it is marked **in use**, set a start on 7 November 2026 in **Start**, and press **Plan the route**.
   **Expected:** the schedule appears with no message about missing data, and the sail changes show as stars on the track on the long courses.
5. **The symbols read on the chart.**
   **Action:** Close the schedule drawer with its **×** and look at the chart at chart size.
   **Expected:** each starboard rounding is a green square, each port rounding a red triangle, each start and finish a flag line labelled Start or Finish, and each log line a thin dashed line with a clock. Every mark with a comment carries an amber dot badge, and no mark shows a P or S letter.


The eyes settle the symbols, the line marks and the distances the directions draw; the marks, the sides and the scored distances are held by `apps/api/tests/test_course_fixtures.py` and the courses' own README.

## SCRUM-1079 — the Round Whidbey courses

**Goal:** Show that the Round Whidbey courses import with their roundings and lines.

**System setup:** `Imported from round-whidbey-2026.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the
checkout and the page is a stop test and goes to triage. Then run `./dev data load round-whidbey-2026`; the load
prints the course path for the page to import. A terminal in the repository root, so `./dev data list` names the three
sets and `./dev data paths <id>` prints each path. A fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. The chart holds no course yet; step 1 imports the first course.

1. **The import.**
   **Action:** Press **Upload GPX**, then **Marks for course** and choose the path the load command printed. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. Read the status line, then close **Plan Setup** with **Done** at its foot (or the **×** at its top right) to see the chart.
   **Expected:** the status line reads `Read 7 marks from the route. 4 marks took their rounding side from their note`, and the whole course is visible on the chart. All seven marks are on the chart: `WP02` (Partridge Point buoy), `WP03` (Double Bluff buoy), `WP04` (Scatchet Head buoy) and `WP06` (Possession Point buoy) are **P** diamonds. `WP01` (Start - Deception Pass), `WP05` (Scatchet Head line) and `WP07` (Finish - Oak Harbor line) are neutral circles. No mark shows **S**.
2. **The four buoys are roundings.**
   **Action:** On the chart, look at `WP02` (Partridge Point buoy), `WP03` (Double Bluff buoy), `WP04` (Scatchet Head buoy) and `WP06` (Possession Point buoy). Open one.
   **Expected:** they are **P** diamonds, and the open one reads as keep to port. The start, the halfway line and the finish are neutral circles.
3. **The two lines are times.**
   **Action:** Open `WP05` (Scatchet Head line).
   **Expected:** it is a circle, and its comment names longitude 122 26.00 W and the time to log.
   **Action:** Open `WP07` (Finish - Oak Harbor line).
   **Expected:** it is a circle, and its comment names latitude 48 15.44 N, the time to log, and R-2 on the starboard side as prose about the buoy.
4. **The sprint ends on the line.**
   **Action:** Open **Plan Setup**. Run `./dev data paths round-whidbey-2026-sprint` and import the path it prints. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. Read the status line, then close **Plan Setup** with **Done** at its foot (or the **×** at its top right) to see the chart.
   **Expected:** the status line reads `Read 5 marks from the route. 3 marks took their rounding side from their note`, and the last mark is named `Finish - Scatchet Head line`. On the chart, `WP02` (Partridge Point buoy), `WP03` (Double Bluff buoy) and `WP04` (Scatchet Head buoy) are **P** diamonds. `WP01` (Start - Deception Pass) and `WP05` (Finish - Scatchet Head line) are neutral circles. No mark shows **S**. This is the course the SI scores at 36 nm, not the first part of the 65 nm one.
5. **The alternate has no side at Gedney.**
   **Action:** Open **Plan Setup**. Run `./dev data paths round-whidbey-2026-along-whidbey` and import the path it prints. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. Read the status line, then close **Plan Setup** with **Done** at its foot (or the **×** at its top right) to see the chart.
   **Expected:** the status line reads `Read 3 marks from the route.` and no rounding side appears. `WP02` (Gedney Island mark) is a neutral circle, and a plan may pass either side of it; the finish is the same Oak Harbor line.
6. **The chords.**
   **Action:** Open **Plan Setup**. Run `./dev data paths round-whidbey-2026` and import the path it prints. If the page asks "Replace the N marks on the chart?", press **Replace them**; if it says the course is already stored, press **Use the stored course**. Read the rows in **Available courses**; do not press **Plan the route**.
   **Expected:** the **Available courses** rows name the drawn chords: 62.0 nm (7 marks), 35.9 nm (5 marks) and 45.4 nm (3 marks), against 65, 36 and about 54 in the SI. The full 7-mark Round Whidbey course is in use. The routed line round Whidbey and the plan wait on the SCRUM-1369 retest.

The line round Whidbey Island and the 1 km shore-cell check move to the retest when the Round Whidbey and BYC stations and depth boxes land (SCRUM-1369). Steps 1 to 6 prove this key's goal, the imports with their roundings, lines and chord lengths.

The marks, their order, the port notes, the two lines' coordinates and the chord length are covered by
the check in
[fixtures/data/courses/round-whidbey-2026/README.md](../fixtures/data/courses/round-whidbey-2026/README.md);
the eyes settle that the chart draws what the file says.

## SCRUM-1097 — the sail field lists the names the plan can choose

**Goal:** Show that the sail field lists the table's names, adds one on a press and names any it lacks.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. A fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked). The boat card offers **Add boat**.

1. **The names are in the pick.**
   **Action:** Press **Add boat** and scroll to the foot of the form. Under **Sail inventory**, open the pick **The sails the plan can choose**.
   **Expected:** the pick holds `Mainsail`, `Genoa 1` to `Genoa 4`, `Spinnaker light`, `Spinnaker medium` and `Spinnaker heavy`.
2. **Typed text hides no name.**
   **Action:** Type `J1` in the field and open the pick.
   **Expected:** all eight names are there, and the typed text hides none of them.
3. **One press adds the name.**
   **Action:** Choose `Genoa 1` in the pick and press **Add the sail**.
   **Expected:** the field reads `J1, Genoa 1`, and the note still names `J1`.
4. **A name is added once.**
   **Action:** Choose `Genoa 1` again.
   **Expected:** **Add the sail** is off, the page reads **The inventory already holds it.**, and the field holds one `Genoa 1`.
5. **The note names the same sails.**
   **Action:** Type `J1` in **Sail inventory** if the note is not shown, then read the note under the pick.
   **Expected:** the note names `J1` and lists exactly the eight names, and no name is spelled differently from the pick.
6. **The saved boat keeps the plan's spelling.**
   **Action:** Press **Save the boat**, press **Edit boat**, and read **Sail inventory** and the note. Set the start to 7 November 2026, 10:00 and press **Plan the route**.
   **Expected:** **Sail inventory** reads `J1, Genoa 1` and the note still names `J1`. Each leg's **Sail** names `Genoa 1` (for example `Main + Genoa 1`), and no leg names `J1`.

The eyes settle the pick's place and the note's wording; the names, the adding and the note are
covered by `apps/web/src/RunPage.test.tsx` and `apps/web/src/sailNames.test.ts`.

## SCRUM-1103 — the wind is read along the leg, at the boat's place and time

**Goal:** Show that the wind is read at each leg's place and time and the leg carries both ends.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start stack on the branch under test: `./dev down -v; git switch <branch>; git pull --ff-only; ./dev up --recorded; ./dev version`, where `<branch>` is the testing branch that `./dev reset` follows (or `develop` when no round is open). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-conditions-2026-11-07; ./dev data load san-juan-6-marks` — the first confirms the conditions are already served; the second prints the GPX path for `Imported from san-juan-6-marks.gpx`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked). Choose `J/120 - Generic` in **Boat and polar**, set the start in **Start** to 7 November 2026, 10:00, and leave **Plan Setup** open. Open DevTools on its **Network** tab.

1. **A plan inside the recording reads quietly.**
   **Action:** Press **Plan the route**.
   **Expected:** the schedule shows a wind and a speed, and the leg's note says nothing about a short forecast.
2. **The leg carries both ends.**
   **Action:** In the **Network** tab, right-click the plan request, pick **Copy**, then **Copy response**, paste it into a file, and run `./dev check SCRUM-1103.2 <file>`.
   **Expected:** every line reads `PASS`, and the values it prints are the ones the response shows. The arrival reading matches the two fetched hours either side of the arrival time.

The arithmetic is under test in `apps/api/tests/test_evaluate.py`. What the eyes settle is that a
plan on the recording reads quietly. The short-forecast note is not in the eye check: the recorded
weekend ends at 23:00 UTC on 8 November, and a plan starting late on 8 November asks
`./dev up --recorded` for hours on 9 November, which the recording does not cover, so the API
refuses that plan before the walk. The note's wording and the held last hour are under test in
`apps/api/tests/test_evaluate.py` (`test_the_boat_past_the_end_of_the_series_is_told_the_forecast_is_short`).

## SCRUM-1104 — the sail is chosen along the leg, and a change is named

**Goal:** Show that a sail change inside a leg is in the plan, on the chart as a star and on paper.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start the stack on the branch under test with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Load the conditions with `./dev data load san-juan-conditions-2026-11-07`; the load confirms the conditions are already served. Course:
`Imported from san-juan-6-marks.gpx`: `./dev data load san-juan-6-marks`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked). Choose `J/120 - Generic` in **Boat and polar**, set the start in **Start** to 7 November 2026, 09:00, and leave **Plan Setup** open. Open DevTools on its **Network** tab.

1. **A change inside a leg is in the plan.**
   **Action:** Press **Plan the route** with that start. Look at the rows under a leg where the wind turns.
   **Expected:** the leg row still shows the sail it starts with; under it a row reads `Sail change to <sail> on leg WPnn→WPnn — <x.x> nm, <m> min after WPnn, at HH:MM.`
2. **The point is on the leg.**
   **Action:** In the **Network** tab, right-click the plan request, pick **Copy**, then **Copy response**, paste it into a file, and run `./dev check SCRUM-1104.2 <file>`.
   **Expected:** every line reads `PASS`, and the values it prints are the ones the response shows. On the chart the latitude and longitude of each entry sit between that leg's two waypoints.
3. **The chart marks it as a star.**
   **Action:** Close the schedule drawer with its **×**, then tick **Sail changes** in the legend at the chart's upper left.
   **Expected:** a star with its id sits at that point on the track, between the two waypoints rather than on a mark; the key names it `Sail change`.
4. **The print lists it.**
   **Action:** Print the plan and read the **Sail changes** table.
   **Expected:** the table has the row with the leg's mark and `+n nm`, the time and the sail, and the row's order is the order the changes happen.
5. **A quiet leg says nothing.**
   **Action:** Read a leg whose wind holds one sail to the mark, then read the sheet's **Sail changes** table.
   **Expected:** that leg carries no entry and no row, and the sheet's table lists only the changes that happened.
6. **A refused change is named.**
   **Action:** In **Plan Setup**, set **Sail-change margin, %** on the Boat and polar card to `5` and press **Plan the route** again.
   **Expected:** a sail that is only a little faster inside the leg is not flown, so that leg has no change row and keeps one sail to its end.

The arithmetic is under test in `apps/api/tests/test_evaluate.py`; the eyes settle the star's place
between the waypoints and the wording of the printed row.

## Why some of this is not automated

jsdom has no WebGL, so `CourseMap` never instantiates under test: click versus drag, the marker click
that must not add a mark, the markers' shapes and the post-import fit are all browser facts. The
parts that decide something are covered by the unit suite, including `RunPage` cases that drive the
real 20-mark fixture against a mocked API. The rule of thumb: **anything that changes data is tested;
anything that is only pixels, pointer geometry or WebGL is listed here**.

### The browser suite covers the repeatable part

The suite is Playwright in Chromium, and `./dev e2e` runs it against its own API and Vite on ports
8010 and 5180, with the committed weather of 7–8 November 2026, so a run needs no network and repeats
(SCRUM-1060 to SCRUM-1063). `apps/web/e2e/tickets.json` names the spec that covers each ticket, or
`eyes only`. `./dev regression SCRUM-<round>` runs the suite once and prints one line per ticket:
`SCRUM-nnn - pass`, `- fail` or `- questionable`; `--post` sends that list to the round ticket as one
comment and leaves the closing to the tester (SCRUM-1064). GitHub Actions runs the same suite once
a night against `develop` as `Nightly browser suite` (SCRUM-1449); it is not a pull-request check,
the pass/fail list sits in the run page's job summary, and the HTML report and traces are kept as
the run's `playwright-report` artifact for 14 days.

The split is one sentence: **a human judges, a machine repeats.** A change that shows in a browser
ships its spec in the same pull request, and this page keeps only the eye check that goes with it. A
case is not moved here because it is old; it is moved because a machine can now prove it.

**Covered so far**, one spec each in `apps/web/e2e/`: SCRUM-679 the settings dialog closes from
inside it, SCRUM-680 the version reaches the clipboard, SCRUM-735 the zoom level follows the buttons,
SCRUM-738 a forecast step moves the hour, SCRUM-907 a chart whose tiles fail keeps its sentence, and
SCRUM-1363 a boat type takes an existing polar table and a table's speeds can be replaced
(`polar-tables.spec.ts`, SCRUM-1478). The
steps those sections hold are still there until each spec has run green in a round; then the section
keeps only the eye check.

**The ticket.** A cut opens a `regression-test` ticket beside the `manual-test` one: labelled
`regression-test`, parented to the iteration's epic, `System` set to this repository, left unpointed,
and linked `Relates` to the round's manual ticket. The description lists every ticket merged since
the previous labelled round, key and summary, oldest first, and gives each one a cover line —
`covered: spec <file>`, `covered: pytest <test>`, `covered: vitest <file>` or `eyes only` — so no
ticket is left out. The tester runs `./dev regression <ticket>`, reads the comment it posts, and
closes the ticket. The agent never closes it.

Checked 2026-12-08 against `develop` at `16de769`.

## SCRUM-1105 — a gap and the legs after it

**Goal:** Show that a blocked leg is a gap, the plan goes on and a saved plan keeps the gap.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-land-crossing-course`; the load prints the path or files to
choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked). Choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to a time today that has wind. Leave **Plan Setup** open. Step 1 makes the gaps.


1. **The plan routes round the obstacles.**
   **Action:** Press **Plan the route** (the plan always routes over the water, SCRUM-1465; there is
   no Route along the water box).
   **Expected:** the schedule comes back, every leg reads planned, and the route bends round the
   shallow water and the land. No gap line and no estimate sentence appear.
2. **The exports carry the routed plan.**
   **Action:** Press **Download GPX**, **Download CSV** and **Printable plan (PDF)**.
   **Expected:** each file downloads and carries the same routed leg.
3. **A saved plan keeps it.**
   **Action:** Save the plan in the **Saved plans** card, then open it again.
   **Expected:** its legs still read planned and its three downloads still carry the routed leg.
4. **The straight-line fallback.** A course with no route over the water uses straight lines between
   the marks: the plan and each such leg carry a warning that says the plan uses straight lines
   between the marks. Exports are refused with the gap sentence when a straight leg crosses land
   or shallow water.

The plan's own model is checked by `apps/api/tests/test_evaluate.py` (the gap, the provisional leg and
the sentence) and `apps/web/src/Schedule.test.tsx` (the row states and the sentence). The chart's three states and the zero-drift warning are read in SCRUM-1107.

## SCRUM-1096 — a warning is a plain sentence, with no box and no marker

**Goal:** Show that a warning and the conditions notices read as plain sentences with no box.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start the stack with `./dev down -v; git switch develop; git pull --ff-only; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. The conditions set `san-juan-conditions-2026-11-07` is already served by
`./dev up --recorded`; no data load is needed. Course:
`Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked). **Boat and polar**: choose `J/120 - Generic`. **Start date**: 7 November 2026. Press **Plan the route**: the schedule opens in the drawer.

1. **The schedule warning is plain.**
   **Action:** Look at the area above the table in the open schedule.
   **Expected:** no course warning is shown; the top of the Schedule window contains one plain sentence, `conditions: NOAA HRRR (3 km) via Open-Meteo (archived, 3 km), retrieved <time>. The model gives no data date. an archived model forecast — a reconstruction, not an observation of the wind; current from <stations> Each leg is sampled from the series at its own start time.`, with no tinted panel, no rounded box and no marker at its left.
2. **The conditions notices are plain.**
   **Action:** In **Plan Setup**, look at the notices in the tide and waves card.
   **Expected:** the notices read the same way as that schedule sentence: one plain sentence each, with no box and no marker.

Covered by `apps/web/src/Schedule.test.tsx`.

## SCRUM-1098 — the print warns when a mark is off the sheet

**Goal:** Show that Print warns when a mark is off the sheet and Show all marks brings it back.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-1025-plan` posts the course and the saved plan to the running stack.

**Initial app state:** open the run page on 5173 and press **Plan Results** in the top bar; under **Saved plans** open `san-juan-1025-plan — a sail change at a mark` so **Print the plan (map and tables)** is in the drawer.

1. **Every mark in view.**
   **Action:** Zoom out until all four marks are on the chart, then look beside the print buttons in the schedule drawer.
   **Expected:** there is no orange warning and no **Show all marks** button.
2. **A mark off the chart.**
   **Action:** Zoom in until one mark leaves the chart, then look beside the print buttons.
   **Expected:** the orange warning reads `1 of 4 marks is off the chart and will not print. Adjust the view, or press Show all marks.`, and **Show all marks** sits on the right of the same row as the warning, above the export and print buttons, with the warning text on the left.
3. **Show all marks.**
   **Action:** Press **Show all marks**.
   **Expected:** the chart fits the whole course, and the warning and the button both go. Zoom in again so one mark leaves the chart: both come back.
4. **The sheet while a mark is off the chart.**
   **Action:** With one mark off the chart, press **Print the plan (map and tables)**.
   **Expected:** the dialog opens at once, the picture is the view on screen, one page, and the sheet says `1 of 4 marks is off the chart and is not in the picture.` The marks table, the sail changes and the schedule read as before.

The count, the two wordings and the show or hide are read in `apps/web/src/printing.test.ts`,
`apps/web/src/Schedule.test.tsx` and `apps/web/src/PlanPrint.test.tsx`. Where the marks land on the
paper is the eye check above.

## SCRUM-1094 — the boat selector is one type-ahead field, and a narrow window keeps both controls

**Goal:** Show that the boat filter reads the class and both controls work in a narrow window.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load prints the path or files to choose in
the page. A fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173 and open **Plan Setup** with the chart visible behind it. Press **Save the race** in the **Race** card, press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked). The chosen boat is `J/120 - Generic` with its `J/120 class table`.

1. **ol plus Enter picks the single match.**
   **Action:** Clear the **Boat** field and type `ol`.
   **Expected:** the list opens with one row, `Olson 25 - Generic`, and the other two seeded boats are not in the list. Before the pick, the chosen boat stays `J/120 - Generic`: the polar strip and **Polar sets** still show `J/120 class table`.
   **Action:** Press **Enter**.
   **Expected:** the list closes, the **Boat** field shows `Olson 25 - Generic`, and the polar strip and **Polar sets** show `Olson 25 class table`.
2. **ol plus a click picks the same match.**
   **Action:** Type `ol` in the **Boat** field, then click the `Olson 25 - Generic` row.
   **Expected:** the result is the same as Enter: the list closes, the field shows `Olson 25 - Generic`, and **Polar sets** shows `Olson 25 class table`.
3. **An empty field lists all three boats.**
   **Action:** Clear the **Boat** field, then click or focus it.
   **Expected:** the list holds all three seeded boats: `J/120 - Generic`, `San Juan 24 - Generic` and `Olson 25 - Generic`; the chosen boat stays `Olson 25 - Generic`.
4. **No match, and Escape shows the chosen boat again.**
   **Action:** Type `zz` in the **Boat** field.
   **Expected:** the list says `No boat matches`, and the chosen boat stays `Olson 25 - Generic`.
   **Action:** Press **Escape**.
   **Expected:** the list closes and the **Boat** field shows `Olson 25 - Generic`.
5. **A narrow window.**
   **Action:** Drag the window to the narrowest width the planner accepts.
   **Expected:** the **Boat** field, **Import polar** and **Plan the route** are all on screen and usable, and none is clipped.
   **Action:** Set a start in **Start** and press **Plan the route**.
   **Expected:** the Schedule opens with the plan. Reopen **Plan Setup**: the **Boat** field shows `Olson 25 - Generic` and **Polar sets** shows `Olson 25 class table` chosen.
6. **Arrow keys move the pick.**
   **Action:** Press **Add boat**, choose `Olson 25` in **Class**, type `Molly` in **Name**, press **Save the boat**, then type `ol` in the **Boat** field.
   **Expected:** the list holds `Olson 25 - Generic` and `Olson 25 - Molly`, and the first row is active.
   **Action:** Press **Arrow Down**, then **Enter**.
   **Expected:** the active row moves to `Olson 25 - Molly`; Enter picks it, the list closes, and the field shows `Olson 25 - Molly`.

The type-ahead cases, the picks and the counts are covered by `apps/web/src/BoatCard.test.tsx` and
`apps/web/src/RunPage.test.tsx`; the narrow-window layout is an eye check.

## SCRUM-1107 — a gap for land and shallow water, the three states and zero drift

**Goal:** Show that land or shallow water makes a gap, the chart marks the three states, and a plan with no current station in range runs with zero drift.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check
passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is
a stop test and goes to triage. Then run `./dev data load small-land-crossing-course`; the load prints the path or files to
choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the file the load command printed (answer **Replace them** if asked). Choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to a time today that has wind. Leave **Plan Setup** open.


The old unknown-depth gap cases are gone on this course: it lies inside the Admiralty Inlet and Puget Sound depth box, so the depth is checked and the zero-drift warning carries no depth sentence. Only the shallow-water and land gaps remain.

1. **The routed plan and the zero-drift warning.**
   **Action:** Press **Plan the route** (the plan always routes over the water, SCRUM-1465; there is
   no Route along the water box). When the plan comes back, **Plan Setup** closes and the schedule opens in the drawer; read the warnings above the table and the State column.
   **Expected:** the schedule comes back with every leg planned and the route bends round the shallow water and the land. The course warning reads `Water current data is not available for this area. No water current station is within 20 nm of this course. The plan uses wind and wave data only and assumes zero drift.` and stops there; it has no depth sentence and no unknown-depth gap appears.
2. **The chart's planned state.**
   **Action:** Close the schedule drawer with its **×** and look at the chart.
   **Expected:** every leg is a solid line and the track shows on every leg. The zero-drift warning still shows in the schedule, ending at `assumes zero drift.`
3. **The gap and estimated states remain for a fallback.** A leg that cannot be routed shows **Gap**
   or **Estimated** as before, and the plan and that leg carry the straight-line warning.
5. **The key.**
   **Action:** Open the schedule drawer and read the key above the table.
   **Expected:** the key names all three: Planned, Gap, Estimated, each with its own line sample.
6. **The baseline and alternate depth plans.**
   **Action:** Read the schedule above the table for this course's plan.
   **Expected:** no **Show alternate plan** button, no **Baseline | Alternate** toggle and no alternate depth warning appear, because the shallow and land gaps leave no alternate plan. On a plan where the alternate is faster, the schedule shows `The course could be finished HH:MM sooner, but the track touches areas not covered by existing reference data.` with **Show alternate plan**; pressing it shows the **Baseline | Alternate** toggle with **Alternate** active and the warning `This plan may cross areas not covered by existing reference data.` Pressing **Baseline** returns to the baseline and takes the warning away. With no baseline, the alternate is the only plan shown with the warning and no toggle or message.

The land grid and the depth grid, with the boat's draft times three, are read by
`apps/api/tests/test_evaluate.py`; the chart's three line styles and the key are read by
`apps/web/src/planStates.test.ts` and `apps/web/src/PlanStateKey.test.tsx`. Where the dashes land on
the water is the eye check above. The SCRUM-1368 retest covers the same zero-drift warning on `small-rounding-course` in SCRUM-1076, below; the alternate controls and unknown-depth warning rows are checked in SCRUM-1419.

## SCRUM-1111 — `./dev down -v` removes the store

**Goal:** Show that `./dev down -v` removes the store and passes other flags to compose. This check needs no test data set.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** This check needs no test data set. Use a terminal in the repository root and a fresh seeded store with its three boats; the boat the tester adds is the mark that says whether the store survived.

**Initial app state:** open the run page on 5173, open **Plan Setup**, and press **Save the race** in the **Race** card (Boat and polar shows only after a race exists); wait for the chart to paint. The boat list starts with the three seeded boats. The steps restart the stack with `./dev down` and `./dev up --recorded`.

The boat you add is the mark that says whether the store survived; no set is loaded.

1. **A down without the flag keeps the store.**
   **Action:** Open **Plan Setup** (press **Save the race** in the **Race** card first if the card is open), press **Add boat**, and save the boat. In a terminal at the repository root, run `./dev down; ./dev up --recorded`.
   **Expected:** the run page still lists that boat.
2. **The flag removes it.**
   **Action:** Open **Plan Setup** (press **Save the race** in the **Race** card first if the card is open), press **Add boat**, and save the boat. Run `./dev down -v; ./dev up --recorded` in the terminal.
   **Expected:** the run page lists three boats, `J/120 - Generic`, `San Juan 24 - Generic` and `Olson 25 - Generic`, and the boat you added is gone.
3. **Another flag reaches compose too.**
   **Action:** Run `./dev down -v --rmi local`.
   **Expected:** the stack stops and removes the store and the built images, and compose's own output names both.
   **Action:** Run `./dev up --recorded`.
   **Expected:** the stack starts again.
4. **A flag compose does not know.**
   **Action:** Run `./dev down --nope`.
   **Expected:** it stops at compose's refusal, in compose's words, and the stack is still up.

The path the flag takes through the script is read by `scripts/tests/test_dev_down.py`; that the
named volume goes is the eye check above, because the volume is Docker's.

## SCRUM-1211 — the card and readiness follow a polar import

**Goal:** Show that the polar card and readiness follow a polar import with no reload.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`, and the clean course `Imported from small-clean-course.gpx`:
`./dev data load small-clean-course`; the commands print the files to choose in the page.

**Initial app state:** Open the run page on 5173 and open DevTools on its **Network** tab. Press **Plan Setup**; if the **Race** card shows
and no race is saved, press **Save the race** in it, below **Boat and polar** (the defaults are
fine). Press **Upload GPX**, then **Marks for course**, choose the path the clean-course command printed, answer
**Replace them** if asked, and wait for the marks. Press **Done**. No plan is needed.

1. **No reload after the first upload.**
   **Action:** In a terminal at the repository root, create a boat whose type has no polar:
   `curl -s -X POST http://localhost:8000/v1/boats -H 'content-type: application/json' -d '{"name":"No polar test","type":"J/105"}'`.
   Reload 5173, open **Plan Setup**, choose `J/105 - No polar test` in **Boat and polar**, set **Start date** and **Start time**, and press the clean course row in **Available courses** if the marks are not on the chart.
   **Expected:** the **Boat and polar** tick is empty and **Plan the route** is absent.
   **Action:** Open the import form under **Polar sets**, choose `polar-sample.csv` and press **Save polar**.
   **Expected:** the tick fills, the sentence goes, the polar strip names `polar-sample`, and **Plan the route** appears without a reload.
2. **A differing table makes the boat its own type at once.**
   **Action:** In **Plan Setup**, choose `San Juan 24 - Generic` in **Boat and polar**, open the import form under **Polar sets**, choose `polar-sample.csv` with Source empty, and press **Save polar**.
   **Expected:** the polar strip, the provenance line above the chart and the same-table line read the new type `San Juan 24 (Generic)` at once.
   **Action:** Press **Plan the route**. Save three files from the **Network** tab: the import response (right-click the import request, pick **Copy**, then **Copy response**), the boat's polar sets list (right-click the `GET /v1/boats/<boat id>/polar-sets` request and do the same), and the plan request body (right-click the plan request, pick **Copy**, then **Copy request**). Then run `./dev check SCRUM-1211.2 <import> <polar-sets> <plan-request>`.
   **Expected:** the plan runs, every line of the check reads `PASS`, and the values it prints are the ones the files show.

Covered by `apps/web/src/RunPage.test.tsx`.

## SCRUM-1223 — the polar import form aligns its fields and previews the table

**Goal:** Show that the polar import form aligns its fields and previews the table.

**System setup:** `polar-sample.csv`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version`
agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to
triage. Then run `./dev data load polar-sample`; the command names the file to choose in **Import polar**.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, and choose `J/120 - Generic`
in **Boat and polar**.

1. **The fields are grouped and the hints are short.**
   **Action:** Press **Import polar** in **Boat and polar** to open **Import a polar** on a desktop
   window, then look at the form.
   **Expected:** the header has the title **Import a polar** and its short note above the fields. The
   first row holds the File picker. The next row holds Name with placeholder `ORC certificate 2025`,
   and Source with placeholder `Where does it come from?` and hint `Blank shows “source not given”`.
   The next row holds Confidence, which reads `generic` with hint `Applies to this whole table`;
   Wind-speed row, which reads `0` with hint `Starts at 0`; and Angle column, which reads `0` with
   hint `Starts at 0`. The **Save polar** button sits below them, and there is no long paragraph
   under the fields.
2. **The CSV preview is a table.**
   **Action:** Choose `polar-sample.csv` in the File row.
   **Expected:** the preview shows four rows of cells, not comma-separated lines, with no row-number
   column. The legend reads Wind-speed row and Angle column. Row 0 is highlighted as the wind-speed
   row and column 0 as the angle column.
3. **The highlight follows the mapping.**
   **Action:** Type `1` in **Wind-speed row** and `2` in **Angle column**.
   **Expected:** the highlight moves to row 1 and column 2.
   **Action:** Type `9` in **Wind-speed row**.
   **Expected:** the hint under it reads `Out of range (0–3)` in the alert colour.
   **Action:** Put `0` back in both fields.
   **Expected:** the hint under each number field reads `Starts at 0`, and the highlight returns to
   row 0 and column 0.
4. **The error text and the success path stay as they were.**
   **Action:** With Source empty, press **Save polar**.
   **Expected:** the set row and the line above the chart read `source: source not given · loaded
   <today>`, the import form closes, and the new table is chosen.

Covered by `apps/web/src/PolarImport.test.tsx`: the table preview, the 15-line limit, the blank and comment lines, the default `generic`, and the Excel note (`Preview is not shown for Excel files. The import reads the first sheet.`). Where the highlight and the hints sit on screen is the eye check above.

## SCRUM-1236 — the speed form sits at the top of the open chart

**Goal:** Show that the speed form sits at the top of the open chart.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173 on a desktop window, open **Plan Setup**, and press **Save the race** in the **Race** card.

1. **The form waits for the chart.**
   **Action:** Choose `J/120 - Generic` in **Boat and polar** and look under **Polar sets**. Press
   **Show polar chart**.
   **Expected:** before the press there is no TWA or TWS field, **Predict speed** button or speed
   reading. After the press, the chart title, the TWA and TWS fields and **Predict speed** sit at the
   top of the graph, above the curve.
2. **The reading shows with the curve.**
   **Action:** With the chart open, enter TWA 90 and TWS 12 and press **Predict speed**.
   **Expected:** the speed reading shows under the form, above the curve, and the point draws on the
   curve.
3. **Hiding the chart takes the form with it.**
   **Action:** Press **Hide polar chart**, then press **Show polar chart** again.
   **Expected:** when the chart closes, the form, the reading, the point and the curve go; when it
   opens, the form and the curve return, the TWA and TWS fields still hold the values entered before
   the hide, and the reading and the point on the curve return.

Covered by `apps/web/src/PolarView.test.tsx`.

## SCRUM-1246 — feedback file uploads and the file-type hint

**Goal:** Show that feedback uploads attach allowed files and refuse other types by their bytes.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173. On a fresh store there is no race and the store
seeds three boats, each with its class table: in **Plan Setup**, press **Save the race** in the
**Race** card below **Boat and polar** (the defaults are fine), press **Upload GPX**, then **Marks for course**,
choose the printed file, and wait for the marks. If the race and course are already on the chart,
skip that setup. If **Plan Setup** is still open, press **Done**. Then press the speech-bubble icon
at the right of the top bar to open **Feedback**.

Prepare four small files: a PNG or JPG screenshot; a plain `.txt` file; a `.md` file such as
`README.md`; and a copy of a `.gpx` file renamed `course.txt` (rename it, do not convert it).

1. **The hint names the accepted types and caps.**
   **Action:** Look under **Screenshots or logs** in the open dialog.
   **Expected:** the hint names the accepted types (images, PDF and plain text) and the caps: up to
   3 files, 4 MB each, 12 MB total. The line under it says a screenshot can also be pasted.
2. **Allowed files attach.**
   **Action:** Press **Screenshots or logs** to open the file picker; note that `.md` and `.gpx`
   files are greyed out; then choose the PNG and the TXT together.
   **Expected:** the list under the field shows both file names with their sizes and a **Remove**
   button each; in the picker, `.md` and `.gpx` files are greyed out.
3. **Other file types are refused.**
   **Action:** Drag the `.md` file and drop it on **Screenshots or logs**.
   **Expected:** an alert reads `<name>: attach an image, a PDF or a plain-text file.` and the file is
   not added to the list.
4. **The server checks the bytes, not the name.**
   **Action:** Drag `course.txt` (the renamed GPX copy) onto **Screenshots or logs**.
   **Expected:** the form accepts `course.txt` into the list.
   **Action:** Type a subject such as `Attachment sniff test — delete me` and a comment, and press
   **Send**.
   **Expected:** the panel reads `The report could not be filed (feedback_attachment_type).`, the
   form stays open, and no Jira issue is filed.
5. **Files reach the tracker.**
   **Action:** Press **Remove** on `course.txt`. With the PNG and TXT in the list, type a subject such
   as `Attachment upload test — delete me` and a comment, choose **A comment** in **What is this
   about?**, and press **Send**.
   **Expected:** the panel shows **Thank you** and `Your feedback has been logged.`
   **Action:** Open the newest issue in SCRUM.
   **Expected:** the issue has your subject, both files in its attachments, and the usual Type, App
   version, Timezone, User agent and Viewport lines.
6. **A pasted screenshot joins the list.**
   **Action:** Copy a screenshot and paste it into the dialog.
   **Expected:** it appears in the list as `screenshot-<date>-<time>.png`; one over 4 MB is saved as
   `.jpg` and shows `shrunk from <size> MB`.

The caps, if you want to check them: a file over 4 MB reads `<name>: each file can be at most 4 MB.`;
a fourth file reads `You can attach up to 3 files.`; an empty file reads `<name>: the file is empty.`
One successful **Send** files a real Jira issue in SCRUM and counts toward the feedback limit of 5
reports per hour.

## SCRUM-1213 — no Find at ORC link or ORC/PHRF wording on the boat card

**Goal:** Show that the boat card has no Find at ORC link or ORC/PHRF wording.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes
(`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop
test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose
in the page.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, and choose `J/120 - Generic`
in **Boat and polar**.

1. **No Find at ORC.** The boat row holds the boat field and **Import polar**; no **Find at ORC**
   link and no ORC or PHRF sentence sits under the row. ✅ / ❌ / ⚠️
2. **The i note is neutral.** Press the **i** beside **Polar sets**: the note says polar data comes
   from a table the crew uploads and the app reads no table from another site; it names no ORC,
   PHRF or rating source and has no link. ✅ / ❌ / ⚠️
3. **The seeded source is neutral.** Choose `San Juan 24 - Generic`: its class table's source reads
   `Synthesised baseline for the San Juan 24, from published class dimensions and sail plan (owner,
   2026-12-10). An estimate for planning, kept as data with no external service behind it.` No ORC,
   PHRF, ORR or certificate wording sits in the source. ✅ / ❌ / ⚠️
4. **An old store is rewritten too.** On a store from before this build, the `San Juan 24` and
   `Olson 25` class-table sources read the new sentence; a saved plan keeps the source it froze.
   ✅ / ❌ / ⚠️

Covered by `apps/web/src/BoatCard.test.tsx`, `apps/web/src/PolarView.test.tsx`,
`apps/web/src/boats.test.ts` and `apps/api/tests/test_seed.py`.

## SCRUM-1355 — the Plan Results schedule columns, State, Tack and ETA

**Goal:** Show that the Plan Results schedule has the agreed columns with State, Tack read from the wind and the course, and no totals sentence.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose in the page.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, plan the course, and open **Plan Results** to show the schedule.

1. **The columns read in the agreed order.**
   **Action:** In **Plan Results**, read the schedule headers from left to right.
   **Expected:** Leg, State, Sail, Tack, SOG kn, TWS kn, TWA °, SOW kn, CUR, nm, ETA; there is no Wind ° header.
2. **State names the leg.**
   **Action:** Look at the **State** column in the schedule.
   **Expected:** every leg shows Planned, Gap or Estimated in full; on a clean course every leg reads Planned.
3. **Tack reads P or S.**
   **Action:** Look at the **Tack** column on each planned leg.
   **Expected:** every planned leg shows P or S: P where the wind comes from the left side of the course, S from the right.
4. **SOG is the ground speed.**
   **Action:** Compare the **SOG** and **SOW** cells with the plan clock's ground speed and the polar's boat speed.
   **Expected:** SOG is the ground speed and SOW is the speed through the water; SOG sits left of TWS and SOW sits right of TWA.
5. **The table scrolls with Leg pinned.**
   **Action:** Narrow the window until the table scrolls sideways, then scroll the schedule table to the right.
   **Expected:** the Leg column stays in view while the other columns scroll under it.
6. **No totals sentence.**
   **Action:** Look under the schedule table, then scrub the plan time slider.
   **Expected:** no `nm · h min · arrive` totals sentence sits under the table; the reading line still follows the slider.

Covered by `apps/web/src/Schedule.test.tsx` and `apps/web/src/tack.test.ts`.
## SCRUM-1206 — boat tuning, the boat-type link and the planning model version

**Goal:** Show that a boat owns its four tuning values, links to a stored boat type by id, and a saved plan pins the values and the model version it was planned under.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose in the page.

**Initial app state:** Open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, and choose `J/120 - Generic` in **Boat and polar**.

1. **The four tuning fields sit in the boat form.**
   **Action:** Press **Edit boat** in **Plan Setup** and read the boat form.
   **Expected:** the form shows Boat and sail age adjustment `1.00`, Sail-change margin `2` %, Crew sail-change time `90` s and Tack/gybe time `15` s; Class lists the stored boat types by name; no LOA, Beam or Draft field is on the boat form.
2. **A boat edit saves its own values.**
   **Action:** Change Boat and sail age adjustment to `0.90`, press **Save the changes**, press **Plan the route**, and press **Save this plan**.
   **Expected:** the arrival is later than a plan made at 1.00, and the saved plan's inputs carry adjustment 0.90 with margin 0.02, 90 s and 15 s.
3. **A request override changes the plan, not the boat.**
   **Action:** Plan again with the page's sail-change margin changed, then open the boat with **Edit boat**.
   **Expected:** the boat still shows its own margin.
4. **A type with no polar table cannot be planned.**
   **Action:** Press **Add a type** and make a type with no file, add a boat of that type and choose it, then press **Plan the route**.
   **Expected:** the card reads `The type <name> has no polar`, and **Plan the route** is refused with that sentence.
5. **An older saved plan shows the model note.**
   **Action:** Open a plan saved before this build from **Saved plans**.
   **Expected:** the plan shows the note that the planning model version changed (current model version 3), names boat and sail age adjustment, crew sail-change time, sail-change margin from the boat, course marks and waypoints, and baseline and alternate depth plans, and asks the crew to plan the route again. A new plan saved under this build shows no model note.

Covered by `apps/api/tests/test_boat_tuning.py`, `apps/api/tests/test_saved_plans.py`, `apps/web/src/BoatCard.test.tsx` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1363 — assign an existing polar table to a boat type and edit its speeds

**Goal:** Show that a boat type takes an existing polar table or none, and that a polar table's speeds can be replaced.

**System setup:** `Imported from small-clean-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load small-clean-course`; the load command prints the GPX path to choose in the page.

**Initial app state:** On the run page, open **Plan Setup**, and press **Save the race** in the **Race** card (Boat and polar shows only after a race exists). In **Boat and polar**, choose `J/120 - Generic`. In a terminal at the repository root, send the API calls with `curl` (or with `fetch` in the DevTools Console). The API is on `http://localhost:8000`; use `-H 'Content-Type: application/json'` on every POST and PUT, and read the ids with `curl -sS http://localhost:8000/v1/boat-types` and `curl -sS http://localhost:8000/v1/boat-types/<id>/polar-sets`.

1. **A type starts from an existing polar.**
   **Action:** Send `curl -sS -X POST -H 'Content-Type: application/json' -d '{"name":"Test 30","polar_set_id":<id>}' http://localhost:8000/v1/boat-types` with a polar set id from the list, then read `curl -sS http://localhost:8000/v1/boat-types | jq '.[] | {id, name, polar_set_id, polar_name}'`.
   **Expected:** the answer is 201 with the chosen `polar_set_id` and `polar_name`; the list shows the type with that `polar_set_id`, and the type that held the polar before shows `polar_set_id: null`.
2. **A type with no polar is allowed.**
   **Action:** Send `curl -sS -X POST -H 'Content-Type: application/json' -d '{"name":"No table"}' http://localhost:8000/v1/boat-types`.
   **Expected:** the answer is 201 with `polar_set_id: null` and `polar_name: null`.
3. **Both a file and a polar are refused.**
   **Action:** Send `curl -sS -X POST -H 'Content-Type: application/json' -d '{"name":"Both 40","data":"TWA,6\n30,3.0\n","polar_set_id":1}' http://localhost:8000/v1/boat-types`, then send `curl -sS -X POST -H 'Content-Type: application/json' -d '{"name":"Broken 30","polar_set_id":999}' http://localhost:8000/v1/boat-types`.
   **Expected:** both answers are 422 and no type is made.
4. **Edit assigns another polar.**
   **Action:** Send `curl -sS -X PUT -H 'Content-Type: application/json' -d '{"name":"Test 30","polar_set_id":<other>}' http://localhost:8000/v1/boat-types/<type id>` with the Test 30 id and another polar set id, then send the same call with `"polar_set_id":999`. Read `curl -sS http://localhost:8000/v1/boat-types | jq '.[] | {id, name, polar_set_id, polar_name}'` and `curl -sS http://localhost:8000/v1/boat-types/<type id>/polar-sets | jq '.[] | {id, name}'`.
   **Expected:** the first answers 200 and the list shows Test 30 with the new `polar_set_id` and `polar_name`; its polar sets list holds only the new table (the old one is gone). The unknown one answers 422 and leaves the type as it was.
5. **A table's speeds can be replaced.**
   **Action:** Send `curl -sS -X PUT -H 'Content-Type: application/json' -d '{"points":[{"twa_deg":30,"tws_knots":6,"speed_knots":3},{"twa_deg":30,"tws_knots":10,"speed_knots":4},{"twa_deg":90,"tws_knots":6,"speed_knots":5},{"twa_deg":90,"tws_knots":10,"speed_knots":6.5}]}' http://localhost:8000/v1/polar-sets/<polar id>` with a table that a seeded boat still holds (for example polar id 3 and the Olson 25 boat), then read `curl -sS 'http://localhost:8000/v1/boats/<boat id>/polar-sets/<polar id>/speed?twa=30&tws=6'`. Send a table with a gap: `-d '{"points":[{"twa_deg":30,"tws_knots":6,"speed_knots":3},{"twa_deg":30,"tws_knots":10,"speed_knots":4},{"twa_deg":90,"tws_knots":6,"speed_knots":5}]}'`, a repeated cell: `-d '{"points":[{"twa_deg":30,"tws_knots":6,"speed_knots":3},{"twa_deg":30,"tws_knots":6,"speed_knots":3}]}'`, and an unknown polar: `http://localhost:8000/v1/polar-sets/999`.
   **Expected:** the replace answers 200, `version` rises by one, and the speed route returns the new speed. A gap or a repeated cell answers 400; an unknown polar answers 404; the stored table does not change.

Covered by `apps/api/tests/test_boat_type_polar.py`.
## SCRUM-1359 — the 2026 BYC Long-Distance Series courses

**Goal:** Show that the eleven 2026 BYC Long-Distance Series course fixtures import with their
notes and rounding sides.

**System setup:** `Imported from vendovi-island-2026-short.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current).
`./dev version` checks live weather and needs the network for the 2026 race dates in step 3. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch
between the checkout and the page is a stop test and goes to triage. Then run `./dev data load
vendovi-island-2026-short`; the load prints the path to choose in the page. A terminal in the
repository root, so `./dev data list` names the eleven sets and `./dev data paths <id>` prints each
path. A fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. The chart holds no course yet; step 1 imports the first course.

1. **Vendovi Island, Governor's Point and Marmetta Cup.**
   **Action:** Import `vendovi-island-2026-short`, `vendovi-island-2026-long`, `governors-point-2026-short`, `governors-point-2026-long` and `marmetta-cup-2026`.
   **Expected:** Each Vendovi and Governor's Point course reads 4 marks and 2 port sides, drawn as red triangles. Marmetta Cup reads 3 marks and 1 port side, a red triangle. Each starts and finishes at the GP Outfall buoy, drawn as flag lines labelled Start and Finish.
2. **Point Roberts, Round Lummi and Jack Island.**
   **Action:** Import `point-roberts-2026-short`, `point-roberts-2026-long`, `round-lummi-2026-cw`, `round-lummi-2026-ccw`, `jack-island-2026-short` and `jack-island-2026-long`.
   **Expected:** Point Roberts short reads 5 marks (one red triangle kept to port, two green squares kept to starboard) and long reads 7 marks (three red triangles, two green squares). Round Lummi CW and CCW read 4 marks and 1 side each: a green square for CW and a red triangle for CCW on Lummi Island. Jack Island short reads 6 marks and 4 port sides, all red triangles; long reads 5 marks and 3 red triangles. The Point Roberts courses name no depth chart.
3. **A plan runs on a race date.**
   **Action:** With the network, set a start on the race date for one course and press **Plan the route**.
   **Expected:** The schedule appears with no message about missing data, the marks keep their symbols, and any sail change shows as a star on the track. The recorded conditions are for November 2026, so the plan asks the forecast service for the 2026 race date.

The marks, the sides, the source positions and the chord lengths are covered by the check in
[fixtures/data/courses/byc-long-distance-2026/README.md](../fixtures/data/courses/byc-long-distance-2026/README.md);
the eyes settle that the chart draws what the file says.

## SCRUM-1375 — the 2026 AYC and OIYC courses

**Goal:** Show that the twelve 2026 AYC and OIYC course fixtures import with their notes and
rounding sides.

**System setup:** `Imported from lawson-reef-2026.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current).
`./dev version` checks live weather and needs the network for the 2026 race dates in step 5. The
version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch
between the checkout and the page is a stop test and goes to triage. Then run `./dev data load
lawson-reef-2026`; the load prints the path to choose in the page. A terminal in the repository
root, so `./dev data list` names the twelve sets and `./dev data paths <id>` prints each path. A
fresh seeded store with its three boats.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. The chart holds no course yet; step 1 imports the first course.

1. **The Center Strait Series.**
   **Action:** Run `./dev data load lawson-reef-2026`, import the path it prints, then do the same for `smith-island-2026` and `davidson-rock-2026`.
   **Expected:** Lawson Reef reads 4 marks and 2 rounding sides from notes (both starboard, drawn as green squares), Smith Island reads 3 marks and 1 side (port, a red triangle), and Davidson Rock reads 3 marks and 1 side (port, a red triangle). Each starts and finishes at the Guemes Channel West Entrance, drawn as flag lines.
2. **The Northern Century and Northern 50.**
   **Action:** Import `northern-century-2026`, then `northern-50-2026`.
   **Expected:** The Northern Century reads 4 marks and 2 port sides, both red triangles, with the finish west of Burrows Island Light. The Northern 50 reads 3 marks and 1 port side, a red triangle, with the same start and finish. The Northern Century names no depth chart.
3. **The Benson Cup.**
   **Action:** Import `benson-cup-2026-cw`, then `benson-cup-2026-ccw`, then `benson-cup-2026-short`.
   **Expected:** The two full courses read 3 marks and 1 side each: a green square on Waldron Island for CW and a red triangle for CCW. The short course reads 4 marks and 2 port sides, red triangles on Flat Top Island and Jones Island.
4. **Round Orcas.**
   **Action:** Import `round-orcas-2026-cw`, `round-orcas-2026-ccw`, `round-orcas-2026-short-ccw` and `round-orcas-2026-short-cw`.
   **Expected:** Each reads 3 marks and 1 side: a green square on Orcas Island for the full CW course, a red triangle for the full CCW course, a red triangle on South Peapod Rock for the shortened CCW course, and a red triangle on Flat Top Island for the shortened CW course. Each finishes in West Sound.
5. **A plan runs on a race date.**
   **Action:** With the network, set a start on the race date for one course and press **Plan the route**.
   **Expected:** The schedule appears with no message about missing data, the marks keep their symbols, and any sail change shows as a star on the track. The recorded conditions are for November 2026, so the plan asks the forecast service for the 2026 race date.

The marks, the sides, the source checksums and the chord lengths are covered by each folder's
README check under `fixtures/data/courses/ayc-center-strait-series-2026`,
`ayc-northern-century-2026`, `oiyc-benson-cup-2026` and `oiyc-round-orcas-2026`.

## SCRUM-1201 — Download sample GPX from Plan Setup

**Goal:** Show that **Download sample GPX** saves the sample course, and that importing it reads the marks, the rounding sides and the both-sides warning.

**System setup:** `Imported from sample-gpx-course.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load sample-gpx-course`; the load prints the path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. The chart holds no course yet.

1. **Download the sample.**
   **Action:** Press **Download sample GPX** beside **Upload GPX**, then **Marks for course**.
   **Expected:** The browser saves `sample-gpx-course.gpx`. The chart does not change and no course is stored.
2. **Import the sample.**
   **Action:** Press **Upload GPX**, then **Marks for course** and choose the saved file or `apps/web/src/fixtures/gpx/sample-gpx-course.gpx`.
   **Expected:** The chart shows 5 marks from Start - Lydia Shoal to Finish - Mosquito Pass, with no line joining the marks. James Island is a red triangle kept to port and Kellett Ledge a green square kept to starboard. Colville Island is a neutral circle with an amber comment dot and raises the both-sides warning; the start and the finish are flag lines labelled Start and Finish. No mark shows a P or S letter.

The fixture, its checksum and the note rules are covered by `apps/web/src/gpx.test.ts` and
`apps/web/src/GpxImport.test.tsx`.
## SCRUM-1122 — a leg that changes sail shows a row for each change

**Goal:** Show that a leg that changes sail keeps its leg row and gets one row per change under it, in time order, and the chart key no longer says a change happens at a mark.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Load the conditions with `./dev data load san-juan-conditions-2026-11-07`; the load confirms the conditions are already served. Course: `Imported from san-juan-6-marks.gpx`: `./dev data load san-juan-6-marks`.

**Initial app state:** open the run page on 5173, open **Plan Setup**, press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, set the start in **Start** to 7 November 2026, 09:00, and press **Plan the route**. Open the schedule.

1. **A leg with one change.**
   **Action:** Read the **schedule** rows of a leg where the wind turns.
   **Expected:** the leg row still shows the sail the leg starts with; under it, a row reads `Sail change to <sail> on leg WPnn→WPnn — <x.x> nm, <m> min after WPnn, at HH:MM.`
2. **Several changes keep time order.**
   **Action:** Read the **schedule** rows of a leg that changes sail more than once.
   **Expected:** the change rows sit under that leg in the order the changes happen, with the distance along the leg, the minutes after the leg start and the clock time of each.
3. **A quiet leg shows one row.**
   **Action:** Read the **schedule** rows of a leg that keeps one sail to the mark.
   **Expected:** that leg has its leg row only and no change row.
4. **The chart key names the point, not a mark.**
   **Action:** Read the `Waypoints and sail changes on the chart` key above the schedule table.
   **Expected:** it lists `Sail change` as a star with its id and does not say a change happens at a mark.
5. **The print carries the rows.**
   **Action:** Press **Print the plan (map and tables)** and read the schedule table on the sheet.
   **Expected:** the sheet has the same change rows under the same legs.

Covered by `apps/web/src/Schedule.test.tsx` and `apps/web/src/MapToggles.test.tsx`.
## SCRUM-1124 — tacks and gybes on the track

**Goal:** Show that the plan marks its tacks and gybes as waypoint circles on the track and counts them beside the schedule.

**System setup:** `San Juan Islands, 7–8 November 2026, recorded`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version` (the committed weekend, no network). The version check passes (`./dev version` agrees with the page footer and
the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Load the conditions with
`./dev data load san-juan-conditions-2026-11-07`; the load confirms the conditions are already served. Load the course:
`Imported from san-juan-offshore.gpx`: `./dev data load san-juan-offshore`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. Press **Upload GPX**, then **Marks for course** and choose the path the course command printed (answer **Replace them** if asked). Choose `J/120 - Generic` in **Boat and polar**, set the start in **Start** to 7 November 2026, and press **Plan the route**: the schedule opens in the drawer.

1. **The counts sit beside the schedule.**
   **Action:** Read the `Waypoints and sail changes on the chart` key above the schedule.
   **Expected:** it shows `Tacks <n> · Gybes <m>`, and the waypoint circles on the chart at the turns across the wind match those two numbers (both zero when the routed line never crosses the wind's axis).
2. **The turns are waypoint circles.**
   **Action:** Look at each **waypoint circle** on the routed line and hover it.
   **Expected:** every waypoint is a small circle with its id, tacks and gybes included; there is no square `T` badge and no round `G` badge. A sail change is a star with its id.
3. **The key names the three symbols.**
   **Action:** Read the key list above the schedule.
   **Expected:** the key has three entries: `Waypoint` (a circle with its id: start, tack, gybe or user), `Sail change` (a star with its id), and `User-moved waypoint` (a lock glyph badge on the waypoint).
4. **The chart always routes.** Open **Plan Setup** from the top bar again: there is no Route along
   the water checkbox (SCRUM-1465); the plan always routes over the water.
5. **A saved plan keeps its turns.**
   **Action:** Plan the routed course again, save the plan in the **Saved plans** card, then open it from the list.
   **Expected:** the key shows the same two counts and the chart shows the same waypoint circles as the plan before it was saved.

The marks and counts are found and read by `apps/api/tests/test_manoeuvres.py`, the plan point fields by
`apps/api/tests/test_routing_api.py` and `apps/api/tests/test_saved_plans.py`, and the chart data and key
by `apps/web/src/manoeuvres.test.ts` and `apps/web/src/ManoeuvreKey.test.tsx`. Where the circles land on the
water is the eye check above.
## SCRUM-1420 — mark roles, plan waypoints and depth plans in the saved plan

**Goal:** Show that a plan carries mark roles, plan waypoints and depth plans, and that a plan saved under an older model says so.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` in place of the down and up pair when the recorded stack is already current). The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **A new plan carries waypoints and depth plans.**
   **Action:** Run `./dev data load san-juan-offshore`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), and press **Plan the route** (the plan always routes over the water; there is no Route along the water box, SCRUM-1465).
   **Expected:** the schedule opens with a leg for each pair of marks (`M01`..`Mnn`, for example `M01 → M02`) — 3 legs for 4 marks, not one row per arbitrary pair — and the mark names beneath each leg. Marks are the `Mnn` symbols in course order and plan waypoints are the `WPnn` circles in track order; no mark uses `WP` or `W`. The plan waypoints are the start plus the tacks, gybes or sail changes the plan made (not one per mark). If the plan makes no tack or gybe on a leg, that leg has no tack or gybe waypoint; do not fail the step for a missing turn. Check the count, kind, order and relative position; read exact positions from the **CSV** or **Planned route** in the **Download** pulldown or the **Plan waypoints** table in the print, not from hard-coded latitude and longitude. The finish is a mark (`Mnn`) and has no waypoint; the track ends 0.05 nm past the finish mark on the finish line. With the drawer still open, open **Show inputs** and check that it lists no Route line. Close the drawer with its **×**: the chart shows the mark symbols with `Mnn` frames, the track on every leg with small waypoint circles with `WPnn` ids, and no plan-model note above the plan.
2. **A saved plan keeps them.**
   **Action:** Open **Plan Results** and press **Save this plan** in the **Saved plans** card. Reload the page in the browser. Read the panel, then open the saved plan from the **Saved plans** list.
   **Expected:** after the reload the chart shows no plan and the panel reads `No plan yet. Plan the route from Plan Setup: the schedule, its warnings and the exports and print appear here, and nothing is saved until then.` with the saved plan listed under **Saved plans**. Opening the saved plan brings back the schedule and the track from the saved copy: no planning-model note, the same waypoint circles with `WPnn` ids, the same legs and the same depth-plan state as before it was saved. The plan's row in **Saved plans** shows the `on screen` badge.
3. **An older saved plan names the model change.**
   **Action:** Run `./dev data load san-juan-1025-plan`. The load worked when it prints one line, `san-juan-1025-plan: saved plan 'san-juan-1025-plan — a sail change at a mark' on leg 1 of 'Puget Sound race' (id <n>), 3 legs; open it from Saved plans on the run page`, and returns to the prompt. If it stops with `already loaded`, the plan is in the store from an earlier load: open it the same way. On the run page, check that the event is `Puget Sound race` leg 1, open **Saved plans**, and open `san-juan-1025-plan — a sail change at a mark`.
   **Expected:** the plan shows the note `This plan was made with planning model version 1; the current model is version 4. Changed since then: boat and sail age adjustment, crew sail-change time, sail-change margin from the boat, course marks and waypoints, baseline and alternate depth plans, tack/gybe penalty. Plan the route again to use the current model.`

Covered by `apps/api/tests/test_waypoints_contract.py`, `apps/api/tests/test_planning_model.py`, `apps/api/tests/test_saved_plans.py` and `apps/web/src/waypoints.test.ts`.

## SCRUM-1423 — marks, waypoints and sail changes on the chart

**Goal:** Show that the chart marks roundings by shape, line marks by their line, and gives the symbol key for marks, waypoints and sail changes.

**System setup:** `Imported from day-1-long.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load day-1-long` runs in step 1 and prints the GPX path to choose in the page; a later step loads `small-clean-course`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card. The chart holds no course yet; step 1 loads and imports it.

1. **The Round the County marks read by shape.**
   **Action:** Run `./dev data load day-1-long`, press **Upload GPX**, then **Marks for course**, choose the path the load printed, answer **Replace them** if asked, and close **Plan Setup** with **Done**.
   **Expected:** the chart shows 12 marks and no line joins them, each with its frame `M01`..`M12` in course order. The nine starboard roundings are green squares, the start is a flag line labelled Start with `M01`, the finish is a checkered flag line labelled Finish with `M12`, and Iceberg Point is a thin dashed log line with a clock and its `Mnn`. Every mark with a comment carries an amber dot badge, and no mark shows a P or S letter or a `WP` id.
2. **The mark dialog names the symbols behind Legend.**
   **Action:** On the chart, right-click a green square mark. In the mark modal, read the **Legend** line under the header and above **Name**, press **Legend** to open it, then press **Legend** again to close it. Change its side to `Keep to port` and press **Save**.
   **Expected:** **Legend** is closed as one line; open, the key begins `For a round mark: keep to port or starboard by the shape.` and lists `round to port (red triangle)`, `round to starboard (green square)`, `no side (neutral circle)`, `Start line with flag`, `Finish line with checkered flag`, `Log line with clock`, and `a comment (a constraint wins) - amber dot badge`; closed again, the key words go. The edited mark becomes a red triangle at once and stays so after the modal closes.
3. **The start, log and finish marks are lines.**
   **Action:** Open the **mark modal** for the start, then the Iceberg Point log mark and the finish one after another.
   **Expected:** each draws its line symbol, not a circle or square; the log mark's symbol has the clock, and its comment stays readable in the modal.
4. **The waypoint key beside the schedule.**
   **Action:** Open **Plan Setup**, run `./dev data load small-clean-course`, import `small-clean-course.gpx`, set the start in **Start** to 7 November 2026, press **Plan the route** (the plan always routes over the water; there is no Route along the water box), and read the key above the schedule table.
   **Expected:** the key is headed `Waypoints and sail changes on the chart` and names `Waypoint` as a circle with its id, `Sail change` as a star with its id, and `User-moved waypoint` with the lock glyph. At 100% zoom the mark and waypoint ids read at the larger `0.72rem` size; a waypoint that shares a point with a mark sits offset with a leader line, and a sail-change star that shares a point with a tack or gybe circle sits offset with a leader line, so both symbols and both ids read (SCRUM-1461).
5. **A failed chart overlay is named.**
   **Action:** In the top bar, in the **Chart overlays** group, tick **Depth**, and in the **Network** tab wait for three failed Depth tile requests (CHS NONNA WMS returns 503). At the lower left of the chart, read the notice, then untick **Depth**.
   **Expected:** the base chart keeps drawing; an amber line at the lower left reads `The Depth overlay is not answering. The base chart still shows. Turn Depth off in the chart picker, or try again later.` (`data-testid="chart-overlay-notice"`); it appears once per overlay and goes when **Depth** is unticked or the chart changes, and is not on the printed sheet. The live depth shading check stays pending while CHS NONNA WMS returns 503.

Covered by `apps/web/src/markSymbol.test.ts`, `apps/web/src/SymbolKey.test.tsx`, `apps/web/src/ManoeuvreKey.test.tsx`, `apps/web/src/PlanPrint.test.tsx` and `apps/api/tests/test_waypoints_contract.py`.

## SCRUM-1418 — the planner draws waypoints along the track

**Goal:** Show that the planner treats marks as constraints, draws the plan as a track through waypoint circles, and names the waypoint kinds.

**System setup:** `Imported from san-juan-offshore.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-offshore` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **The track runs round to round through waypoints.**
   **Action:** Run `./dev data load san-juan-offshore`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), and press **Plan the route** (the plan always routes over the water; there is no Route along the water box, SCRUM-1465). Close the schedule drawer with its **×**.
   **Expected:** the marks are not joined to one another by straight course lines; one track line connects the plan's waypoint circles on every leg, including legs between marks, and ends 0.05 nm past the finish mark on the finish line. Straight lines show only when the router cannot route, with a leg warning. Mark and waypoint ids read at 100% zoom; a waypoint at the start mark is offset below the mark with a leader line, so neither symbol hides the other (SCRUM-1461). The first circle sits behind the start line, every leg runs from one circle to the next, and the mark symbols remain at the marks, separate from the waypoints. On this 4-mark course the plan's waypoints are WP01 start behind the start line, WP02 sail change at South, the tack waypoints in track order up leg 2 (one for each tack the plan made, on the leg's track; their count matches `Tacks n · Gybes 0` with Gybes 0), and a sail change waypoint at East; no waypoint sits at Finish. Leg 2 is a beat, so the track tacks inside the polar's 52° upwind edge and never sails straight into the wind (SCRUM-1479).
2. **The schedule names waypoints and marks.**
   **Action:** Open the schedule drawer and read the Leg column and the legs where the sail changes.
   **Expected:** each leg reads `M01 → M02` with the mark names beneath it (marks `Mnn` in course order); the waypoint circles and the Plan waypoints table carry `WPnn` ids in track order, and no mark shares an id with a waypoint. A sail change sits on a leg as a star with its id, and no leg is a straight chord from mark to mark. The sail-change rows sit under leg 2 at South and leg 3 at East only; leg 1 has none, and no row sits at Finish. The Plan waypoints table, the chart, the Route check and the exports name the same waypoints (SCRUM-1460, SCRUM-1462).
3. **The print lists the waypoint kinds.**
   **Action:** Press **Print the plan (map and tables)** and read the **Plan waypoints** table.
   **Expected:** the table has the columns Symbol, ID, Kind, Position and Lock; its rows include kind `start` behind the start line and the tacks, gybes or sail changes the plan made, each with its own WPnn id. No two rows share an id.

Covered by `apps/api/tests/test_waypoints_contract.py`, `apps/api/tests/test_waypoint_planner.py`, `apps/api/tests/test_manoeuvres.py` and `apps/web/src/waypoints.test.ts`.

## SCRUM-1422 — waypoints, the Replan action and the mark move alert

**Goal:** Show that waypoint edits collect until Replan, lock the moved waypoint, and that moving a mark asks before the course changes.

**System setup:** `Imported from san-juan-offshore.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-offshore` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **The plan waits for Replan.**
   **Action:** Run `./dev data load san-juan-offshore`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), and press **Plan the route** (the plan always routes over the water; there is no Route along the water box). Close the schedule drawer with its **×** and read the bar under the chart.
   **Expected:** no Replan bar is on screen while no waypoint edits are pending (SCRUM-1458). The track shows waypoint circles with ids.
2. **A chart click adds a locked waypoint at once.**
   **Action:** Click the water or the **track line** away from a waypoint and any marker.
   **Expected:** a new waypoint circle appears with the next free `WPnn` id and a lock badge, ringed as pending. A click on a marker (mark, waypoint, sail-change star, finding or glyph) adds nothing, and with no plan a chart click adds no mark (SCRUM-1466). The bar reads `1 waypoint edit is pending until you press Replan.` and **Replan** is enabled. No alert or yes-or-no question appears, and the plan is not solved again until Replan is pressed.
3. **A drag moves and locks the waypoint.**
   **Action:** Drag that **waypoint** circle a short distance.
   **Expected:** it follows the pointer, stays where it is dropped with the lock badge, and its pending ring stays. The bar names how many waypoint edits are pending; the mark move alert does not appear.
4. **A right click edits the lock.**
   **Action:** Right-click the waypoint. Read the dialog, press **Cancel**, open it again, uncheck `User moved waypoint`, and press **Save**.
   **Expected:** the dialog is headed `WPnn · Waypoint`, the checkbox `User moved waypoint` is checked, the note reads `Unchecked, the lock goes and the next Replan treats this as a free waypoint the planner may move.`, and **Convert to Mark** sits beside an i note that a waypoint is a point on the plan's track while a mark is part of the course. Cancel and Escape keep the lock; Save removes the lock badge and adds the waypoint to the pending edits.
5. **Delete a user waypoint (SCRUM-1468).**
   **Action:** Add a user waypoint on the chart, right-click it, press **Delete WPnn**, then **Keep WPnn** in the confirm block. Open it again, press **Delete WPnn**, then **Yes, delete WPnn**.
   **Expected:** Delete asks once with **Keep** and **Yes, delete**; Keep closes the question and keeps the waypoint. Confirming removes it from the chart and the pending bar counts the edit until **Replan**. A new chart click before Replan takes the next free WPnn (the deleted id stays reserved); after **Replan** the waypoint is gone from the chart, the Plan waypoints table and the exports.
6. **Replan solves through the locked waypoint.**
   **Action:** Lock the waypoint again for the test, or drag it once more, then press **Replan**.
   **Expected:** the plan solves again and the track passes through the moved waypoint; with no edits pending the Replan bar goes away, and the waypoint keeps its id, place and lock badge.
7. **Moving a mark asks first.**
   **Action:** Drag a **mark** a short distance.
   **Expected:** the alertdialog `Changing the course` reads `You are changing the course. Your changes will be lost unless you save.` with **Save**, **Save as** and **Cancel**. Press **Cancel**: the mark goes back to where it was. Drag it again and press **Save**: the plan is solved again for the changed course; **Save as** also saves the new plan.
8. **Convert a waypoint to a mark (SCRUM-1466).**
   **Action:** Right-click a user waypoint, press **Convert to Mark**, read the alertdialog, and press **Cancel**. Then repeat and press **Save**.
   **Expected:** the point becomes the next course mark `Mnn` in course order, and the `Changing the course` alert asks before the plan is lost. **Cancel** restores the mark and the waypoint; **Save** solves the plan again for the course with the new mark.
9. **Dialogs open above the Plan Results drawer (SCRUM-1467).**
   **Action:** Open **Plan Results** so the drawer covers the right side of the chart. Right-click a waypoint (or a mark) on the chart with the drawer still open, and use **Cancel** and then **Delete** (or **Convert to Mark**) in the dialog.
   **Expected:** the dialog sits fully above the drawer and the floating cards, and every control in it (including Delete) is visible and clickable without closing the drawer. Cancel leaves the drawer open; the chart brings the dialog forward again when another waypoint is right-clicked.

Covered by `apps/web/src/waypoints.test.ts`, `apps/web/src/MarkModal.test.tsx`, `apps/web/src/RunChart.test.tsx` and `apps/web/src/usePlan.test.tsx`.

## SCRUM-1430 — a new waypoint takes the next free WPnn and keeps its id

**Goal:** Show that a waypoint added on the track takes the next free WPnn id, keeps that id through edits, and no generated waypoint reuses it.

**System setup:** `Imported from small-clean-course.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-clean-course` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **Two clicks take the next two ids.**
   **Action:** Run `./dev data load small-clean-course`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), press **Plan the route** (the plan always routes over the water; there is no Route along the water box), close the drawer with its **×**, and read the highest `WPnn` id on the chart. Then click the water twice, away from the existing circles and markers.
   **Expected:** the first new waypoint takes the next free `WPnn` (the highest number on screen plus one) and the second takes the number after it. Both are locked, no two waypoint circles show the same id, and no mark uses `WP` or `W` (marks stay `Mnn`).
2. **The id stays through drag, unlock and Replan.**
   **Action:** Drag the first new waypoint, right-click it, uncheck `User moved waypoint`, press **Save**, then press **Replan**.
   **Expected:** the waypoint keeps its own `WPnn` id throughout; after Replan the planner's generated waypoints skip that id, so the plan's waypoint circles and the **Plan waypoints** table each show it once.
3. **A saved plan keeps the user waypoint.**
   **Action:** Save the plan from **Saved plans**, then open it again from the list.
   **Expected:** the saved plan shows the same user waypoint with its id and lock state as it had when saved.

Covered by `apps/api/tests/test_waypoints_contract.py`, `apps/api/tests/test_waypoint_planner.py`, `apps/web/src/waypoints.test.ts` and `apps/web/src/exports.test.ts`.

## SCRUM-1419 — baseline and alternate depth plans, and unknown depth as a warning

**Goal:** Show that a plan shows the baseline by default, offers a faster alternate through unknown-depth water with the warning, and treats unknown depth as a warning row in the route check.

**System setup:** `Imported from san-juan-offshore.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-offshore` runs in step 1 and prints the GPX path to choose in the page; a later step loads `northern-century-2026`.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **The baseline is shown by default.**
   **Action:** Run `./dev data load san-juan-offshore`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), press **Plan the route**, and read the area above the schedule table.
   **Expected:** no depth-plan message, no **Show alternate plan** button, no **Baseline | Alternate** toggle and no alternate depth warning appear; the plan is the baseline in known-depth water.
2. **Unknown depth is a warning row, not a blocker.**
   **Action:** Open **Plan Setup**, run `./dev data load northern-century-2026`, import the path the load prints (answer **Replace them** if asked), set a start on 5 September 2026, close **Plan Setup** with **Done**, and press **Check** in the Route check panel.
   **Expected:** the check answers with warning rows whose bold object is `Leg 1`, `Leg 2` and `Leg 3` and whose message says the depth recording has no data along that leg. They are warnings with **Move waypoint**, not blockers; the route check verdict is not blocked by them.
3. **The alternate is offered with its message and warning.**
   **Action:** On a plan whose straight chords touch unknown-depth water and whose alternate finishes at least a minute sooner, read the area above the schedule table, press **Show alternate plan**, read the **Baseline | Alternate** toggle, then press **Baseline**.
   **Expected:** the baseline shows the message `The course could be finished HH:MM sooner, but the track touches areas not covered by existing reference data.` with **Show alternate plan**. Pressing **Show alternate plan** shows the **Baseline | Alternate** toggle with **Alternate** active and the warning `This plan may cross areas not covered by existing reference data.` Pressing **Baseline** returns to the baseline and takes the warning away. When no baseline exists, the alternate is the only plan shown with the warning, and there is no toggle or message.

No bundled course returns both depth plans yet, so step 3 waits for a course with unknown-depth water; the two-plan and no-baseline cases are held by `apps/api/tests/test_depth_plans.py` and `apps/web/src/Schedule.test.tsx`. SCRUM-1429 is a server paging fix with no screen change and is covered by unit tests.

## SCRUM-1421 — route check rows name the object and Move waypoint acts on it

**Goal:** Show that each route-check row starts with the mark, waypoint or leg it is about, and that Move waypoint acts on that object.

**System setup:** `Imported from small-land-crossing-course.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-land-crossing-course` runs in step 1 and prints the path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to a time today that has wind. The chart holds no course yet; step 1 loads and imports it.

1. **The row names the leg first.**
   **Action:** Run `./dev data load small-land-crossing-course`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), press **Plan the route**, close the schedule drawer with its **×**, and read the Route check list.
   **Expected:** each finding row starts with the object in bold, such as `Leg 2` for the land and shallow-water finding, before the level marker, code and message. Every row has a **Move waypoint** button.
2. **Move waypoint on a leg selects its nearest waypoint.**
   **Action:** Press **Move waypoint** on the `Leg 1` row, look at the chart, drag the selected waypoint circle, then press **Replan**.
   **Expected:** the press selects the nearest waypoint circle on that leg and marks the row; the drag locks the waypoint as a pending edit, and **Replan** solves again through it. A finding on a waypoint itself starts its row with that `WPnn` id.
3. **Move waypoint on a mark starts a mark move.**
   **Action:** Open **Plan Setup**, run `./dev data load day-1-long`, import the path the load prints (answer **Replace them** if asked), close **Plan Setup** with **Done**, and press **Check** in the Route check panel. If the check names a mark, press **Move waypoint** on that row.
   **Expected:** a mark finding starts with `Mark <number>` in bold. Its **Move waypoint** selects that mark and starts a mark move: the `Changing the course` alert with **Save**, **Save as** and **Cancel** appears before the mark moves. Cancel leaves the mark where it was.

Covered by `apps/api/tests/test_validation_api.py`, `apps/web/src/validation.test.ts`, `apps/web/src/ValidationPanel.test.tsx` and `apps/web/src/RunChart.test.tsx`.

## SCRUM-1424 — exports and print show marks, waypoints and the alternate warning

**Goal:** Show that GPX, CSV and print show marks as marks, waypoints as waypoints, and carry the depth warning while the alternate is shown.

**System setup:** `Imported from san-juan-offshore.gpx`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-offshore` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **The GPX export separates marks and track.**
   **Action:** Run `./dev data load san-juan-offshore`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), press **Plan the route**, close the drawer with its **×**, drag one waypoint, press **Replan**, open the schedule drawer, and press **Download GPX**. Open the downloaded file in a text editor.
   **Expected:** the metadata description is `plan export`. Each mark is a `wpt` with its name and a comment `role: <role>; side: <side or none>`. The track is one `trk` whose track points are named `<kind> <id>` for the waypoints: start, tacks, gybes, sail changes and the locked user waypoint. Marks are not written as track points, and no waypoint is written as a `wpt`.
2. **A plan export is not imported as a course.**
   **Action:** Return to **Plan Setup**, press **Upload GPX**, then **Marks for course**, and choose the GPX file just downloaded.
   **Expected:** the import is refused with `This file is a saved plan export. Importing saved plans is not supported at this time.` The course on the chart does not change.
3. **The CSV has object rows and the depth warning when shown.**
   **Action:** Press **Download CSV** and read its header and first rows. With a plan whose alternate is shown, download the CSV again.
   **Expected:** the CSV has an `object` column, a row for each rounding mark, start, finish and log mark, and a row for each plan waypoint with its kind. Normally there is no warning line; while the alternate is shown a line begins `# warning:` with the alternate's message, or `The alternate plan touches areas not covered by existing reference data.` when it has no message of its own.
4. **The print draws the new symbols.**
   **Action:** Press **Print the plan (map and tables)** and look at the picture and the tables.
   **Expected:** the marks are drawn with their rounding symbols, start, finish, log lines and comment badges; the waypoints are plotted along the track as circles (`● WPnn`) and sail changes as stars (`★ WPnn`) with the lock on the user-moved waypoint. The sheet has the sections **Sail changes**, **Marks** and **Plan waypoints**; the **Plan waypoints** table has the columns Symbol, ID, Kind, Position and Lock, and the moved waypoint's Lock cell reads `🔒 user-moved`. While the alternate is shown, the sheet prints its depth warning.

Covered by `apps/api/tests/test_exports.py`, `apps/api/tests/test_pdf.py`, `apps/web/src/printing.test.ts` and `apps/web/src/PlanPrint.test.tsx`.

## SCRUM-1415 — current greater than the boat speed

**Goal:** Show that a plan on water where the current is faster than the boat returns a gap that names the current and finishes without a hang or crash.

**System setup:** `Imported from deception-pass-current-course.gpx`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` in place of the down and up pair when the recorded stack is already current). The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card and choose `J/120 - Generic` in **Boat and polar**. The chart holds no course yet; step 2 loads and imports it.

1. **The weak polar table loads and is chosen.**
   **Action:** Run `./dev data load current-beats-boat-polar`, open the boat's polar view, choose **Import**, pick `current-beats-boat-polar.csv`, press **Save polar**, and confirm the row `current-beats-boat-polar` is selected in **Polar sets**.
   **Expected:** the row `current-beats-boat-polar` appears with generic confidence and is the chosen table; its cells show 1.00 kn through the water at 6, 10 and 14 kn of wind.
2. **The current beats the boat and the plan names the gap.**
   **Action:** Run `./dev data load deception-pass-current-course`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), choose `J/120 - Generic` in **Boat and polar**, set the **Start** date to 7 November 2026 and the **Start time** to 07:00, and press **Plan the route**.
   **Expected:** the plan returns without a hang or crash with a **Gap** leg whose warning begins `leg N (` and reads `is a gap: the boat makes` followed by about 1.00 kn through the water `against` a negative current of about 2.5 to 4.8 kn; the legs after the gap read **Estimated** and the estimated-legs warning is shown. The other leg is **Planned** and shows the ground speed with the current.

Covered by `apps/api/tests/test_evaluate.py` for the current gap and by `scripts/tests/test_testdata.py` for the set in the manifest.

## SCRUM-1091 — the footer and Feedback copy the same triage block

**Goal:** Show that the footer's version button and the Feedback **Copy version** button paste the same triage block, which names the state at the moment of the press.

**System setup:** `Imported from small-clean-course.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-clean-course` prints the path or files to choose in the page.

**Initial app state:** Open the run page on 5173. On a fresh store there is no race and the store
seeds three boats, each with its class table: in **Plan Setup**, press **Save the race** in the
**Race** card below **Boat and polar** (the defaults are fine), press **Upload GPX**, then **Marks for course**, choose
the printed file, and wait for the marks. Choose `J/120 - Generic` in **Boat and polar**, set the
start in **Start** to 7 November 2026, press **Plan the route**, then press **Done**.

1. **The footer copies the full block.**
   **Action:** Press the version button at the right end of the footer and paste somewhere.
   **Expected:** one field a line: `Sailboat race routing v<version>-<hash>`, `Page:` (the full
   address), `Viewport:`, `Timezone:`, `Browser:`, `State:` (race, leg, plan `unsaved`, course name,
   id and mark count), `Boat:` (name and id, type, polar name and id, confidence), `Plan inputs:`
   (start, model, route, margin, units, bearings) and `Chart:` (zoom, centre, base, overlay, step).
   No blank lines.
2. **Feedback copies the same block.**
   **Action:** Press the speech-bubble icon at the right end of the top bar to open **Feedback**,
   press **Copy version** next to **Copy for chat or a ticket:**, and paste somewhere.
   **Expected:** the pasted text is identical to the footer's block from step 1. The button reads
   **Copy version** and carries no `v<version>` label of its own.
3. **The same acknowledgement.**
   **Action:** Press either copy button and watch it.
   **Expected:** after a copy, the button reads `version info copied to clipboard` for about two
   seconds, then returns to its normal label; when the clipboard is refused, it reads `nothing was
   copied: the clipboard is blocked`.
4. **One version label on the page.**
   **Action:** Look at the top bar and the footer with no dialog open.
   **Expected:** the footer's version button is the only place on the page that shows
   `v<version>-<hash>`.

Covered by `apps/web/src/versionInfo.test.ts`, `apps/web/src/App.test.tsx`,
`apps/web/src/FeedbackPanes.test.tsx` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1270 — top bar controls: Plan Setup word and icon, Plan Results performance icon, Settings title

**Goal:** Show that the top bar has one row of controls in one style, with the Plan Setup words and icon, the Plan Results performance icon, and the Feedback and Settings titles.

**System setup:** `Imported from small-clean-course.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-clean-course` prints the GPX path to choose in the page.

**Initial app state:** Open the run page on 5173 on a desktop window.

1. **One row of controls in one style.**
   **Action:** Look at the right-hand end of the top bar.
   **Expected:** the row reads Plan Setup, Plan Results, Feedback and Settings in that order; Plan Setup is one button with the words Plan Setup, a vertical divider and a clipboard icon (board, clip and three list rows), at the same height, border and radius as the three icon buttons; nothing clips or wraps. ✅ / ❌ / ⚠️
2. **Plan Setup.**
   **Action:** Hover the Plan Setup button, then press it.
   **Expected:** the title reads `Plan Setup: the race, course, boat, polar and start`; the press opens the Plan Setup modal; Escape returns the focus to the button. ✅ / ❌ / ⚠️
3. **Plan Results.**
   **Action:** Hover the Plan Results button, then press it.
   **Expected:** the title reads `Plan Results: the schedule and saved plans`; the accessible name stays `Plan Results`; the icon is a sailboat beside three rising solid bars, with no wave; the press opens the schedule drawer and `aria-expanded` turns true. ✅ / ❌ / ⚠️
4. **Feedback and Settings.**
   **Action:** Hover the Feedback and Settings buttons.
   **Expected:** Feedback keeps the message square, its hover text and spoken name are `Send feedback`; Settings keeps the gear and its title reads `Settings: units, bearings and display choices`. ✅ / ❌ / ⚠️
5. **Tablet width.**
   **Action:** Narrow the window to tablet width (for example 1024 px and 900 px) and look at the row beside the place search, the overlay picker, the model selector, the chart picker and the overlay checkboxes.
   **Expected:** the row stays on one line with no clipping and no wrap; every control is still reachable and its title shows. ✅ / ❌ / ⚠️

Covered by `apps/web/src/App.test.tsx` for the names, titles, icon hidden from the accessible name, row order, the dialog and the schedule toggle. The wrap at tablet width is eyes only.

## SCRUM-1457 — Map screen layout, pickers, footer facts and chart framing

**Goal:** Show that the Map screen matches the agreed mock-up: top bar groups, Settings map layers, footer weather facts, and a fit that keeps marks and track clear of the floating cards.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start the stack with `./dev down -v; ./dev up --recorded; ./dev version`. `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan to the running stack.

**Initial app state:** open the run page on 5173 at 1440 × 900, press **Plan Results**, and under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`.

1. **Top bar.**
   **Action:** Read the top bar. Then narrow the window to 768 px and read the bar again.
   **Expected:** the left reads the app glyph (two cyan pins joined by a dashed route, on the dark tile that matches the bar) and **Route Planner**, then **Find a place**. The centre holds the map picker (folded-paper icon, map name such as `NOAA nautical`) and the weather model picker (layers icon, model name), names only, with no Model or Chart label. On the right, **Plan Setup** shows the clipboard icon and word, **Plan Results** the sailboat with three rising bars. As the window narrows, the right-hand controls first move to a second row; narrower again, the two pickers move to their own row below the top bar in the same order and the right-hand controls return to the top bar. **Plan Setup** keeps its word at every width the planner shows. Below 768 px the page shows the phone notice instead of the planner.
2. **Settings → Map layers.**
   **Action:** Open the gear, read the **Map layers** group, toggle **Depth**, then find **Weather glyphs**.
   **Expected:** **Weather overlay** lists Wind, Current and Waves; **Depth (CHS bathymetry shading)**, **Seamarks (OpenSeaMap)** and **Weather glyphs** are tick boxes with Depth and Seamarks on at first run; the soundings and depth note sits under them. Toggle Depth: the chart credit gains or loses `Bathymetry © CHS NONNA`. The old chart top-left toggle panel is gone.
3. **Footer weather facts.**
   **Action:** Look at the footer left of the version with the saved plan open. Then open **Plan Setup**, open **Start**, choose a model in **Forecast model**, plan a fresh route or replan to return to the live reading, and read the footer again. The top bar model picker is disabled in this build; its title reads `The weather model is chosen on the start card; this picker does not change it yet`.
   **Expected:** a live reading with a fetched conditions report shows `Wind model: <model> · Last update: <date time or Not available> · Retrieved: <date time>` left of the version, following the model chosen in **Forecast model** (`Automatic — HRRR, then GFS` at first). With no model run time the line reads `Last update: Not available`. An opened saved plan shows its saved weather record only, not the live report; a saved plan with no source record shows `Weather source not recorded`; when the saved plan closes, the live line returns. When the conditions request fails, the footer shows no facts. The page does not auto-refresh and shows no next update because the provider publishes no next update time (SCRUM-1494). A saved plan keeps its own model and numbers: changing **Forecast model** does not replan it.
4. **Chart framing on open.**
   **Action:** Open **Plan Results** (if it is closed), then under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`. Wait for the chart to settle. Do not pan yet.
   **Expected:** every mark and the plan track fit inside the chart left of the open panel and stay clear of the top bar, footer, Route check card, Conditions readout, map controls and timeline.
5. **A hand pan is kept.**
   **Action:** Pan the chart by hand until at least one mark leaves the view, and wait.
   **Expected:** the view you moved by hand stays where it was moved; the chart does not snap back. Show all marks is checked in SCRUM-1098 step 3.
6. **Cards at narrow widths.**
   **Action:** Check the chart with the drawer closed and open at 1440 × 900, 1024 px and 768 px wide; drag one plan waypoint (a `WPnn` circle such as WP02 or WP04, not a course mark `Mnn`) a short distance so the Replan bar shows. A mark drag opens the `Changing the course` alert and is SCRUM-1422 step 7.
   **Expected:** the Conditions readout, Route check card, chart credit, map controls and time bar stay inside the window, do not cover each other or the plan and marks, and stay reachable with Plan Results open. The Replan bar reads `1 waypoint edit is pending until you press Replan.` with **Replan** enabled; it sits in its own top row below the top bar and the Conditions readout moves below it while it shows (SCRUM-1500).
Not repeated here: clicking the track line, the mark and waypoint dialogs, convert to mark and delete are key SCRUM-1438's checks (SCRUM-1422 steps 2, 4, 5, 7, 8 and 9); step 9 opens the dialogs above the Plan Results drawer.

## SCRUM-1232 — Plan the route shows a working status while the plan runs

**Goal:** Show that Plan the route says it is working while the plan runs, and that the status clears on success and on failure.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load san-juan-offshore`; the load command prints the path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. Open DevTools on the **Network** tab. The chart holds no course yet; step 1 loads and imports it.

1. **The status shows while the plan runs.**
   **Action:** Import `san-juan-offshore.gpx` with **Upload GPX**, then **Marks for course** (answer **Replace them** if asked). In DevTools, throttle the network to **Slow 3G**, then press **Plan the route**.
   **Expected:** the bar shows `Planning the route…` beside the plan controls, announced as a status message; three dots move one after the other after the text while the plan runs, and the dots do not change the message; with the system reduce-motion setting on, the dots stay still; the **Plan the route** button is disabled; Plan Setup stays open while the request waits.
2. **Success clears the status and opens the schedule.**
   **Action:** Return the network to normal and press **Plan the route**; if the request was blocked, remove the block in DevTools and press **Plan the route** again.
   **Expected:** `Planning the route…` disappears, Plan Setup closes and the schedule opens in the Plan Results drawer for the new plan; the **Plan the route** button is enabled again for the next run.
3. **A failed request clears the status and shows the error.**
   **Action:** In DevTools, open the **Network request blocking** tab and add the pattern `*api/v1/legs/*/plans`. Press **Plan the route** and wait for the request to fail.
   **Expected:** `Planning the route…` disappears, an error message shows, Plan Setup stays open and **Plan the route** is enabled again. A request that cannot reach the server shows `Could not reach the server. Check your connection and try again.`; a refusal from the API shows the API's sentence.

## SCRUM-1455 — Plan Setup course rows and no course provenance

**Goal:** Show that course rows are compact with no Official or Verified labels, long note lists stay reachable, and no course needs a confirmation gate.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load san-juan-offshore`; the load command prints the path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026. The chart holds no course yet; step 1 loads and imports it.

1. **The row is one summary line.**
   **Action:** Import `san-juan-offshore.gpx` with **Upload GPX**, then **Marks for course** (answer **Replace them** if asked) and read its row in **Available courses**.
   **Expected:** the row reads `4 marks · <distance> nm · v1 · stored <date>` with its source line `Imported from san-juan-offshore.gpx`. No `Official course` or `Verified course` label appears anywhere in Plan Setup.
2. **Mark notes are one inline list on a short list.**
   **Action:** Read the mark notes under the row you imported (`san-juan-offshore.gpx`, 4 marks).
   **Expected:** notes read as one comma-separated list (for example `M01: start, M02: no rounding, M03: no rounding, M04: finish`), not one stacked line per mark. All 4 notes show at once: the list ends with the last note, with no `+N` and no **Show all** button.
3. **A long note list ends with +N and Show all.**
   **Action:** Run `./dev data load small-rounding-course` in the terminal; it prints the full path of `small-rounding-course.gpx` to choose (the file sits under `apps/web/src/fixtures/gpx/`). Import that file with **Upload GPX**, then **Marks for course** (answer **Replace them** if asked), and read the mark notes under its row (6 marks). Then press **Show all**, and then **Show less**.
   **Expected:** the default view is at most two lines and ends with `+2` and **Show all** (4 notes shown, 2 hidden). **Show all** shows the full list of 6 notes and the button reads **Show less**. **Show less** folds the list back to at most two lines with `+2` and **Show all**.
4. **No confirmation gate.**
   **Action:** In **Available courses**, click the `Imported from san-juan-offshore.gpx` row (4 marks) to plan it again; press **Replace them** if the page asks. (`small-rounding-course.gpx` lies in San Francisco Bay water with no live current station, so it does not plan on this live stack; its plan is checked on the recorded stack in SCRUM-926 step 3.) Press **Plan the route** without any confirmation step; the plan opens in the **Plan Results** drawer and Plan Setup closes. Reopen **Plan Setup**, press **Upload GPX**, choose `san-juan-offshore.gpx` again and press **Replace them** if asked. Read the question about the stored course, then press **Use the stored course**.
   **Expected:** the plan runs without an official or verified confirmation gate. The stored-course question reads `This leg already holds this course: 4 marks · v1 · stored <date>. Use it, or upload the file as a second course.` with **Use the stored course** and **Upload it again**, and no Official or Verified wording. **Use the stored course** closes the question, keeps the 4 marks on the chart and adds no second row to the list.
5. **An old saved plan opens clean.**
   **Action:** Run `./dev data load san-juan-1025-plan` in the terminal, then reload the page in the browser. (The **Saved plans** list reads once when the page loads; a plan loaded while the page is open shows only after the reload.) Open **Plan Results** (if it is closed), and under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`.
   **Expected:** the plan opens with its schedule and no confirmation warning or `(official)` or `(verified)` text on screen, in the print view, in exports or in the PDF.

## SCRUM-1456 — Plan Results opens narrower with an easier resize grip

**Goal:** Show that Plan Results leaves more chart visible by default, that its left-edge grip is easy to grab, and that its width limits still hold.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-1025-plan` posts the course and the saved plan to the running stack.

**Initial app state:** open the run page on 5173 in a desktop window at 1440 × 900, press **Plan Results** in the top bar, and under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`.

1. **The default width leaves half the chart.**
   **Action:** Read the drawer width at 1440 × 900, then resize the window to 1080 px wide, then to 1024 px and 900 px wide with the drawer open. Close the drawer, reload at 1440 px with a remembered width of 600 px, then narrow the window to 1024 px.
   **Expected:** the drawer is about 624 px at 1440 px and 1280 px, 520 px at 1080 px, 464 px at 1024 px and 340 px at 900 px: `max(280 px, min(39rem, 50% of the window, window - 560 px))`. The chart left of the drawer always keeps at least 560 px, and its marks stay visible. The 560 px chart minimum also caps a remembered width and the open drawer as the window narrows.
2. **The grip is easy to grab.**
   **Action:** Move the pointer near the left edge of the drawer, up to about 8 px into the border, and drag left and right. Then focus the grip and press the arrow keys.
   **Expected:** the pointer shows the resize cursor over the wider grip area (at least 16 px wide on desktop, larger on touch) while the visible grip line stays slim. Drag resizes the drawer. Arrow keys resize it too and the focus ring is visible.
3. **The limits are unchanged.**
   **Action:** At 1440 px wide, drag the drawer narrower step by step, then wider as far as it goes; narrow the window below 900 px; widen the window to 1952 px, drag the drawer narrower step by step, and keep dragging below 280 px; then open it again from the handle at the right edge.
   **Expected:** the drawer narrows in steps as you drag; dragged below the smaller of one third of the window and 280 px (280 px on a desktop window) it closes and leaves the handle at the right edge, and the handle reopens it; at 1952 px the first narrower drag narrows the drawer instead of closing it; dragged wider it stops with at least 280 px of chart left; below 900 px it takes the full width; the width you dragged to is remembered next time the drawer opens; the default is only used when no width was saved.

## SCRUM-1464 — Route check reads the plan hour and the time bar moves to the plan start

**Goal:** Show that Route check reports missing wind or current from the plan's own hour, not the map hour, and that opening a plan moves the time bar to its start.

**System setup:** `Imported from san-juan-offshore.gpx`. Start the stack with `./dev down -v; ./dev reset; ./dev version` (or `./dev up` in place of `./dev reset` when the checkout is already current). `./dev version` checks live weather and needs the network. The version check passes (`./dev version` agrees with the page footer and the checkout); a mismatch between the checkout and the page is a stop test and goes to triage. Then run `./dev data load san-juan-offshore`; the load command prints the path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to 7 November 2026, 10:00. The chart holds no course yet; step 1 loads and imports it.

1. **The route check runs with the plan.**
   **Action:** Import `san-juan-offshore.gpx` with **Upload GPX**, then **Marks for course** (answer **Replace them** if asked). In **Plan Setup**, press **Plan the route** and wait for the schedule drawer to open; close the drawer with its **×** and read the **Route check** card at the chart's upper left. The check runs as the first part of the **Plan the route** press, so the card is on screen only after it.
   **Expected:** the Route check card appears with its **Check again** button, and it has no `No data for: wind and current series.` line when the plan's own hour has wind and current. The chart's Conditions card may still say its own hour is offline, with its **Retry the wind** action, as before.
2. **Opening a plan moves the time bar to the plan start.**
   **Action:** After the plan from step 1, read the footer time bar and the Conditions readout.
   **Expected:** the time bar has moved to the plan's start hour (7 November 2026, 10:00): the **Now** step counts from 7 November 2026, 10:00, and the Conditions readout shows the wind and current for that hour.
3. **An out-of-range hour is refused by name.**
   **Action:** Open **Plan Setup**, set **Start** to 7 November 2017, 10:00 (before the free archives begin), read the error, then press **Plan the route**.
   **Expected:** the error reads `2017-11-07 is before 2018-01-01, where the free archives begin`; the plan is refused with the same reason, no schedule opens and no plan is on the chart. The `No data for: wind and current series.` line is not checked here on the live stack; the tests cover it.
4. **Depth gaps keep their own line.**
   **Action:** In **Plan Setup**, set **Start** back to 7 November 2026, 10:00, then close **Plan Setup**. In the top bar search, type `47.0 N, 122.5 W` and pick the place, so that point sits at the chart centre. Right-click mark **M02** on the chart, press **Move**, click the chart at that centre point, and press **Save**. Press **Check again** in the **Route check** card and read the card.
   **Expected:** the card shows `Plan Setup had insufficient data in M02 along the course.` with its `depth_gap` row; the point is on land, outside the recorded depth water, and that is intended. The plan from step 1 is cleared because the marks changed, and **Plan the route** still runs, with the gap as a warning.


## SCRUM-1491 — GPX upload and download pulldowns with type checks and messages

**Goal:** Show that Upload GPX and Download are pulldowns with the agreed choices, that a file is checked before an upload of marks, and that downloads ask before a one-object file and carry the agreed messages and names.

**System setup:** `Imported from small-clean-course.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-clean-course` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173, press **Plan Setup**, and if the **Race** card shows, press **Save the race**. The chart holds no course yet; step 1 loads and uploads it.

1. **Upload GPX is one pulldown with Marks for course.**
   **Action:** Run `./dev data load small-clean-course`; the load prints the GPX path to choose in the page. In **Available courses**, press **Upload GPX ▾** and read the menu. Press **Marks for course**, choose the printed path, and answer **Replace them** if asked.
   **Expected:** the button reads `Upload GPX ▾` and its menu has one item, `Marks for course`; no file dialog opens until the item is pressed; after the choice the course marks are on the chart. ✅ / ❌ / ⚠️
2. **A file with tracks asks before an upload of marks only.**
   **Prepare test data:** make a copy of `small-clean-course.gpx` and add a `<trk><trkseg><trkpt lat="48.5" lon="-122.9"/></trkseg></trk>` line between `</wpt>` and `</gpx>`.
   **Action:** Press **Upload GPX ▾**, press **Marks for course**, and choose the copy. Press **Cancel**. Press **Upload GPX ▾**, press **Marks for course**, choose the copy again, and press **Upload**.
   **Expected:** a line reads `The file you specified contains marks and tracks. Only marks will be uploaded.` with **Upload** and **Cancel** beside it; **Cancel** uploads nothing and changes no mark; **Upload** puts the file's marks on the chart and ignores its track. ✅ / ❌ / ⚠️
3. **A file over 2 MB is refused with its size.**
   **Prepare test data:** copy any file larger than 2 MB and name the copy with a `.gpx` ending.
   **Action:** Press **Upload GPX ▾**, press **Marks for course**, and choose that copy.
   **Expected:** a red message reads `a GPX upload carries at most 2 MB and this file is <n.n> MB`; the marks on the chart do not change. ✅ / ❌ / ⚠️
4. **Download is one pulldown with the five choices.**
   **Action:** Choose `J/120 - Generic` in **Boat and polar**, set **Start** to 7 November 2026 10:00, press **Plan the route**, open **Plan Results**, and press **Download ▾** in the action bar. Press **Escape**.
   **Expected:** the menu lists `CSV`, `Marks for course`, `Waypoints for track`, `Marks and waypoints` and `Planned route` in that order; Escape closes the menu and returns the focus to the button; there are no separate Export GPX or Export CSV buttons. ✅ / ❌ / ⚠️
5. **Marks for course asks first and writes the marks only.**
   **Action:** Press **Download ▾** and press **Marks for course**. Read the question. Press **Cancel**, then press **Marks for course** again and press **Download**. Read the file name and the first lines of the file.
   **Expected:** the question reads `Marks and waypoints currently shown. Only marks will be downloaded.` with **Download** and **Cancel**; **Cancel** downloads nothing; **Download** saves `<name>-marks-<YYYY-MM-DD>.gpx` where `<name>` is the plan or leg name in lower case with hyphens and the date is today; the file holds one `<wpt>` per mark with `<name>Mnn</name>`, `<cmt>role: <role>; side: <side></cmt>` and `<desc>`, and no `<trk>`. When no mark on the chart names a rounding side, a line under the bar reads `No mark names a rounding side. The file continues as marks with no side.` ✅ / ❌ / ⚠️
6. **Waypoints for track asks first and writes the track only.**
   **Action:** Press **Download ▾** and press **Waypoints for track**. Read the question, press **Cancel**, then press **Waypoints for track** again and press **Download**. Read the file name and the first lines.
   **Expected:** the question reads `Marks and waypoints currently shown. Only waypoints will be downloaded.` with **Download** and **Cancel**; **Cancel** downloads nothing; **Download** saves `<name>-waypoints-<YYYY-MM-DD>.gpx`; the file holds one `<trk>` with one `<trkpt>` per plan waypoint named `<kind> WPnn` in track order (for example `start WP01`, `tack WP02`), and no `<wpt>`. ✅ / ❌ / ⚠️
7. **Marks and waypoints writes both with no question.**
   **Action:** Press **Download ▾** and press **Marks and waypoints**. Read the file name and its first lines.
   **Expected:** no question shows; the file is `<name>-marks-waypoints-<YYYY-MM-DD>.gpx` and holds the `<wpt>` marks and one `<trk>` of the waypoints. ✅ / ❌ / ⚠️
8. **Planned route and CSV download under their names.**
   **Action:** Press **Download ▾** and press **Planned route**, then press **Download ▾** and press **CSV**. Read both file names.
   **Expected:** **Planned route** saves the server plan GPX as `<name>-planned-route-<YYYY-MM-DD>.gpx`; **CSV** saves the schedule CSV as before. ✅ / ❌ / ⚠️

Covered by `apps/web/src/GpxImport.test.tsx`, `apps/web/src/gpxExport.test.ts`, `apps/web/src/Schedule.test.tsx` and `apps/web/src/RunPage.test.tsx`.

## SCRUM-1493 — top bar controls, weather grid, footer facts, rounding arcs and place search

**Goal:** Show that the top bar controls and their hover text, the weather model selector and the weather grid, the footer weather facts, the mark rounding arcs and the cleared place search match the agreed 0.2.8 design.

**System setup:** `Imported from san-juan-offshore.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-offshore` runs in step 1 and prints the GPX path to choose in the page; a later step loads `san-juan-1025-plan`.

**Initial app state:** open the run page on 5173 at 1440 × 900 on the live stack. Open DevTools on its **Network** tab. The chart holds no course yet; step 1 loads and plans it.

1. **The top bar controls sit in one row with the agreed hover text.**
   **Action:** Run `./dev data load san-juan-offshore`; the load prints the GPX path. Press **Upload GPX ▾**, press **Marks for course**, choose the path, and answer **Replace them** if asked. Choose `J/120 - Generic` in **Boat and polar**, set **Start** to 7 November 2026 10:00, press **Plan the route**, and close the drawer with its **×**. Look at the right-hand end of the top bar and hover each control.
   **Expected:** the row reads Plan Setup, Plan Results, Feedback and Settings in that order; the Plan Setup title reads `Plan Setup: the race, course, boat, polar and start`; the Plan Results title reads `Plan Results: the schedule and saved plans`; the Feedback hover text and spoken name are `Send feedback`; the Settings title reads `Settings: units, bearings and display choices`; at 1024 px the row stays on one line and every control is reachable. ✅ / ❌ / ⚠️
2. **The model picker drives the weather grid.**
   **Action:** In the open Network tab press **Fetch/XHR**, type `weather-grid` in **Filter**, and clear the list. Read the **Model** picker in the centre of the top bar, hover it, and change it to another model. Press the `weather-grid` row the change makes, open its **Payload** tab, and read `model`. Open **Settings** and read the source line under **Weather grid legend**. Reload the page, read the picker, and open **Settings** again.
   **Expected:** the picker is enabled and lists the forecast models (for example HRRR and GFS); its hover title reads `Weather model: the grid and its forecast hours`; the request the change makes has the new model in its `model` field, its **Status** column reads `200`, and the chart's weather grid redraws; the Settings line reads `Weather grid source: <chosen model>.`; the reload keeps the chosen model. ✅ / ❌ / ⚠️
3. **The weather grid draws wind, current and waves with its legend and ticks.**
   **Action:** Open **Settings**, read the **Map layers** group, and close Settings. Open Settings again, clear **Wind**, close it, and look at the chart. Repeat for **Current**, then for **Waves**.
   **Expected:** **Map layers** lists **Wind**, **Current** and **Waves** check boxes, all on at first run, with the **Weather grid legend** under them: `Wind barbs, knots · colour follows the scale` with a colour scale and knot ticks, `Current chevrons, knots` tiers, `Wave arrows, height` tiers, the line `Wind, current and waves: <model>.` and `Weather grid source: <model>.`; the old Weather overlay select and Weather glyphs check box are gone. On the chart the wind barbs, current chevrons and wave arrows sit on the grid with about 80 px spacing, thinned where they are close, capped at 20 per axis, and clear of the mark symbols; each layer goes when its box is cleared. ✅ / ❌ / ⚠️
4. **The footer shows the weather facts.**
   **Action:** Wait for the conditions report to load and read the footer left of the version button.
   **Expected:** the line reads `Wind model: <source> · Last update: <date time or Not available> · Retrieved: <date time>`; if the conditions request fails, no facts line shows. ✅ / ❌ / ⚠️
5. **A saved plan locks the model picker to its own weather.**
   **Action:** Run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan. Open **Plan Results**, open `san-juan-1025-plan — a sail change at a mark`, read the top bar **Model** picker, hover it, and read the footer facts. Close the plan and read the picker again.
   **Expected:** while the saved plan is open the picker shows the plan's own model and is disabled; its title reads `This saved plan keeps its own weather model; close the plan to change it`; the footer facts come from the plan's stored source, or read `Weather source not recorded` when the plan has no source; closing the plan returns the picker to the crew's choice and enables it. ✅ / ❌ / ⚠️
6. **Rounded marks show a rounding arc on the side colour.**
   **Action:** Plan the course again if no plan is on the chart (`san-juan-offshore`, `J/120 - Generic`, Start 7 November 2026 10:00, **Plan the route**), close the drawer, and zoom in on a rounded mark that names a side. Toggle the alternate depth plan and look at the same marks.
   **Expected:** each rounded mark with a side shows a small arc in the side colour on the correct side: red for port, green for starboard; the arc is at least about 16 px across; where the track's real rounding is larger, the track near the mark carries the colour; a start, finish, log or no-side mark draws no arc; the mark symbol stays above the track; the baseline and the alternate plan both show the arc; no schedule value, export or print changes. ✅ / ❌ / ⚠️
7. **Clear returns the chart to the view before the search.**
   **Action:** With the course and plan on screen, type a place in the top bar's **Location search** and pick a result so the chart flies there. Press the clear control that reads `× <the place>`. Then reload the page with no course (a fresh leg), and answer **Allow** to the browser's position request only after you upload a course with **Upload GPX**, then **Marks for course**.
   **Expected:** the place ring and pill go, and the chart flies back to the view it had before the search, so the course's marks fill the chart again; the late position answer does not move the chart off the course. ✅ / ❌ / ⚠️

Covered by `apps/web/src/TopBar.test.tsx`, `apps/web/src/FooterBar.test.tsx`, `apps/web/src/weatherGrid.test.tsx`, `apps/web/src/roundingArcs.test.ts` and `apps/web/src/CrewLocation.test.tsx`.

## SCRUM-1500 — Plan Results rows, legend and saved plans

**Goal:** Show that the Plan Results schedule has one row per point, one legend and one warning style, the saved plans row and save checks, and the inline model note on an older saved plan.

**System setup:** `san-juan-1025-plan — a sail change at a mark`. Start stack: `./dev down -v; ./dev up --recorded; ./dev version` (or `./dev up --recorded` when the recorded stack is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load san-juan-1025-plan` runs in step 1 and posts the course and the saved plan; a later step loads `san-juan-offshore`.

**Initial app state:** open the run page on 5173 at 1440 × 900, press **Plan Results** in the top bar, and under **Saved plans** open `san-juan-1025-plan — a sail change at a mark`.

1. **The schedule has one row per point.**
   **Action:** Run `./dev data load san-juan-1025-plan`; the load posts the course and the saved plan. Read the schedule table's header and its first column, then scroll it sideways and up and down.
   **Expected:** the first column is **Point**; there is one row per point in course order: each leg's start waypoint (`WP01` with `M01 · Start` under it), the waypoints inside the leg (`WPnn` with `Tack`, `Gybe` or `Waypoint`), one `sc1`, `sc2` row per sail change with `Sail change to <sail>`, and the finish mark (`M0n · Finish`); the column **Tack (to next point)** names the leg from that point to the next; **State**, **Tack (to next point)**, the nm and the leg time sit only on the row where the leg starts; **Sail**, **TWS**, **TWA**, **SOG**, **SOW**, **CUR** and **ETA** show the plan's own value at that point and a dash where the plan read none; the header stays in view while the rows scroll and the Point column stays in view sideways. ✅ / ❌ / ⚠️
2. **One legend, one warning style and the agreed bar.**
   **Action:** Read the panel around the schedule: open the **Legend** fold, read the leg warning and the warning block above the table, open **Show inputs**, and read the bottom bar.
   **Expected:** the panel has one expandable **Legend** that lists marks, waypoints and sail changes with `Tacks n · Gybes n` and the track states; no separate manoeuvre card and no leg legend button in the Point header; a leg warning folds behind `Leg n warning` and opens on a press; the warning preview above the table is clamped to one line with **More**; the usage sentence `This plan is based on user entered data that has not been validated and should not be used for navigation.` sits under the plan's basis in **Show inputs**; the action group reads Download ▾, Print plan… ▾, **Save**, **Close** in that order; **Close** closes the panel; **Save** saves the plan on screen. ✅ / ❌ / ⚠️
3. **Saved plans: one save and the delete question in its own row.**
   **Action:** With a fresh plan on screen, press **Save this plan** twice, read the button, type a new name in the name field, and read the button again. Under **Saved plans** press **Delete** on one plan, read the row, press **Cancel**, then press **Delete** again and press **Delete it**.
   **Expected:** the second press makes no second plan in the list; the button is disabled with the title `This plan is already saved` until the name changes or a new plan replaces it; the delete question `Delete this plan? It cannot be brought back.` with **Delete it** and **Cancel** sits in its own row below the plan's name and details, with the plan text on its own full-width line; **Cancel** leaves the plan in place; **Delete it** removes it. ✅ / ❌ / ⚠️
4. **An older saved plan shows the model note inline.**
   **Action:** Open `san-juan-1025-plan — a sail change at a mark` and read the top of the Plan Results panel. Plan a fresh route and read the top of the panel again.
   **Expected:** the opened older plan shows one inline amber note above the schedule: `This plan was made with planning model version 1; the current model is version 4. Changed since then: ... Plan the route again to use the current model.`; no modal blocks the plan; the note is gone when a fresh plan replaces it; a current saved plan shows no note. ✅ / ❌ / ⚠️
5. **A saved plan hides the live weather lines.**
   **Action:** With the saved plan open, read the time bar under the chart and the footer. Plan a fresh route and read them again.
   **Expected:** with the saved plan open the time bar shows only the slider, clock, leg and sail, with no wind, current, waves and ground-speed line and no note line, and the footer reads one plain line `Plan start HH:MM TZ · <day> <date>` instead of the forecast steps and shown-hour line; with a fresh plan the lines and the forecast steps come back. ✅ / ❌ / ⚠️
6. **The Replan bar sits in its own row and moves the readout below it.**
   **Action:** Drag a plan waypoint (`WPnn` circle, not an `Mnn` mark) a short distance so the Replan bar shows. Read the bar and the Conditions readout, then repeat at 1024 px and 768 px wide.
   **Expected:** the bar reads `1 waypoint edit is pending until you press Replan.` with **Replan** enabled; it sits in its own row below the top bar; the Conditions readout moves below the bar and the two do not overlap; both stay inside the window and reachable with Plan Results open at 1440 × 900, 1024 px and 768 px. ✅ / ❌ / ⚠️
7. **A beat leg tacks inside the polar edge.**
   **Action:** Run `./dev data load san-juan-offshore`; the load prints the GPX path. Plan the course (**Upload GPX** → **Marks for course**, `J/120 - Generic`, Start 7 November 2026 10:00, **Plan the route**), open **Plan Results**, and read leg 2 on the chart and its `Tacks` count.
   **Expected:** leg 2 is a beat; the track tacks inside the polar's 52° upwind edge and no leg sails a heading inside the edge straight into the wind; the tack waypoints on leg 2 sit on the track and their count matches `Tacks n · Gybes 0`; no leg is a straight chord mark to mark. ✅ / ❌ / ⚠️

Covered by `apps/web/src/scheduleRows.test.ts`, `apps/web/src/Schedule.test.tsx`, `apps/web/src/RunDrawer.test.tsx`, `apps/web/src/SavedPlans.test.tsx` and `apps/api/tests/test_routing.py`.

## SCRUM-1135 — a mark placed on land is a blocking finding

**Goal:** Show that a course mark on land shows one blocking finding at the mark, and a course whose marks are all in water shows none.

**System setup:** `Imported from small-clean-course.gpx`. Start stack: `./dev down -v; ./dev reset; ./dev version` (or `./dev up` when the checkout is current). Expected: versions match (`./dev version` agrees with the page footer and the checkout); a mismatch is a stop test and goes to triage.

**Data for load:** `./dev data load small-clean-course` runs in step 1 and prints the GPX path to choose in the page.

**Initial app state:** open the run page on 5173 and open **Plan Setup**. Press **Save the race** in the **Race** card, choose `J/120 - Generic` in **Boat and polar**, and set the start in **Start** to a time today that has wind. The chart holds no course yet; step 1 loads and imports it.

1. **Water marks show no mark-on-land row.**
   **Action:** Run `./dev data load small-clean-course`, press **Upload GPX**, then **Marks for course**, choose the path the load printed (answer **Replace them** if asked), close **Plan Setup** with **Done**, and press **Check** in the Route check panel.
   **Expected:** the panel reads `No blocking findings` and no row has code `mark_on_land`.
2. **A mark moved onto land is named.**
   **Action:** Drag one mark on the chart to the middle of a nearby island, then press **Check again** in the Route check panel.
   **Expected:** the panel shows one blocking finding at that mark whose object is the mark id (`Mnn`), code `mark_on_land` and message `<mark id> is on land.`; **Why** names the mark and the GLOBE v1.0 1 km land grid, and the summary line counts it (`1 blocking finding`).

Covered by `apps/api/tests/test_constraints.py` and `apps/api/tests/test_validation_api.py`.
