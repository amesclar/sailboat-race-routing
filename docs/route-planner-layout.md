# The route planning modal: two reviews answered (SCRUM-856, SCRUM-882)

**Status:** built in SCRUM-892, and note 9's removals are built in SCRUM-891. The current picture is
the collapsible single column agreed on 22 December 2026 (SCRUM-1256) and refined on 24 December
2026 (SCRUM-1357): the [mockup](route-planner-mockup.svg) shows it at desktop and narrow width, in
the app's dark tokens, with each part tagged agreed or needs agreement, and the [interactive
mock-up](route-planner-mockup.html) lets the owner press through the states and folds. The class search of note 13
and **Find at ORC** are gone (SCRUM-1213); the one-field boat selector is SCRUM-1311, the Race
section and its summary are SCRUM-1218, and the race and leg list is SCRUM-1257.

**What was read:** the four screenshots attached to SCRUM-856 (08 December 2026) — the course list,
the boat, the conditions and the polar — the annotated screenshot read on 09 December 2026 — the
wireframe of the first review with six notes on it — and the modal as `develop` renders it. The first
version of this page did not read the screenshots, and it answered the wrong questions.

## The first review: the fourteen notes (SCRUM-856)

| # | The note | What it asks for | What I suggest | Size |
| --- | --- | --- | --- | --- |
| 1 | *Change text — we'll defer SI/NOR parsing* | The introduction promises SI/NOR parsing | "Import the course as a GPX file, or click the chart to place marks. The file is read in this browser and is never uploaded." Nothing about the SI/NOR pane. | copy |
| 2 | *Import GPX file for course constraints* | The introduction should say what the file gives | Add "The marks take their course constraint and comments from the file when it has them." | copy |
| 3 | *Available courses: make this a scrollable list with delete next to each row and row selectable* | A list that scrolls, a row that selects, a delete per row | A capped-height list with its own scrollbar; the whole row is the select control (radio behaviour), the selected row shows a check, Delete sits at the row's right and asks once. Selecting a row fits the chart to it (SCRUM-861). | small |
| 4 | *Remove this* (the **Course** panel) | The panel under the list | Remove it. It repeats what the chart shows and holds **Add mark**. The count and the length move to the list's header line, the hint "click the water to add a mark" becomes one line under the list. Tests that press **Add mark** go with it. | small |
| 5 | *Move this button below Available courses list* | **Start from the sample course** | It moves under the list, beside **Upload GPX**, then **Marks for course**. | small |
| 6 | *Not sure what this means or how it's used* (the "With the marks on screen" choice) | The import's conflict choice is unclear | Remove the always-visible choice. Importing replaces the marks, and when marks exist the import asks once: "Replace the 4 marks on the chart?" — so the answer is asked at the moment it matters. | small |
| 7 | *Selection list with type-ahead selection* | The boat select | A filter input above the existing option list; typing narrows it, arrows move, Enter picks. No new endpoint. | small |
| 8 | *Remove this section — SI/NOR import not supported at this time* | The SI/NOR pane | Remove the pane from the modal and keep its module and tests for the ticket that returns it. The copy in note 1 moves with it. | small |
| 9 | *Remove these fields — system should gather wind, current, wave data for start time and updated as boat proceeds along the path* | No manual wind and current boxes | Remove the four boxes and **Fetch wind and current**. The plan reads the forecast at the start and at every point along the route, at the time the boat is there — which the evaluator already does; what goes is the hand-entry. Keep the model choice and the provenance line, and say in one line: "Wind, current and waves are read at the start and at each point along the route." | medium |
| 10 | *Move this closer to boat info/selector* | The sail-change margin | It moves into the boat card, under the polar, with its one-line explanation. | small |
| 11 | *Not sure what this means* (the "Route the leg between its marks…" checkbox) | The checkbox is unclear | Removed (SCRUM-1465): the plan always routes over the water; there is no checkbox. A straight-line fallback shows only when the router cannot route, with a leg warning. | copy |
| 12 | *This should be closer to the boat section* (the polar) | The polar stands apart | It becomes one row inside the boat card: the polar's label and source, then two buttons. | small |
| 13 | *How to shrink the section; buttons for "Import polar graphic or table" and "Polar from Internet search"* | A small polar block with two entries | **Import a table** (CSV or Excel, as today) and **Search by class** (a shipped table of class polars, J/120 first). The second needs a source and a licence before it can ship. | medium |
| 14 | *If we allowed import graphic — how to translate it to what the planner needs* | Could a picture of a polar be read | Not honestly. A picture has no machine-readable axes, units or grid; anything read from it is an estimate typed by eye. So: a table now, a class search next, and a graphic import as its own ticket whose output is labelled "estimate from a picture", never "measured". | none yet |

