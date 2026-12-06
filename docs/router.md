# The isochrone router

SCRUM-642, the first of the three pieces the epic's tenth increment (SCRUM-601) was split
into. The fixed-track evaluator answers what a known track costs; the router answers where
the track should go. This page records what the first piece decides, so nobody has to read
the expansion loop to find out.

## What it does

`app/isochrone.py` expands a frontier from the start in fixed time steps. Each step, every
position in the frontier tries a fan of headings; the polar gives a boatspeed at the true wind
angle and speed where and when the boat is, the boat carries that speed along its heading, and
the current at that place and hour is added as a vector. The sum is the ground vector, and
the position moves along it. A position that comes within a quarter of a mile of the finish has
reached it, and the route is the chain of positions back to the start.

## The four decisions

| Decision | Why it is that way | What would change it |
| --- | --- | --- |
| The frontier advances in time (300 s per step), not in distance | A building or backing forecast changes the step's direction mid-leg; the conditions are read where and when the boat is, not once at the gun | a leg short enough that the step overshoots a mark |
| Boat speed is through the water; the ground vector is the sum | The heading is the course through the water, so the set pushes the boat off that line — unlike the evaluator, which resolves the current along a track it was handed | a current model fine enough to be steered against |
| A cell (0.01°, about 0.6 nm) keeps the position nearest the finish | Without it the frontier grows by the heading count on every step and no leg finishes on a small VM. It is a discretisation, not a dominance test | SCRUM-643, which prunes dominated positions with a tolerance and holds the runtime budget |
| 24 headings, 15° apart | A finer fan is a staircase the crew would not sail; a coarser one misses the band a favourable current sits in | the 20 NM runtime budget, measured |

## What it refuses

- A start or finish that is not a finite place on earth, a start without a timezone, a step
  that is not a positive interval, and a step limit below one — each by name.
- A course that names the same mark twice: there is no leg between a mark and itself.
- A frontier that cannot move, because every heading makes no way and the current does not
  carry it.
- A finish the frontier does not reach inside the step limit: the leg is refused rather than
  approximated, because the boat cannot make it good on this polar and current.

## What it says it does not know

- A step nearer the wind than the polar's grid carries the nearest speed the table has, and the
  route says so in a warning: a clamped number is the table's edge, not a prediction.
- The route carries a warning naming the step, the cell and the fact that the current is added
  at every step: it is a plan, not a track, and the crew still owns the watch.

## Recorded on a run

A run keeps the route it planned, so the plan a crew opens is the plan that was routed. When
`POST /v1/runs` posts the start moment and the wind and current, the API expands the route from
the run's own pinned values — the first and last mark of the course, the polar set, and one
vector at every step — and stores it beside the run in `run_routes`: every position (latitude,
longitude and the moment the boat is there), the distance, the duration and the warnings. The
arrival is kept as the ISO text the route was planned with, like every position's, because
SQLite has no time-zone-aware time: a column would read back without its zone, and a plan that
lost its zone cannot be compared with the gun.

The route is a table of its own rather than a column on `runs`, because the schema comes from
the declarative models and the first change that altered a shipped table would need a migration
tool. A route the frontier cannot sail is a 422 naming the reason, and no run is stored: a plan
nobody can reproduce is worse than a refusal. A run posted without the pair keeps no route, and
its response carries `route: null`.

The start moment and the vector join the run's pins, so a run is reproducible from its own
document and not only from its route row. `GET /v1/runs/<id>` returns the route with the run,
and the export document carries it; the import stores the document's route as it was written and
never re-expands it, because the forecast has moved since the export.

## Provenance of the golden route

`apps/api/tests/test_isochrone.py` plans a two-and-a-half mile leg on the recorded weekend
under [`fixtures/weather`](../fixtures/weather), whose 2026-11-07 San Juan reading was written
down with its URL and retrieval time. The air in that recording is light enough that the polar's
grid ends above it, so the golden route carries the clamped-speed warning — which is the honest
answer for a class polar used below its own table.
