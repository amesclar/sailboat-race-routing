# Spike: the Puget Sound wind, current and wave sources — SCRUM-614

**Answer, first:** every value version 1 needs is free, needs no API key, and still answers for
the reference weekend of 7–8 November 2026 — a date five weeks in the past by the time this was
written. The one thing that cannot be had free at the resolution a pass demands is the current
inside the pass itself; version 1 does not let it change predicted speed, so that gap is recorded
rather than filled.

This page answers the epic's last open question, "which free sources, and what do they archive",
for the three variables [ADR 0001](adr/0001-v1-decisions.md) already decided to fetch. It feeds
**SCRUM-603** and does not change **SCRUM-587** (the regional wave model) or **SCRUM-611** (the
capped extraction path).

## What had to be settled

1. For wind, for current and tide, and for waves: a source the planner may call, whose terms allow
   a private crew tool with no accounts.
2. Whether that source still answers for a date in the past, because the reference race is past.
3. What the source's mode and resolution are, so a number can be labelled measured, reanalysis or
   forecast instead of being shown as one undifferentiated "wind".

## The calls

| Variable | Measured | Reanalysis, archive | Forecast | Refused |
| --- | --- | --- | --- | --- |
| Wind | NDBC buoys | ERA5 through the Open-Meteo Historical API; GFS/HRRR model output on the AWS Open Data registry | Open-Meteo Forecast API; GFS/HRRR on the same registry | beyond the forecast horizon |
| Current and tide | CO-OPS six-minute water levels and currents at a station | CO-OPS predictions (harmonic, two years either side); SSCOFS output in the NCEI archive | CO-OPS predictions; SSCOFS nowcast and 72-hour guidance | wind, weather and river forcing in a harmonic prediction |
| Waves | NDBC spectral wave data | Open-Meteo Historical API where a wave model covers the point | Open-Meteo Marine API; GFS-Wave on the registry | any claim of sheltering inside the Sound |

## The sources, and what each one actually is

### Wind and the reanalysis: Open-Meteo