## The second review: six notes (SCRUM-882)

The screenshot of 09 December 2026 is the wireframe of the first review, marked up. Each note is
answered in the wireframe, and the notes below give the reasons.

| # | The note | What it asks for | What I suggest | Size |
| --- | --- | --- | --- | --- |
| 15 | *Where did this come from — I'd say leave it off* (the leg label "Day one · Round the County 2026" at the top right) | The heading carries no leg name | Remove it. The heading is "Route planning" alone. A reader who opened the modal from the leg already knows the leg, and the label names a shared date that stops being true when the start changes below. | copy |
| 16 | *Change label -> Start from this course* | A clearer name for the button | The button read **Start from this course**; it is gone in SCRUM-975, because the ticked row is the choice. | copy |
| 17 | *Mark count and distance not needed — shown in list* (the hint under the buttons) | The hint repeats what the list says | The hint is one line: "Click the water to add a mark." Every row carries its count and its length — "20 marks · 24.6 nm" — where a reader compares one course with another. | copy |
| 18 | *Move these buttons above to align with field — there are three options; pick a boat, upload your data, search by class* | One row of three ways to give a boat | The boat field, **Import a table** and **Search by class** stand on one row. The field is the first option, not a separate idea. The hint under the row names the three: "Pick a boat above, import your own table, or search a class." | small |
| 19 | *Move this button to align with check boxes — the button is grey until all boxes are checked* | The plan button belongs to the readiness line | **Plan the leg** moves into the bar at the row's right, level with the three ticks. It is disabled, and grey, until the three are set. One line says so: "Grey until all three ticks are set." | small |
| 20 | (the **Start** card, from notes 9 and 19 together) | The card keeps only what a person types | The card holds the start date, the start time and the model line. It no longer holds the plan button. | copy |

## The layout that follows

One column, four parts, in the order the notes put them:

1. **Available courses** — the heading, then the scrolling list: each row names the course with its
   marks and its length ("20 marks · 24.6 nm"), selects on a click, and deletes at its right. Under
   the list, **Upload GPX**, then **Marks for course**, then one line: "Click the water to add a mark." No **Course**
   panel, no **Add mark**, no leg label in the heading, and no **Start from this course**: the row is
   the choice and the button only repeated it (SCRUM-975).
2. **Boat and polar** — one row of three: the boat field with its type-ahead, **Import a table**,
   **Search by class**. **Add boat**, **Edit boat** and **Delete boat** sit at the card's title, and
   Add boat stays after a save (SCRUM-966). Under the row, the polar's label and source as one strip,
   then which other boats read the same hull's table; then the line about the curve; then the
   sail-change margin. The three ways to give a boat read as one choice, not as a field plus a
   detached toolbar.
3. **Start** — start date, start time, and one line saying wind, current and waves are read at the
   start and at each point along the route. No wind or current boxes, and no plan button.
4. **The bar** — the three readiness ticks, **Plan the route** at the row's right and absent until
   the three are set (SCRUM-937), and the depth notice under them.

