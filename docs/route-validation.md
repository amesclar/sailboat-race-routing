# The route check on the chart (SCRUM-659)

`POST /v1/legs/<leg>/validation` answers "is this route legal?" with positions, not sentences: every
blocking finding and every warning comes back with the latitude and longitude it is about
(SCRUM-605). This page is its screen: the findings are drawn where they happen, and the drawn route
says the same thing the list does. The validation body also carries the plan's `waypoints` (id,
latitude, longitude, kind, order, user_moved; SCRUM-1420); the finding anchors that read them arrive
with SCRUM-1421.

## What the crew sees

The panel sits at the chart's upper left. From SCRUM-883 the symbol key is no longer under the
weather glyphs toggle — it is in the mark's modal — so the toggle is the whole of that box. The panel
holds `Route check` with one button (`Check`, then `Check again`). The check is a deliberate press,
not a background request, because the API needs a **stored, confirmed course** to name and refuses an
unconfirmed one with 409. The page names `confirmedCourseId ?? selectedCourseId` and sends the marks
that are drawn, in drawn order.

A crew fixes a finding by editing the marks, so an edit does not take the list away (SCRUM-885). The
page stores the edited marks with the same `POST /v1/legs/<leg>/courses` that planning makes, then asks
the API to validate that new course: one course POST, then one validation POST. `Check` stays enabled
while two or more marks are drawn and the race exists, and the panel says which of those two is
missing when it is not.

The last answer stays on screen after an edit, under a line saying **these findings describe the marks
as they were checked**. A new answer replaces the list and clears the line; a refused check keeps the
list and shows the API's sentence.

Once an answer is in:

- **The verdict line** counts what was found: `2 blocking findings, 1 warning`. It says
  `No blocking findings` only when the check included land, and `Not checked against land` when it
  did not.
- **The list** has one row per finding — blocking first, warnings after. A row starts with the
  finding's **waypoint** (`WP03`, the route point nearest it), then the level, the API's `code` and the
  `subject`, then the `message` word for word. No warning is hidden behind a blocking one.
- **The waypoint is what tells five rows apart** (SCRUM-908). Five land crossings on one shore read as
  five copies of one sentence otherwise; the API names the nearest route point in `FindingOut.waypoint`,
  so a row points at a mark the crew can find. A crossing sits on a leg, so the point named is one of
  the leg's two ends: that is enough to narrow the search.
- **The evidence is behind `Why`** (SCRUM-908). The row is one sentence (`The route crosses land.`); the
  grid, cell and citation the check looked at travel in `FindingOut.evidence` and open under the row
  with the position and the code. The sentence stays short and nothing is lost.
- **The panel says which marks it read.** A line under the heading reads **Checked on the marks on
  screen. A mark change needs Check again.** It is standing guidance, not the stale warning from
  SCRUM-885: the list never reloads itself.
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

**A mark on land blocks at the mark (SCRUM-1135).** The leg check ignores a land run that
touches a segment's end, so a mark inside an island was invisible. The check now tests each
mark's own position against the land grid and against every land polygon outside its holes, and a
mark either source calls land is one blocking `mark_on_land` finding at the mark, anchored to
`Mnn`, with the source behind **Why**. A mark staked on the shoreline is reported once, at the mark,
and not once per leg.

**A stated side is obeyed before it is checked.** Since SCRUM-759 a routed plan passes a mark whose
side the course states on that side, 0.02 NM off it rather than through it ([router.md](router.md)), so
this panel's `rounding_side_mismatch` and `mark_not_rounded` rows are about a line the router did not
draw: the fixed-track plan, a route drawn by hand on the chart, or a mark whose side the router could
not sail — the first and last marks are never rounded. The two agree by construction: the gap the
router leaves is inside the 0.05 NM radius this check calls a rounding. A side the chart disagrees
with is one amber line for every such mark, `Please review WP01, WP04 — the rounding side does not
match the chart`, and it does not block (SCRUM-1033); a mark with no side costs no row at all.

## The mark's dialog carries the finding (SCRUM-1408)

