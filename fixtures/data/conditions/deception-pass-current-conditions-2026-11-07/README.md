# Recorded conditions for the Deception Pass current course, 7–8 November 2026

This conditions set serves the `deception-pass-current-course` set and the weak polar table
`current-beats-boat-polar`. The raw responses stay in `fixtures/weather/` and are shared with
`san-juan-conditions-2026-11-07`; this set names the wind, wave, tide and Deception Pass current file
the check needs.

| File | Kind | What it gives |
| --- | --- | --- |
| `fixtures/weather/readings/2026-11-07-san-juan/wind-hrrr.json` | wind | Hourly HRRR wind for 7–8 November 2026, within the 0.5° recorded radius of Deception Pass |
| `fixtures/weather/readings/2026-11-07-san-juan/wind-gfs.json` | wind | The GFS fallback for the same weekend |
| `fixtures/weather/readings/2026-11-07-san-juan/waves-gfswave.json` | waves | The wave series for the weekend; waves are reference only and do not change a plan |
| `fixtures/weather/readings/2026-11-07-san-juan/tide-9449880.json` | tide | Friday Harbor tide predictions |
| `fixtures/weather/readings/2026-11-07-san-juan/currents-PUG1701.json` | current | NOAA CO-OPS harmonic predictions for Deception Pass (Narrows), peaking at 6.89 kn in the recorded weekend |

The weak polar table gives 1.00 kn through the water; the recorded current is 2.7 to 6.9 kn for most
of the recorded weekend, so at the start time in SCRUM-1415 the current is greater than the boat
speed on one leg. The plan returns a **Gap** that names the current and does not hang or crash. Start
the stack with `./dev up --recorded` so the API reads the recorded weekend;
`./dev data load deception-pass-current-conditions-2026-11-07` confirms the set is already served.