A boat whose type holds no polar table cannot be planned (SCRUM-1092): the bar names the type and
both ways out, **Plan the route** stays absent, and the schedule card says the same sentence under
"No plan yet", so an empty card is never a blank page beside a chart. The API refuses the same boat
with the type's name, so a plan cannot reach the chart by another route.

The wireframe is [the mockup](route-planner-mockup.svg). The earlier wireframe, which the marked-up
screenshot was taken on, is at commit `9f31a36` in this file's history. The proposal is committed
with this change, so the page and the picture that answers SCRUM-882 stay together.

## What the race-first layout changes (SCRUM-1220)

The owner read the planning modal on 2026-12-18 during the 0.2.5 round (SCRUM-1088) and asked for
the race information first: the race and its leg are a prerequisite, because a fresh store has no
**Available courses** list until a race is saved. The mockup now draws a **Race** section above
**Available courses**, and the work is split into two phases. The four-part order above stays as the
record of SCRUM-856 and SCRUM-882; this section gives the current order.

1. **Race** — the first section. With no race it is open: Race name, Date, Leg and the race press
   (its label follows SCRUM-1118). With a race it is one compact summary row,
   `<race name> · <date> · <leg name>`, with **Change** to expand the form again. Start date and
   Start time stay in the **Start** card; the Race Date is the event date. SCRUM-1218 builds this.
2. **Available courses** — the scrolling list, its rows and **Upload GPX**, then **Marks for course**, as above.
3. **Boat and polar** — as above.
4. **Start** — start date, start time and the model line, as above.
5. **The bar** — the three ticks, **Plan the route** and the depth notice, as above.

**SCRUM-1257** carries the selectable race and leg list: when more than one race or leg exists,
the Race section lists them as selectable rows with a summary, like **Available courses**, and
choosing one loads that leg's courses, saved plans and conditions. Unsaved marks are protected by a
question, and edit or delete of a race is out of scope.

## What SCRUM-1256 designs (22 December 2026)

The owner agreed on 2026-12-20 that the one column of cards becomes one column of collapsible
sections (finding 4 of the Plan Setup screen review). The mockup is redrawn for the desktop modal
and a narrow tablet modal, and this is the picture the Plan Setup build tickets follow.

**The column.** Four sections, in order, folded to a summary row of the chosen value:

| Section | Summary row | Shows or changes against docs/data-model.md |
| --- | --- | --- |
| Race | `<race name> · <date> · <leg name>` | The race and its leg (name, date, leg name); Save the race posts them. With no race the section is open with the form. SCRUM-1218 builds the section and summary; SCRUM-1257 adds the race and leg list. |
| Available courses | `<course> · <marks> · <length>`, or `<n> available courses` when folded with no row chosen | The leg's stored courses (select, delete) and **Upload GPX**. A race with no stored courses shows the label and **Upload GPX** only; with stored courses the button shows only while the section is open. The list is capped at about 4 rows (15 rem) and scrolls. |
| Boat and polar | `<boat> · <boat type> · <polar source>`, or `No boat chosen` | The boat and its boat type, the polar tables (name, source, confidence), their boats and the links between them; four folds inside: **Boats**, **Boat types**, **Polars** and **Boat links**. The boat forms, Add type, Upload polar (which names the boat type that receives the table), Show polar chart, the sail-change margin (`change_margin`), Download a sample and the upload form. |
| Start | `<date> <time> · <model>` | `starts_at` and the forecast `model`; the Tide and waves preview (a reading, not an input). There is no Route along the water toggle (SCRUM-1465). |

**Folding.** Each folded section is one summary row of the chosen value; a click on the row expands
it, the folded row carries **Change** to open it, and the open section's header carries **Close** to
fold it back (the pattern SCRUM-1218 sets for Race). More than one section may be open. On arrival the first piece the pinned bar names is open:
Race when there is no race; then Available courses when there is no course; then Boat and polar
when there is no boat or polar set; then Start when there is no start time. The rest are folded.
Pressing a missing tick in the pinned bar opens its section. An open form keeps its section open
while the crew works in it. Opening a folded section scrolls it to the top of the modal's scroll
body, so its header and first fields show, and moves the focus to its first enterable field (Start:
the Start date field). Close puts the focus back on the folded row's **Change** button. The section
open on arrival, and the modal as it opens, do no scroll and no focus move beyond the modal's own
focus on its heading (SCRUM-1512).