The mark's modal (`MarkModal.tsx`) shows the last Route check report's finding for that mark, as the
waypoint dialog mock-up drew it (SCRUM-1176): a read-only compact block under the header and above
**Name**, in the same alert or warn tones as the Route check card. It holds the level badge with the
stop or triangle icon, the code, the subject, the API's message, the subject and evidence behind
**Why**, and one muted line: **From the last Route check on these marks. Check again in the Route
check panel after a change.** The block has no actions: Move, Delete, Cancel and Save are the
dialog's own, and the Route check panel keeps its actions. A mark with no finding shows no block. A
stale report (the marks changed since the check) shows no block either; the Route check panel keeps
the stale sentence. The finding is matched by its mark anchor, or by the nearest route point for an
older answer with no anchor (`findingForMark` in `validation.ts`); a blocking finding comes before a
warning on the same mark. The symbol key now sits behind a **Legend** expandable under the header,
above **Name** (owner agreement 2026-12-28, part 9 of the mock-up), closed it is one line and open
it shows the built key words. When SCRUM-1173 lands the shared plain sentence, the block reads the
same message as the card.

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
| `apps/web/src/ValidationPanel.tsx` | The list, the verdict, the error and the retry, the stale line, the waypoint-first row with its `Why`, the line naming why no check can be made |
| `apps/web/src/MarkModal.tsx` | The mark dialog's read-only finding block and the **Legend** expandable (SCRUM-1408) |
| `apps/web/src/CourseMap.tsx` | The component shell: the state the events report to, and the focus, fit and ribbon effects |
| `apps/web/src/courseMarkDom.ts`, `courseLayers.ts` | The mark, finding and place markers; the course line, the boat's ribbon and the two painted check layers |
| `apps/web/src/RunPage.tsx` | The request, storing the edited marks before it, the state, and when the answer reads as stale (SCRUM-885) |

## Tests

`validation.test.ts` proves the order, the two tones, the verdicts, the unchecked sentence, the
mark's finding lookup (`findingForMark`, SCRUM-1408) and the segment mapping (including blocking
winning a stretch). `ValidationPanel.test.tsx` proves the list, the waypoint-first row and its
`Why`, the on-screen line, the selection, the unchecked rendering, the failure state and the stale
line. `MarkModal.test.tsx` proves the dialog's finding block for a blocking finding, a warning and
no finding, its `Why`, its source line, that it has no actions, and the Legend expandable above
**Name** (SCRUM-1408). `apps/api/tests/test_validation_api.py` proves that each finding
names the nearest route point; `test_constraints.py` proves a grid finding's one-sentence message and
its evidence. `RunPage.test.tsx`
proves the request names the stored course and the drawn marks, that the panel shows what came back,
that an edited course keeps its findings and re-checks as a newly stored course, and that a refused
check keeps them (SCRUM-885).

The canvas is not instantiated under vitest, so whether a marker lands on the water, the line reads
red over a blocked leg and the flight arrives are browser facts: see the SCRUM-659 section of
[manual-checks.md](manual-checks.md).

## The plan's three states (SCRUM-1105)

The route check reports what it found; the plan reports what it can sail. ADR 0005, use case 4, joins
the two: a frozen schedule has three states, and the check's own words name them.

- **Planned** — the boat can sail the leg with the wind, current and tide the plan read there.
- **Gap** — land, or water shallower than the boat's draft times three, stops the step. The plan
  keeps the course, names the leg as a gap with the reason, and the marks either side are the ones
  the crew moves.
- **Provisional** — every leg after a gap. Its time is a guess, and the plan says so in the owner's
  words: `These legs are estimated. Please update the segment marked "Gap" and replan.`

The chart draws each state with a colour, a dash pattern and a word (SCRUM-1107): a planned leg is a
solid line, a gap is short dashes, and the legs after it are long dashes. The key above the schedule
names all three, so the chart reads without colour, on a phone, in sunlight.

The walk reads the same two grids the check reads (SCRUM-1107): the 1 km land grid, and the depth
recording with the boat's draft times three applied. A leg whose chord crosses land, or water
shallower than the boat needs, is a gap with its reason, and the reason names the grid and the spot
— `the track crosses land at 48.0512, -122.4830`, or `the water is 3.0 m deep at …, shallower than
the 6.4 m this boat needs`. The marks themselves are not tested: a mark the course states sits at
the shoreline, and a leg is judged by the water between them. Water no box records is not a refusal,
because no answer is not the same as a shoal.

A gap does not stop the plan: the schedule comes back marked incomplete, because a hole with a name
is more use than a refusal. Every export refuses while a gap is open and names it, so no file is
written and no chartplotter is given a track with a hole in it. The plan page and the printed plan
still show the gap, because they are for reading, not for sailing.

**The check does not refuse the plan** (SCRUM-1284). One press of **Plan the route** sends the check
and then the plan. A blocking finding stays on the chart and in the panel; the plan request still
goes to the API, and the schedule and the chart show the planned, gap and provisional legs.
`crosses_land`, `crosses_shoal` and the rounding findings do not stop the press. Only a refusal
from the plan endpoint — a missing input, or the router unable to solve a leg when **Route along
the water** is on — stops it, with the API's sentence at the top of Plan Setup.
