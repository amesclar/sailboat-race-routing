# The route planning modal: the four review notes answered (SCRUM-856)

**Status:** proposal. The ticket asks for suggestions and a mockup; the code change is a separate
ticket. Nothing here describes behaviour that exists unless it says so.

**What was read:** the four screenshots attached to SCRUM-856 (08 December 2026) — the course list,
the boat, the conditions and the polar — and the modal as `develop` renders it. The first version of
this page did not read the screenshots, and it answered the wrong questions.

## The notes, one by one

| # | The note | What it asks for | What I suggest | Size |
| --- | --- | --- | --- | --- |
| 1 | *Change text — we'll defer SI/NOR parsing* | The introduction promises SI/NOR parsing | "Import the course as a GPX file, or click the chart to place marks. The file is read in this browser and is never uploaded." Nothing about the SI/NOR pane. | copy |
| 2 | *Import GPX file for course constraints* | The introduction should say what the file gives | Add "The marks take their course constraint and comments from the file when it has them." | copy |
| 3 | *Available courses: make this a scrollable list with delete next to each row and row selectable* | A list that scrolls, a row that selects, a delete per row | A capped-height list with its own scrollbar; the whole row is the select control (radio behaviour), the selected row shows a check, Delete sits at the row's right and asks once. Selecting a row fits the chart to it (SCRUM-861). | small |
| 4 | *Remove this* (the **Course** panel) | The panel under the list | Remove it. It repeats what the chart shows and holds **Add mark**. The count and the length move to the list's header line, the hint "click the water to add a mark" becomes one line under the list. Tests that press **Add mark** go with it. | small |
| 5 | *Move this button below Available courses list* | **Start from the sample course** | It moves under the list, beside **Import a GPX course**. | small |
| 6 | *Not sure what this means or how it's used* (the "With the marks on screen" choice) | The import's conflict choice is unclear | Remove the always-visible choice. Importing replaces the marks, and when marks exist the import asks once: "Replace the 4 marks on the chart?" — so the answer is asked at the moment it matters. | small |
| 7 | *Selection list with type-ahead selection* | The boat select | A filter input above the existing option list; typing narrows it, arrows move, Enter picks. No new endpoint. | small |
| 8 | *Remove this section — SI/NOR import not supported at this time* | The SI/NOR pane | Remove the pane from the modal and keep its module and tests for the ticket that returns it. The copy in note 1 moves with it. | small |
| 9 | *Remove these fields — system should gather wind, current, wave data for start time and updated as boat proceeds along the path* | No manual wind and current boxes | Remove the four boxes and **Fetch wind and current**. The plan reads the forecast at the start and at every point along the route, at the time the boat is there — which the evaluator already does; what goes is the hand-entry. Keep the model choice and the provenance line, and say in one line: "Wind, current and waves are read at the start and at each point along the route." | medium |
| 10 | *Move this closer to boat info/selector* | The sail-change margin | It moves into the boat card, under the polar, with its one-line explanation. | small |
| 11 | *Not sure what this means* (the "Route the leg between its marks…" checkbox) | The checkbox is unclear | Rename it **Route along the water**, with: "Off — the plan follows straight lines between the marks. On — the plan follows the water, so the GPX and the CSV show the line found." | copy |
| 12 | *This should be closer to the boat section* (the polar) | The polar stands apart | It becomes one row inside the boat card: the polar's label and source, then two buttons. | small |
| 13 | *How to shrink the section; buttons for "Import polar graphic or table" and "Polar from Internet search"* | A small polar block with two entries | **Import a table** (CSV or Excel, as today) and **Search by class** (a shipped table of class polars, J/120 first). The second needs a source and a licence before it can ship. | medium |
| 14 | *If we allowed import graphic — how to translate it to what the planner needs* | Could a picture of a polar be read | Not honestly. A picture has no machine-readable axes, units or grid; anything read from it is an estimate typed by eye. So: a table now, a class search next, and a graphic import as its own ticket whose output is labelled "estimate from a picture", never "measured". | none yet |

## The layout that follows

One column, four cards, in the order the notes put them:

1. **Available courses** — the scrolling list (select a row, delete a row), then **Start from the
   sample course** and **Import a GPX course**, then the one-line hint with the mark count and the
   length. No **Course** panel, no **Add mark**.
2. **Boat and polar** — the type-ahead boat select; under it the polar as one row with **Import a
   table** and **Search by class**; under that the sail-change margin.
3. **Start** — start date, start time, the model, and one line saying conditions are read along the
   route. No wind or current boxes. **Plan the leg** sits here.
4. **The bar** — the three readiness ticks and the depth notice, pinned under the cards.

The wireframe is [the mockup](route-planner-mockup.svg).

## What this costs, and what to decide

- **Note 9 is not a layout change.** The request body loses four fields and the API's conditions
  contract changes with it. Two things follow: the manual path goes, so a plan can no longer be made
  from hand-entered numbers, and the tests that set those numbers change. Decide whether the boxes
  return as an override inside the model choice ("Hand-entered") or stay gone.
- **Note 13 needs a source.** A class search needs a table of class polars with a licence we can
  ship. Without one, the button opens a paste field. Decide before the implementation ticket.
- **Note 14 is the honest limit.** A polar picture gives an estimate, not a measurement. If a picture
  import ships, its confidence must say "estimate", like the generic seed does.
- **Note 8 keeps the code.** The SI/NOR module and its tests stay; only the render goes. The ticket
  that returns the feature brings back the pane without a rewrite.