**Conditions sit inside Start.** The forecast model and its detail line, the start date and time,
the model line and the Tide and waves preview are in Start; the Route along the water toggle is removed (SCRUM-1465),
not in a fifth section. The Start summary row already names the model, and the tide and waves
preview is the reading at the start hour. The depth notice stays in the scroll directly above the
pinned bar (SCRUM-911), outside the folds.

**Controls.** Gone from the mockup: Start from this course (SCRUM-975), the grey Plan the leg
(SCRUM-937; the app has Plan the route, absent until the three inputs are set), and Search by class
and Find at ORC (SCRUM-1213). Shown as the app has them today: the forecast model, Tide and waves,
the depth notice with its Record water depth for this course button, Add a
type with its sentence, the boat forms (Add boat, Edit boat, Delete boat), the Show polar chart
toggle, the Download a sample link and the Upload polar trigger. The boat row has one type-ahead
field (SCRUM-1311), not a filter plus a pulldown; Upload polar is the trigger label (owner decision,
24 December 2026, SCRUM-1357: Upload matches Download and replaces the SCRUM-1309 label Import
polar; Upload GPX replaces Import a GPX course) and the form's own button reads Save polar in the
mockup so the two do not share a name.

**Polar import labels and preview legend** (owner decision, 2026-12-21). The form fields read
**True wind speed row** (was Wind speed row) and **True wind angle column** (was Angle column), and
the intro sentence and legend use the same words. The legend sits beside **Preview**, in parentheses
after the word, not at the far right of the pane header; its text is ink rather than muted and its
two swatches are stronger. The app change is not in this design ticket: it belongs to the
implementation ticket opened after the owner agrees this design, with the field labels, preview
legend, hint above the fields, tests and the SCRUM-1223 update in `docs/manual-checks.md`.

**Narrow and tablet.** The same column and summary rows in the narrow modal: the fold strip wraps
to two rows, the boat field and Upload polar wrap, the upload form's fields stack, the preview
table scrolls sideways, the ticks wrap and the plan button keeps its width (SCRUM-1094). No
horizontal overflow.

**Not in this modal.** Plan Results becomes its own surface with its own mockup (SCRUM-1312); the
Plan Setup design does not move the schedule, the exports, the saved plans or Print. The second
README picture retake follows the build (SCRUM-1313).

## What SCRUM-1357 draws (24 December 2026)

The SCRUM-1256 design was reviewed with the owner on 24 December 2026 and agreed. SCRUM-1256 is
Done; the review of the picture continues on SCRUM-1357. The [mockup](route-planner-mockup.svg) is
redrawn in the app's own dark tokens (`apps/web/src/index.css`) at the desktop 56 rem width and the
narrow 520 px width, and every part carries a tag: **agreed** (settled in the SCRUM-1256 review) or
**needs agreement** (drawn for the first time or held for this picture). No page code changes.

**Agreed in the review:**

- **Available courses.** No race gives no section. A race with no stored courses shows the label
  and **Upload GPX** only, with no table; the button shows only while the section is open and
  empty. With stored courses the folded row has two states: unselected reads `<n> available
  courses` (the count of stored courses for the leg) and selected reads the chosen course line.
  **Change** opens the full list: the existing capped, scrolling list (about 4 rows, 15 rem) with
  a whole-row select and **Delete** per row. A click on the folded row expands it.
- **Boat and polar** folds to one summary row (`<boat> · <boat type> · <polar source>`, or
  `No boat chosen`). Inside are four folds — **Boats**, **Boat types**, **Polars**, **Boat links** —
  with Boats open on arrival. Add boat, Edit boat and Delete boat sit at the right of the Boat
  field title on one line. **Boat types** carries **Add type** in the fold, opening the same Add
  a type form.
