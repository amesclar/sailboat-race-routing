# The route planning modal: review and proposed layout (SCRUM-856)

**Status:** proposal. The ticket asks for suggestions and a mockup; the code change is a separate
ticket. Nothing in this document describes what the page does today unless it says so.

**What was reviewed:** the modal as `develop` renders it — the order of its sections, where **Plan the
leg** sits, and what it says when it cannot plan. The revision on the ticket's screenshots was not
read here: this document does not claim to answer it point by point.

## What the modal does today

The modal is one column, top to bottom: an introduction, the error banner, the leg's stored courses,
the marks table, the sample course and the GPX import, the depth notice, the boat and its polar, the
race form (only while no race exists), the SI/NOR intake, the conditions form with **Plan the leg**
inside it, the tide and wave panel, and the route-the-leg checkbox.

## What gets in the crew's way

1. **The button is far from its prerequisites.** **Plan the leg** lives inside the conditions form, so
   it sits below every course and boat control. On a 1486×894 window the button is off screen while
   the missing mark, boat or polar is at the top of the column.
2. **Readiness is spread out.** A course, a boat, a polar set, a confirmed import and two marks decide
   whether a plan is possible. They live in four blocks, and only one sentence names the missing one.
3. **The same column holds two jobs.** Choosing the course and the race is a decision; the boat, the
   polar and the conditions are inputs the crew sets once and rarely changes. They are stacked in one
   scroll, in the order the code grew.
4. **The depth notice interrupts.** It appears between the course and the boat, but it is news about
   the plan, not about the course. It should sit with the plan's readiness.
5. **The race form and the course list cannot be seen together.** Before a race exists the race form
   is shown and the stored courses are not, though both answer "what am I planning".
6. **The intake is as loud as the course.** The SI/NOR pane is the longest block in the modal and is
   used once per race, in front of the controls a crew changes every time.

## The proposal

Two columns and a bar, in the order a crew works:

- **Left — Race and course.** The race and leg as one compact row, the leg's stored courses, the
  sample course and the GPX import side by side, the marks count and distance, and the SI/NOR intake
  folded into a disclosure below them.
- **Right — Boat.** The boat list, **Add boat**, and the polar with its confidence, seeded in place.
- **Right — Conditions.** The forecast model, wind and current, **Fetch wind and current**, start date
  and time, and the sail-change margin, with the provenance line under the values.
- **The bar, pinned to the bottom.** Three ticks — course, boat and polar, start time — then **Plan
  the leg**. A tick is filled or not, and the first one that is not names what is missing, so the
  reason is beside the button rather than at the top of the column. The depth notice sits here too,
  as a warning that does not block a plan.
- **Narrow screens** stack the columns; the bar stays pinned and keeps its ticks.

The wireframe is [the mockup](route-planner-mockup.svg).

## What this keeps

- One request body from one page: the plan, its GPX and its CSV still describe the same course
  (SCRUM-706).
- The course first, because marks are what a crew brings (SCRUM-767).
- The not-for-navigation sentence, the depth notice and the polar's confidence stay visible; none of
  them becomes a tooltip.
- Every control keeps its current behaviour and its test id. This is a layout, not a rewrite.

## What to decide before the implementation ticket

1. Does the race row create a race inline, or does it stay a form that opens in place?
2. Do the ticks block (a fillable button that refuses) or advise (a button that stays enabled and
   names what is missing)? The page names the blocker today; the ticket's own note suggests ticks.
3. Does the depth notice sit in the bar, or above the conditions it qualifies? It is about water, not
   weather; the bar is the nearest place a crew looks before pressing Plan.
