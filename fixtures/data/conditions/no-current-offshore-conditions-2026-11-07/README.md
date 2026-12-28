# Recorded conditions for the offshore no-current course, 7–8 November 2026

This conditions set serves the `offshore-no-current-course` set: the wind, wave and tide files for
the reference weekend, with no current file. The raw responses stay in `fixtures/weather/` and are
shared with `san-juan-conditions-2026-11-07`; this set names the four files the no-current check
needs and leaves the current files out.

| File | Kind | What it gives |
| --- | --- | --- |
| `fixtures/weather/readings/2026-11-07-san-juan/wind-hrrr.json` | wind | Hourly HRRR wind for 7–8 November 2026, within the 0.5° recorded radius of the course |
| `fixtures/weather/readings/2026-11-07-san-juan/wind-gfs.json` | wind | The GFS fallback for the same weekend |
| `fixtures/weather/readings/2026-11-07-san-juan/waves-gfswave.json` | waves | The wave series for the weekend; waves are reference only and do not change a plan |
| `fixtures/weather/readings/2026-11-07-san-juan/tide-9449880.json` | tide | Friday Harbor tide predictions; the station is more than 25 nm away and the plan warns about that |

The course lies outside the San Francisco Bay, San Juan Islands, Admiralty Inlet and Puget Sound,
and Bellingham Bay to Point Roberts depth boxes, and every mark is more than 20 nm from every
recorded CO-OPS current station. Start the stack with `./dev up --recorded` so the API reads the
recorded weekend; `./dev data load no-current-offshore-conditions-2026-11-07` confirms the set is
already served.