- **Polars** carries **Add polar** in the fold; **View chart**, **View table** and **Delete** are
  row actions, not fold actions. The add form names the boat type that receives the table: a
  polar belongs to the boat type, and a boat reads the polar of its type.
- **Boat links** is the read-only view of the chain boat → boat type → polar.
- **Upload labels** (owner decision): **Upload GPX** and **Upload polar**, consistent with
  Download. The browser-read note is an implementation detail, not user copy. This supersedes the
  SCRUM-1309 label Import polar. On 25 December 2026 the owner renamed the Polars fold button to
  **Add polar**; **Upload GPX** stays.
- **Deleting.** A boat type can be deleted only when no boat uses it; the message names the boat
  or boats. A polar can be deleted only when no saved plan pins it and no boat type uses it as its
  table; the message names the plan or type. A type may have no polar, so deleting the last unused
  polar is allowed. A shipped class type or polar is refused. The API work is separate and does
  not block the core Boat and polar work: SCRUM-1358 (boat type delete) and SCRUM-1356 (polar
  delete), each in a later iteration, each with its UX ticket opened when the API is done.
- **Start** keeps the conditions inside it; there is no fifth section.

**Owner comments on the picture (24 December 2026) and what follows:**

- The owner asked for a low-cost working page in place of the static picture, to exercise the flow.
  The [interactive mock-up](route-planner-mockup.html) now answers that: one HTML page in the app's
  dark tokens, no build step and no dependency, with numbered sections (1 states, 2 landing page,
  3 the modal, 4.1–4.14 notes) and five presets: A no race, B race with no stored courses, C course
  and boat chosen, D boat of a type with no polar, E narrow 520 px. The modal folds, selects, adds,
  deletes, reads a real CSV file and draws the polar chart. Section numbers are now used for every
  review note. The SVG stays as the one-page static picture.
- **Landing page picture** (owner request, 25 December 2026): section 2 of the page shows the run
  page as the app opens it, in the 80% case where every section has data: a race with a stored
  course, a boat with its polar table and a start time. It draws the five blocks as the app has
  them today and numbers them: the top bar (title, place search, Overlay, Model, Chart, Depth and
  Seamarks, Plan Setup, Plan Results, Feedback, Settings), the chart with the wind layer and the
  course, the conditions readout (Wind, Current, Waves, Tide with source and age), the forecast
  footer (Now, +2h … +10h, shown hour, build), and the **Plan Setup** button that opens the modal
  (a jump link to section 3). No new design: the modal is closed at landing. With missing data the
  page looks the same; the modal opens on the first section that needs a value.
- **One fold open at a time** — agreed by the owner on 25 December 2026: the four fold buttons
  (Boats, Boat types, Polars, Boat links) open one fold at a time; Add, Edit and Delete forms open
  and close inside the fold.
- **Add type** now draws its form fields: Name, LOA, Beam, Draft, a **Boat polar** picker of the
  existing polars (with a prompt to assign or create a polar), **Create a polar** and **Add the
  type**. If no polar is assigned, Save warns. The units of LOA, Beam and Draft follow the
  settings value (m or ft).
- **Add boat** now draws two fieldsets: **Dimensions** (Type, Name, LOA, Beam, Draft,
  **Boat/Sail age correction** and Sail inventory) and **Crew performance**. The owner's feedback
  of 25 December 2026 (`scrum-1357-feedback.md`) sets crew performance to two fields: **Sail
  change duration** (s, default 90) and **Tack/gybe duration** (s, default 15), agreed.
