# ADR 0005 — The use cases the model must serve

- **Status:** accepted, 2026-12-13 ([SCRUM-1100](https://nehes.atlassian.net/browse/SCRUM-1100))
- **Deciders:** the owner, working through the 0.2.4 retrospective — `docs/retro/2026-12-13.md`,
  SCRUM-1102
- **Supersedes:** nothing. No earlier page records these as a whole; ADR 0001 §3 holds the start
  time and this page cites it.
- **Scope:** the planning semantics the router, the plan and its pages are held to. It changes no
  code.

## Context

The 0.2.4 round put controls on the page that carried assumptions nobody had written down: the wind
entered once at the start, the **route over water** checkbox, and a course imported from a track.
Each control was a claim about the model. None of the claims was in the docs, so neither of us read
one until the round exposed it.

The result is a rule: a control states the assumption it carries, and a change to the router is
questioned on the day it is asked for. This page is where the assumptions go, as use cases with the
condition that reopens each.

## Decision

The planner serves six use cases. Each one says what the model must do, what it does today, and what
reopens it.

### 1. The wind is a field, sampled where and when the boat is there

The model is a field over an area and a set of hours. At every step the plan asks it two questions:
which cell holds the boat, and which hours hold the boat's time. The cell is the nearest one; the
hours are the two either side of the boat's time, and the reading is interpolated between them.

- **Speed and direction interpolate apart.** A direction is circular: 350° and 10° average to 0°,
  not 180°. A plain average of degrees gives the wrong wind at the moment it matters most.
- **The hours follow the boat's own clock.** At one hour into the plan, the boat reads the fields
  one and two hours after the start. Nothing reads ahead of the model or behind it.
- **The edge says "short".** If the start is before the model's first hour, or a leg runs past its
  last, the plan says the forecast is short. It never stands in a zero: a zero turns "no data" into
  "calm", and a calm turns into a plan that cannot be sailed.
- **The window is the start plus 7 days, capped by the model in force.** HRRR answers 18 hours, or
  48 on its four main runs; GFS answers 16 days. Seven days therefore holds only when GFS answers.
  This iteration plans local events of a few hours to 48 hours. A multi-day event is planned leg by
  leg, with shore planning between the legs.
- **A wind source answers a place and a time.** A grid and a measured series answer the same
  question, so a measured wind can join the plan later without a new plan field. The spike SCRUM-1099
  tests the shape of the archived wind.

**Today:** the plan takes one reading at each leg's start (a `HeldField`, or a `SeriesField` for a
series), and the nearest hour is held for the whole leg. Nothing is interpolated along the leg.

**Reopen when:** a leg's weather changes inside an hour, so the hour step is too coarse; or the
nearest cell is the wrong answer inside a pass, and the cell needs interpolating too.

### 2. The sail is chosen along the leg

The sail is assessed along the leg, step by step, against the polar with the change penalty. A change
costs time, and the margin must earn it back.

**Today:** the sail is picked once per leg, at its start, from the crossover table. The margin
(`change_margin`, 2%) is the change penalty, so a sail changes only when the next one beats the one
in force by more than that. The chart marks each change (SCRUM-840) and the printed plan lists them
(SCRUM-830).

**Reopen when:** a crew reports that a change inside a leg was worth making, or the penalty is
measured differently for a pair of sails.

### 3. A user waypoint is an override

The system builds the track over water the boat can sail. Where its data cannot answer — Deception
Pass, with no depth recording inside the box of [ADR 0004](0004-depth-against-draft.md) — the user
places a waypoint they know is sailable. The system keeps it and routes between the user's points.

A user waypoint is a constraint, not a course mark: it does not renumber the marks, and a refusal
between two of them is a gap like any other.

**Today:** the course comes from the SI and NOR, and the router works mark to mark.

**Reopen when:** a depth recording covers the passage, so the system can answer for itself.

### 4. A refusal makes a gap, and planning goes on

A blocked step — land, or water shallower than draft × 3 — stops that step, not the plan. The track
carries three states:

| State | Meaning |
| --- | --- |
| **Planned** | The boat can sail it, with wind, current and tide. |
| **Gap** | Land or shallow water stops it. The plan goes on past it. |
| **Provisional** | The legs after a gap. Their times are a guess, and the plan says so in words: *These legs are estimated. Please update the segment marked "Gap" and replan.* |

Each state carries a colour, a line style and a label, so the chart reads without colour — on a
phone, in sunlight, for a colour-blind reader too.

The user fixes a gap by moving the waypoints on either side of it, and a banner names the reason.

**Every export refuses while a gap is open,** and the message names the gap. No file is written, so
no file can be mistaken for a sailable track: a chartplotter cannot sail a hole, and a spreadsheet row
has no honest way to carry one. The plan page and the print still show the gap, because they are for
reading, not for sailing.

**Today:** a refusal stops the route, and the panel lists the finding (SCRUM-659).

**Reopen when:** a second way of fixing a gap arrives, or a race is decided by how a gap was crossed.

### 5. The start is the user's to enter

The plan is based on a date and time the user types. [ADR 0001](0001-v1-decisions.md) §3 already
holds this: the crew enters this boat's own start, and the SI and NOR supply the reference the crew
checks it against. This page cites that call and does not repeat it.

**Reopen when:** a race has divisions that start at different times, and a crew needs more than one
start.

### 6. The plan reports elapsed time and maximises VMG

The plan reports elapsed time, average boat speed, and the start and end times. Corrected time is out
of scope: ORC needs the boat's rating and a course value that varies with the conditions, and PHRF
needs the boat's rating. Supporting either has a lower priority.

Maximising VMG answers 95% of the question the tool exists for: should I sail close to shore where
the wind is better, or spend time further out for better wind and current relief? VMG at each step is
the mechanism, and elapsed time is what the search minimises.

**Reopen when:** a rating for this boat is entered, and the crew wants to sail to the handicap.

## The assumptions the model still makes

| Assumption | What it means | Reopen when |
| --- | --- | --- |
| Wind is one model per plan | One source answers for the whole plan, and the plan names it, its data date and its resolution | Two models are compared on one plan |
| Current comes by place | Speed and direction blended from up to two stations within 20 nm | A station is farther than 20 nm, or a tide turn matters inside a leg |
| The water is a 1 km grid | Land and depth refuse a step on the same cells, sampled every 0.1 NM | A finer raster is needed to answer inside a pass |
| The boat is its polar | No wave effect on speed, no crew skill, and no time lost at a mark | A race result shows waves or crew decide a leg |
| Sail changes are the only penalty | A change costs time and nothing else does | A crew reports a cost the margin does not carry |

## Consequences

- **The plan records its wind.** The series already carries `source`, `mode`, `detail`,
  `resolution_km` and `retrieved_at` (SCRUM-842, [`docs/weather-sources.md`](../weather-sources.md)),
  and the printed plan already names the source, the mode and the resolution. The data date and the
  model on the page are the missing pieces.
- **Sampling costs one more read per step:** two hours instead of one, and circular interpolation on
  the direction.
- **The sail work follows the sampling work,** because both walk the leg one step at a time.
- **A gap is a visible state,** not a silent stop, so a plan can be read as complete or not.
- **Corrected time leaves the model,** so no rating input and no course value are needed to plan.
- **A measured wind needs no new plan field,** because a source answers a place and a time.

## Still open

- **The shape of archived wind** for a replay is SCRUM-1099. The comparison itself waits for data
  and for a plan worth comparing (SCRUM-607).
- **The work this page implies** is ticketed: the wind sampled along the leg (SCRUM-1103), the sail
  along the leg (SCRUM-1104), the gap and the provisional legs on the plan (SCRUM-1105), and the model
  with its data date on the plan (SCRUM-1106). It lands after the 0.2.4 round.
- **Which model a plan compares across:** two plans made on different models are not comparable yet,
  and nothing here decides how one is chosen for a replay.
