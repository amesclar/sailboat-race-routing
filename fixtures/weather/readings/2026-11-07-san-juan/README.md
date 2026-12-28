# Recorded weather for 7–8 November 2026, San Juan County

The `api` service reads this directory when `CONDITIONS_RECORDINGS` points at it, so a stack with no
internet still answers a conditions request — for the one place and weekend recorded here, and for
nothing else. `index.json` is the manifest the reader matches a request against; a request outside
it is refused with the window the recording covers, never filled with nearby data.

| File | Source | What the numbers are |
| --- | --- | --- |
| `wind-hrrr.json` | Open-Meteo Historical Forecast API, `models=ncep_hrrr_conus` | Hourly 10 m wind, knots and degrees true, from the archived NOAA HRRR (3 km) run. An archived forecast, not an observation. |
| `wind-gfs.json` | Open-Meteo Historical Forecast API, `models=ncep_gfs_seamless` | The same hours from NOAA GFS (0.11°), the fallback when HRRR has no output. |
| `currents-PUG1701.json` | NOAA CO-OPS `currents_predictions`, station PUG1701, bin 33 | Hourly harmonic prediction, Deception Pass. `Velocity_Major` is signed: positive floods towards `meanFloodDir`, negative ebbs towards `meanEbbDir`. |
| `currents-PUG1721.json` | NOAA CO-OPS `currents_predictions`, station PUG1721, bin 17 | The same for Wasp Passage. |
| `currents-PUG1742.json` | NOAA CO-OPS `currents_predictions`, station PUG1742, bin 21 | The same for Cattle Point, 1.2 nm SE. |
| `currents-PUG1703.json` | NOAA CO-OPS `currents_predictions`, station PUG1703, bin 17 | The same for San Juan Channel south entrance. |
| `currents-PUG1743.json` | NOAA CO-OPS `currents_predictions`, station PUG1743, bin 22 | The same for Cattle Point, 4.6 nm SW. |
| `currents-PUG1717.json` | NOAA CO-OPS `currents_predictions`, station PUG1717, bin 35 | The same for Turn Point, Boundary Pass. |
| `currents-PUG1718.json` | NOAA CO-OPS `currents_predictions`, station PUG1718, bin 36 | The same for Haro Strait, west of Kellett Bluff. |
| `currents-PUG1724.json` | NOAA CO-OPS `currents_predictions`, station PUG1724, bin 31 | The same for South Haro Strait, south of Lime Kiln Light. |
| `currents-PUG1605.json` | NOAA CO-OPS `currents_predictions`, station PUG1605, bin 40 | The same for Possession Sound Entrance. |
| `currents-PUG1607.json` | NOAA CO-OPS `currents_predictions`, station PUG1607, bin 33 | The same for Point No Point, 2.1 mi. E of. |
| `currents-PUG1610.json` | NOAA CO-OPS `currents_predictions`, station PUG1610, bin 33 | The same for Foulweather Bluff, 1.9 mi. NE of. |
| `currents-PUG1612.json` | NOAA CO-OPS `currents_predictions`, station PUG1612, bin 10 | The same for Clinton Ferry Terminal. |
| `currents-PUG1625.json` | NOAA CO-OPS `currents_predictions`, station PUG1625, bin 45 | The same for Point Wilson, 2.7 mi. NE of. |
| `currents-PUG1626.json` | NOAA CO-OPS `currents_predictions`, station PUG1626, bin 20 | The same for Skagit Bay, 1 mi. north of Rocky Point. |
| `currents-PUG1627.json` | NOAA CO-OPS `currents_predictions`, station PUG1627, bin 17 | The same for Skagit Bay, 1 mi. south of Goat Island. |
| `currents-PUG1707.json` | NOAA CO-OPS `currents_predictions`, station PUG1707, bin 28 | The same for Sinclair Island, 1.0 nm NE of. |
| `currents-PUG1708.json` | NOAA CO-OPS `currents_predictions`, station PUG1708, bin 16 | The same for Lawrence Point, Orcas Island, 1.3 nm NE of. |
| `currents-PUG1710.json` | NOAA CO-OPS `currents_predictions`, station PUG1710, bin 14 | The same for Hale Passage, east of Lummi Point. |
| `currents-PUG1726.json` | NOAA CO-OPS `currents_predictions`, station PUG1726, bin 35 | The same for Strait of Georgia, 4.5 nm SW of Point Roberts. |
| `currents-PUG1741.json` | NOAA CO-OPS `currents_predictions`, station PUG1741, bin 27 | The same for Bellingham Channel North. |
| `tide-9449880.json` | NOAA CO-OPS `predictions`, station 9449880 (Friday Harbor), datum MLLW | Hourly predicted water level in feet above MLLW, converted to metres when read. |

The wind, tide and the first five currents were retrieved on 2026-12-05 at 21:16 UTC; the three
missing currents — PUG1701, PUG1742 and PUG1743 — on 2026-12-11, so an offline plan reads a current
at every pass the station table names (SCRUM-969). The twelve currents added for the Round Whidbey
and BYC stations (SCRUM-1369) were retrieved on 2026-12-28 at 14:42 UTC. Each bin is the one a
2.13 m keel asks for, and `index.json` records the exact URL of every file. The window is the
reference race weekend: 7–8 November 2026.

**Licences and attribution.** NOAA data are open to the public; NOAA asks for attribution and
forbids any implication of NOAA endorsement. Open-Meteo serves the same NOAA models under
[CC BY 4.0](https://open-meteo.com/en/licence), which permits redistribution with attribution — so
these files may stay in the repository, and the application prints the source beside every value
that comes from them.

**What they are not.** No free source measured the wind over the water on those days; HRRR is a
model run, and the CO-OPS currents and tides are harmonic predictions. The application says
`archived` or `prediction` beside each value for exactly that reason.