- **Boat form field set** (owner decision, 25 December 2026): the boat form keeps LOA, Beam and
  Draft and adds **Boat/Sail age correction** (number, default 1, hint "Adjustment factor for
  boat/sail age >1 is better than polar performance"); **Crew performance** holds **Sail change
  duration, s** (default 90) and **Tack/gybe duration, s** (default 15); Type (note 4.16) and
  Sail inventory stay. The sail-change margin stays its own control outside the boat form
  (SCRUM-1028). This is the form SCRUM-1365 builds on SCRUM-1206's API, in place of the SCRUM-1206
  form (no dimensions, margin in the form, label "Boat and sail age adjustment").
- **Add polar**: the fold button opens the file picker; after a file is chosen a line reads
  `<boat type> receives polar <filename>`. The fields are Name (starts "Boat polar"), Source
  (blank shows NA), Table confidence level, TWS row (starts at 0) and TWA column (starts at 0);
  the sample button reads **Sample J/120 polar**.
- **Polar chart timing** (owner, 25 December 2026): the chart is not drawn when the CSV is read.
  A **View chart** button draws it, and the preview table is limited to the top 10 lines.
- **Other feedback of 25 December 2026** (all built in the page): the no-race message reads "Race
  is needed to plan the course. Please save the race."; a race with no saved courses reads "No
  courses saved for <race name>. Please upload a course GPX file or create a course using the
  map." with no Close button; polar rows read `<name> - <confidence> - <source>` with NA when the
  source is blank, and tabular data can be viewed and edited through **View table**; a click on a
  Boat links row opens the Boats fold with that boat selected and the boat type selector visible
  (settled on 26 December 2026, with no separate Edit on the row); a boat of a type with no polar
  shows "Boat needs polar to plan course. Please assign a polar."; narrow 520 px is agreed, with
  the known limit that phone access is not currently supported.
- **Owner feedback of 25 December 2026, second round (notes 4.15 and 4.16):** the chain is boat →
  boat type → polar, so "change the boat's polar" means change the boat's type. In the Add boat and
  Edit boat forms the field **Class** is now **Type**, with the line "Polars are assigned through
  boat type. Please change boat type to change polar."; the app's boat card changes with the Plan
  Setup build.
- **Settled on 26 December 2026 (note 4.15):** Boat links is a read-only reference view. Its header
  reads "This information is for reference only. Boat/Polar changes are done in the Boat screen by
  assigning a different Boat type." A click on a row opens the Boats fold with that boat selected
  and the boat type selector visible. The proposed per-row **Edit polar** and **Add polar** links
  are dropped.

## What SCRUM-892 built

The modal is one column. **Available courses** first: a scrolling list whose whole row selects and
whose rows carry their marks and length and **Upload GPX**, then **Marks for course** under it, and one line about
clicking the water. **Start from this course** left in SCRUM-975: the ticked row is the choice. Then **Boat and polar**: the boat field with its
filter and **Import a table** and **Search by class** on one row, the polar's label and source as a
strip, the line about the curve, and the sail-change margin. Then **Start**: the date, the time and
the model line, and — until SCRUM-891 — the four wind and current boxes. Then the bar: the three
ticks, **Plan the leg** at the row's right and grey until they are set, and the depth notice under
them.

Gone: the **Course** panel and its **Add mark**, the SI/NOR pane, the import's always-visible
conflict choice (the import now asks once, when marks are drawn), and the leg label in the heading.
The modal's own course edit is a GPX file; a mark is added and changed on the chart. **Search by
class** is on the row and disabled, because no class table ships yet.

## What SCRUM-917 changed

The depth notice keeps its sentence and its place, and its button is now **Record water depth for
this course**. Under the sentence it shows the box it will record and one time line, "About 1 to 3
minutes. You can close this page; the recording continues." After the press a status line names the
job's stage — asking NOAA, then building the grid — and the notice is replaced by one sentence naming
the source and the day, with the deployment limit under it. A failure keeps the notice and says why
in one sentence.

## What SCRUM-891 built

The **Start** card holds the forecast model, the start date, the start time, the line that names what
the plan reads, and the line that says what the start hour holds. It holds no wind or current number
and no fetch button: the API reads the series itself, at the start and along the route, so the
screen and the files walk the hours one source answered (owner's answer, 9 December 2026: no
override, in any form). The page still asks the conditions endpoint for one reading, to show the
start hour, the tide and the waves; that reading is a preview, not an input.

The plan body carries `starts_at`, `model` when one was chosen, `change_margin` and `route`. It no
longer carries `conditions`, `conditions_source` or `conditions_series`. `change_margin` stays
because the sail-change margin stays a control in the boat card (owner, 10 December 2026).

## What SCRUM-911 pins

The bar is no longer the last part of the column: it is pinned between the scrolling body and the
footer, so the three ticks and **Plan the leg** stay on screen however long the panels grow. The body
is the only part that scrolls. The depth notice stays in the scroll, directly above the bar, because
it is about the course on the chart and not about the press. The hint under the course buttons reads
"Click the water to add a mark." — the mark popover already says how a mark is edited.

## What SCRUM-937 changes

**Plan the route** is the one control, and it is absent rather than grey until the modal holds a
course of two marks or more, a boat with a polar set and a start time (owner decision on SCRUM-913).
Each missing piece is named in the bar, in the words of the panel it is chosen in. The press runs the
route check first and its findings stay on the chart beside the marks they name; since SCRUM-1284
they do not stop the plan, so the plan request follows and a leg the water blocks comes back as a
gap (SCRUM-1105). The drawer's **Check the route** stays as the re-check of a plan that already
exists; it is not a second way to plan.

## What SCRUM-955 restored

The owner read the modal on 2026-12-10 and asked for the mockup's layout again, with the app's own
colours (SCRUM-942, SCRUM-955). The screen follows the mockup's three cards and one bar:

- The introduction line above the courses is gone. The privacy sentence it carried — a GPX file is
  read in this browser and is never uploaded — is now the line under the course buttons, beside
  "Click the water to add a mark."
- **Boat and polar** is one card. The boat field (its filter and its list) sits in one block, with
  **Import a table** beside it. The polar's label and source, the **i**, **Show polar chart** (the
  curve is drawn only on that press, SCRUM-964) and the speed form
  are inside the card, under the sail-change margin. There is no second card.