- <https://open-meteo.com/en/docs/historical-weather-api> and <https://open-meteo.com/en/docs/marine-weather-api>.
- **No API key, no sign-up.** Free tier is non-commercial only: under 10,000 calls a day, 5,000 an
  hour and 600 a minute, data under CC BY 4.0 (<https://open-meteo.com/en/terms>).
- Historical: ERA5 at 0.25° from 1940, ERA5-Land at 0.1° from 1950, ECMWF IFS at 9 km from 2017,
  hourly and gap-free — which is exactly what a race five weeks in the past needs.
- Marine: wave height, direction and period (including swell components), sea level including
  tides, sea surface temperature and ocean current speed and direction, all on the free tier
  (<https://open-meteo.com/en/pricing>).
- **The limit that matters:** Open-Meteo states its tides and ocean currents are computed at 0.08°
  (~8 km) by numerical models, that accuracy at the coast is limited, and that this is not for
  coastal navigation. It is a basin-scale current, not a pass-scale one.

### The current in the pass: CO-OPS predictions

- <https://tidesandcurrents.noaa.gov/api/> — free, no key, CSV, XML or JSON.
- NOAA publishes tidal current predictions for 2,000+ locations, harmonic, for up to two years
  before or after the present, with six-minute, half-hour or hourly output and slack water plus
  maximum flood and ebb marked
  (<https://tidesandcurrents.noaa.gov/education/tech-assist/training/user-guides/assets/pdfs/Current_Predictions_User_Guide_v5.pdf>).
- The Puget Sound passes are in the list: Admiralty Inlet off Bush Point (`PUG1616`) and at Point
  Wilson (`PUG1623`) are both harmonic stations
  (<https://tidesandcurrents.noaa.gov/noaacurrents/stations.html?g=698>).
- **The limit that matters:** NOAA says the predictions "do not include other influences that can
  alter tidal currents, such as wind, weather, or river flow". The prediction is the tide, not the
  day.
- Per-request length is capped by interval — six-minute data at one month per request — so a
  season is several requests, not one (<https://api.tidesandcurrents.noaa.gov/api/prod>).

### The current across the Sound: SSCOFS

- The Salish Sea and Columbia River Operational Forecast System nowcasts and forecasts water
  levels, currents, temperature and salinity over Puget Sound, the San Juan Islands, the Strait of
  Georgia and the Strait of Juan de Fuca, out to **72 hours, four runs a day** (03, 09, 15 and 21
  UTC) (<https://tidesandcurrents.noaa.gov/ofs/sscofs/sscofs.html>).
- It is a three-dimensional FVCOM model on a grid between 100 m and 10 km with ten vertical
  levels and about 240,000 nodes (<https://tidesandcurrents.noaa.gov/ofs/ofs_faq.html>).
- NCEI holds the long-term archive of every OFS run
  (<https://www.ncei.noaa.gov/products/weather-climate-models/co-ops-operational-forecast>), so a
  past race day should be there; it replaced the Columbia River system in September 2024
  (<https://oceanservice.noaa.gov/news/sep24/salish-seas-columbia-river.html>).
- **The limit that matters:** 100 m is an estuary grid, not a pass grid, the output is four runs a
  day, and the forecast stops at 72 hours.

### The measurements: NDBC

- <https://www.ndbc.noaa.gov/historical_data.shtml> — per station, per year, gzipped archives of
  standard meteorological, continuous winds, spectral wave density and direction, ocean current
  and water level files, from each station's start. No key, no sign-up.
- The real-time half (<https://www.ndbc.noaa.gov/>) plus `latest_obs` gives the same fields live,
  so one station serves both a past race and a Sunday morning check.
- This is the only free source that is measured rather than modelled, and it is the one a forecast
  can be scored against after the race.

### The model output behind a forecast: the NOAA Open Data registry

- GFS at 0.25° and 0.5° and HRRR at 3 km, as GRIB2, on AWS, **without an AWS account**
  (<https://registry.opendata.aws/noaa-gfs-bdp-pds/>, <https://registry.opendata.aws/noaa-hrrr-pds/>).
- NODD holds a trailing 30 days; the HRRR archive reaches back to 2014 and the GFS
  HYSPLIT-compatible archive back to June 2019
  (<https://www.ncei.noaa.gov/products/weather-climate-models/global-forecast>,
  <https://registry.opendata.aws/noaa-arl-hysplit/>). NOAA asks for attribution.
- **The limit that matters:** these are GRIB2 grids. Reading one is a decoding dependency, so this
  is the source a later increment uses to go finer than 9 km, not the version 1 path.

## The gap that stays open

The current a race is lost to is 200 m wide and 2 knots at max ebb; nothing free resolves that.

- The harmonic prediction is the right shape and the wrong day: it has no wind, weather or river
  forcing.
- SSCOFS has the forcing and the wrong scale: a 100 m floor and four runs a day at 72 hours.
- Waves are worse inside the Sound: the free wave models are basin-scale, and the buoys are points,
  so a wave number is displayed and never allowed to change predicted speed, as ADR 0001 already
  decided.

Version 1 therefore routes on current from the harmonic prediction, labels every number with its
source, mode and age, and shows SSCOFS beside it as a second opinion rather than a correction.

## What this fixes for SCRUM-603

Each stored value gets four fields, and every one of them is answerable from the sources above:

| Field | Values |
| --- | --- |
| `source` | `open-meteo`, `co-ops`, `sscofs`, `ndbc`, `noaa-nodd` |
| `mode` | `measured`, `reanalysis`, `forecast` |
| `resolution` | the grid or the point, as the source states it (0.08° marine, 100 m SSCOFS floor, one buoy) |
| `valid_at` and `issued_at` | both UTC, so a forecast can be told from an observation |

A run whose date is more than 72 hours ahead is refused rather than estimated, because SSCOFS
stops there and no free source reaches beyond it.

## What would reopen these calls

- A free source at pass scale, or a paid one the crew accepts — then SSCOFS becomes the correction
  rather than the second opinion.
- Open-Meteo changing its non-commercial terms, or the crew publishing the planner — the 10,000
  calls a day then need a paid plan or a self-hosted instance.
- A GRIB reader arriving for SCRUM-587 — the GFS/HRRR grids then replace the 9 km path.

## How this was checked, and what was not

Read on 2026-12-05: the Open-Meteo terms, pricing, historical and marine pages; the CO-OPS API
page, its per-request length limits, the current prediction user guide and the Puget Sound current
station list; the SSCOFS overview, FAQ entry and the NCEI OFS archive page; the NDBC historical
data page; and the two AWS registry entries.

**Not checked, and recorded as follow-ups rather than asserted:** no API was called, so no data was
read for 7–8 November 2026 and no station was confirmed to have reported; the SSCOFS archive was
not searched for the race day; and the SSCOFS surface current was not compared with a CO-OPS
prediction at a pass. That comparison is the measurement SCRUM-615's sibling needs, and it is worth
its own ticket rather than a paragraph here.
