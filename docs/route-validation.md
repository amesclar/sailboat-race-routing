# The route check on the chart (SCRUM-659)

`POST /v1/legs/<leg>/validation` answers "is this route legal?" with positions, not sentences: every
blocking finding and every warning comes back with the latitude and longitude it is about
(SCRUM-605). This page is its screen: the findings are drawn where they happen, and the drawn route
says the same thing the list does.

## What the crew sees

The panel sits at the chart's upper left, under the weather glyphs toggle: `Route check` with one
button (`Check`, then `Check again`). The check is a deliberate press, not a background request,
because the API needs a **stored, confirmed course** to name and refuses an unconfirmed one with 409.
The page names `confirmedCourseId ?? selectedCourseId` and sends the marks that are drawn, in drawn
order. A course edit clears the id, so the findings, the markers and the button go with it until the
course is stored again.

Once an answer is in:

- **The verdict line** counts what was found: `2 blocking findings, 1 warning`. It says
  `No blocking findings` only when the check included land, and `Not checked against land` when it
  did not.
- **The list** has one row per finding — blocking first, warnings after — with the level, the API's
  `code`, the `subject` and the `message` word for word. No warning is hidden behind a blocking one.
- **A row selects its marker and centres it.** The chart flies to the finding's own position at zoom
  12 or closer, and its marker is ringed. A click on a marker rings its row instead, so the two stay
  one selection.
- **The markers** are buttons: a red `×` for a blocking finding, an amber `!` for a warning. They
  take the `alert-*` and `warn-*` tokens, and their tooltip carries the message and the code, so a
  marker is never a mystery dot.
- **The line** is repainted where the findings are: the stretch of the course nearest each warning
  is amber, and the stretch nearest each blocking finding is red, both drawn over the route line.
  Blocking wins a stretch that carries both; a warning on another stretch still shows. The colours
  are written once, in `FINDING_STYLE` (`apps/web/src/validation.ts`).

Warnings never hide a blocking finding, and neither level gates an export: the check reports, and
the exports keep their own confirmation gate.

## "Not checked" is not "clear"

The report's `checked_against: null` means the check did not include land. The API then sends a
`land_not_checked` warning, and the panel prints **that sentence** under the verdict — the server's
words, not a rewritten version — and lists no "no problems" line at all. `verdictOf` is the one
decision point: `blocked` outranks the null (both are real), and `not checked` outranks `clear`
because a check that skipped land must never read like a clean one.

## Where the work is

| File | What it decides |
| --- | --- |
| `apps/web/src/validation.ts` | The API's shape, the finding order, `FINDING_STYLE`, `verdictOf`/`verdictLine`, the unchecked sentence, `nearestSegment` and `segmentsByLevel` |
| `apps/web/src/ValidationPanel.tsx` | The list, the verdict, the error and the retry, the "needs a stored course" state |
| `apps/web/src/CourseMap.tsx` | The markers and the two painted line layers; the flight to a finding |
| `apps/web/src/RunPage.tsx` | The request, the state, and clearing both when the course changes |

## Tests

`validation.test.ts` proves the order, the two tones, the verdicts, the unchecked sentence and the
segment mapping (including blocking winning a stretch). `ValidationPanel.test.tsx` proves the list,
the selection, the unchecked rendering and the failure state. `RunPage.test.tsx` proves the request
names the stored course and the drawn marks, and that the panel shows what came back.

The canvas is not instantiated under vitest, so whether a marker lands on the water, the line reads
red over a blocked leg and the flight arrives are browser facts: see the SCRUM-659 section of
[manual-checks.md](manual-checks.md).