- The table belongs to the hull, not the boat (SCRUM-973): two boats of one J/120 read the same
  numbers, and each keeps its own sails. A boat whose own table differs from its hull's becomes its
  own hull, named `<Type> (boat name)`, so the boat list stays the place the two are told apart.
- The margin's sentence sits beside the box rather than under it.
- The colours and the type stay as the app has them; the light palette of the wireframe is not built.
- The bar keeps SCRUM-937's one **Plan the route**, absent until the three are set, rather than the
  mockup's grey **Plan the leg**.

## What this costs, and what to decide

- **Note 9 is not a layout change.** The request body loses four fields and the API's conditions
  contract changes with it. Two things follow: the manual path goes, so a plan can no longer be made
  from posted weather numbers, and the tests that set those numbers change. Decide whether the boxes
  return as an override inside the model choice ("Hand-entered") or stay gone.
- **Note 13 needs a source.** A class search needs a table of class polars with a licence we can
  ship. Without one, the button opens a paste field. Decide before the implementation ticket.
- **Note 14 is the honest limit.** A polar picture gives an estimate, not a measurement. If a picture
  import ships, its confidence must say "estimate", like the generic seed does.
- **Note 8 keeps the code.** The SI/NOR module and its tests stay; only the render goes. The ticket
  that returns the feature brings back the pane without a rewrite.
- **Note 19 moves markup, not logic.** The button already waits for a chosen course, a boat with a
  polar and a start time (SCRUM-878, SCRUM-861). The change is where it sits and that its disabled
  state reads as grey rather than as a live button. Keep one source for "all three are set": the
  ticks and the button read the same value.
- **Note 18 does not shorten the polar row.** With the two buttons moved up, the strip below holds
  the label and the source only; the buttons keep their own words, because "Import a table" beside a
  boat field could be read as importing a boat.
