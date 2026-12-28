# Saved plans

SCRUM-839, 8 points. A crew plans a leg, closes the laptop, and comes back before the start. The
plan they planned has to still be there, with the numbers it was planned with.

## The decision: numbers and provenance freeze together

The ticket asked for this decision before any code. A saved plan stores **both** the evaluation and
the inputs it came from, in one row of a new table, `saved_plans`:

- `plan` — the schedule as JSON: every leg's numbers, its warnings, the totals, the solved track
  points of a routed leg, the planner's `waypoints`, and the `depth_plans` (baseline and alternate,
  with the one shown by default; SCRUM-1420).
- `inputs` — the snapshot the numbers were computed from: the boat, the polar and the course pins
  (`snapshot`, the same provenance `Run.pins` records), the start, the conditions and their source,
  the change margin and step, whether the leg was routed, the clock's time zone, the course's name,
  the boat's dimensions, the marks as the exports name them, and the request body itself.
-   `name`, `leg_id`, `created_at`. The `planning_model_version` in `inputs` is 3 since SCRUM-1420, so
  a plan saved under version 2 [shows the re-plan note](#on-screen) when it is opened; its schedule
  reads back without waypoints or depth plans.


Nothing re-reads the boat, the polar or the course when a saved plan is read or exported. A polar
edited, a boat renamed or a course replaced afterwards cannot rewrite a plan somebody kept. The
polar is now its hull's table, so one edit shows on every boat of that hull — but a plan already
saved keeps the numbers it froze, under the set it named (SCRUM-973). That is
why the schedule is stored rather than recomputed: an evaluation is cheap, but it is not the same
evaluation once the inputs have moved, and a plan that silently changes under a crew is worse than no
plan at all.

The alternative — a foreign key to a `Run` and a re-evaluation on open — was rejected because the
numbers on screen and the numbers in the exports would then be today's, not the ones that were
saved. Exports of a saved plan render the stored numbers.

No shipped table changed: the API creates tables with `Base.metadata.create_all`, which adds tables
but cannot add columns, and the project has no migration tool. A new table is the only shape that
ships without one.

## The API

| Route | What it does |
| --- | --- |
| `POST /v1/legs/{leg_id}/plans/saved` | Plan the leg with the posted `request` and keep the result. Optional `name`; an unnamed plan is named for its start, `Plan 2026-11-07 10:00 UTC`. |
| `GET /v1/legs/{leg_id}/plans/saved` | The leg's saved plans, newest first, one summary row each. |
| `GET /v1/saved-plans/{id}` | One saved plan: its frozen schedule and its inputs. |
| `PATCH /v1/saved-plans/{id}` | Rename it. A name of nothing but spaces is refused; the numbers do not move. |
| `DELETE /v1/saved-plans/{id}` | Delete it. The course, boat and polar it named are untouched. |
| `GET /v1/saved-plans/{id}/gpx` · `/csv` · `/pdf` | The three exports, rendered from the stored schedule. |

The CSV's last line names the polar the schedule came from — its source, or `source not given` when
the crew left it empty (SCRUM-1040). The PDF prints the same line in its summary.

Saving evaluates the leg, so it spends the same per-minute planning budget as `POST /plans`; reading
and exporting a saved plan render stored JSON and do not.

## On screen

The drawer holds **Saved plans** under the schedule: a name field and **Save this plan**, then the
leg's saved plans. Save is disabled until something has been planned. Each row says when the plan
starts, how long it takes, when it arrives and how many warnings it carries, and offers **Open**,
**Rename** and **Delete**. Delete asks first, because the plan is the only copy.

Opening a saved plan puts its schedule on screen and draws the course it was planned from; the chart
fits that course, keeping the drawer's own width free on the right, so no mark opens under the panel
(SCRUM-1039). The
conditions form is deliberately left alone: editing the marks and planning again is how a crew
changes a plan, and it makes a **new** saved plan. The old one keeps its numbers. Why the shortcut —
"open, edit, re-plan in place" — is not offered: it would mean overwriting a plan that someone may
have printed, without a version trail to recover what it said.

While a saved plan is open, the exports come from `GET /v1/saved-plans/{id}/…`; a freshly planned
schedule has no id and exports by re-posting its request, as before.

## What it is not

Accounts, sharing between crews, comparison of two plans, and version history are out of scope for
this ticket. A saved plan belongs to the leg, and any browser that can reach the API can read it,
exactly as the courses and runs already work.
