# Recorded weather for 7–8 November 2026, San Juan County

The `api` service reads this directory when `CONDITIONS_RECORDINGS` points at it, so a stack with no
internet still answers a conditions request — for the one place and weekend recorded here, and for
nothing else. `index.json` is the manifest the reader matches a request against; a request outside
it is refused with the window the recording covers, never filled with nearby data.

| File | Source | What the numbers are |
| --- | --- | --- |
| `wind-hrrr.json` | Open-Meteo Historical Forecast API, `models=ncep_hrrr_conus` | Hourly 10 m wind, knots and degrees true, from the archived NOAA HRRR (3 km) run. An archived forecast, not an observation. |
| `wind-gfs.json` | Open-Meteo Historical Forecast API, `models=ncep_gfs_seamless` | The same hours from NOAA GFS (0.11°), the fallback when HRRR has no output. |
| `currents-PUG1703.json` | NOAA CO-OPS `currents_predictions`, station PUG1703, bin 17 | Hourly harmonic prediction, San Juan Channel south entrance. `Velocity_Major` is signed: positive floods towards `meanFloodDir`, negative ebbs towards `meanEbbDir`. |
| `currents-PUG1718.json` | NOAA CO-OPS `currents_predictions`, station PUG1718, bin 36 | The same for Haro Strait, west of Kellett Bluff. |
| `tide-9449880.json` | NOAA CO-OPS `predictions`, station 9449880 (Friday Harbor), datum MLLW | Hourly predicted water level in feet above MLLW, converted to metres when read. |

All five were retrieved on 2026-12-05 at 21:16 UTC with the exact URLs recorded in `index.json`,
for 48.53° N, 122.95° W. The window is the reference race weekend: 7–8 November 2026.

**Licences and attribution.** NOAA data are open to the public; NOAA asks for attribution and
forbids any implication of NOAA endorsement. Open-Meteo serves the same NOAA models under
[CC BY 4.0](https://open-meteo.com/en/licence), which permits redistribution with attribution — so
these files may stay in the repository, and the application prints the source beside every value
that comes from them.

**What they are not.** No free source measured the wind over the water on those days; HRRR is a
model run, and the CO-OPS currents and tides are harmonic predictions. The application says
`archived` or `prediction` beside each value for exactly that reason.
