"""Wind, current and tide from free public sources, each value carrying its provenance.

SCRUM-603. The planner used to take one wind and one current from the request, and the printed plan
had to admit there was no source behind them. This module fetches instead (SCRUM-1495 removed the
request path entirely), and the
rule it enforces everywhere is the one the sheet needs: **a number is never shown without where it
came from, whether it is a forecast or an archive, how old the copy is, and what resolution the
model behind it has.**

Three decisions are worth stating here, because they are the honest answer rather than the easy one:

  - **Wind is a model, so it is called a model.** NOAA's HRRR (3 km) is the best free wind over the
    Salish Sea, and GFS (0.11°) is the fallback when HRRR has no output. Neither measures the wind
    on the water, so an archived HRRR hour is labelled `archived` — an archived forecast — and never
    `measured`. A past race therefore gets the best available reconstruction, not a claim that
    somebody stood on the committee boat with an anemometer.
  - **Current and tide are predictions, not observations.** NOAA CO-OPS publishes harmonic
    predictions for the passes (Turn Point, Haro Strait, San Juan Channel, Wasp Passage, South Haro
    Strait, Deception Pass and Cattle Point); they are labelled `prediction` and the set is the
    station's published mean flood or ebb direction, not an instantaneous one. The stations within
    20 nm of each point are blended as vectors, because two currents are not two numbers, and the
    blend is read by place as well as by hour (SCRUM-958): a plan samples Wasp Passage from Wasp
    Passage's station and Deception Pass from Deception Pass's, not one vector for the course.
  - **A date outside what a source can answer is refused by name.** Beyond the forecast horizon, or
    before the archive begins, the answer is a sentence naming the window, never a nearest guess.

The same parsing path serves the live sources and the recordings committed under
`fixtures/weather/`: a recording is the source payload with a date and a place on it, so an offline
stack and the tests exercise the code a live request runs.
"""

from app.weather_grid import (
    CHART_HEIGHT_PX,
    CHART_WIDTH_PX,
    COURSE_MARGIN_NM,
    GRID_MAX_STATIONS,
    MAX_GRID_DIM,
    WAVE_SPACING_PX,
    WIND_SPACING_PX,
    WeatherGrid,
    WeatherGridService,
    course_box,
    lattice,
)
from app.weather_model import (
    Conditions,
    ConditionsSeries,
    Current,
    PlaceCurrent,
    Tide,
    Waves,
    Wind,
    conditions_series,
)
from app.weather_parse import (
    _hours,
    _joined,
    _list,
    _mode_for,
    _number,
    _object,
    _planner_waves,
    _provenance,
    _text,
    _utc,
    _wave_series,
    parse_currents,
    parse_tide,
    parse_waves,
    parse_wind,
    wind_model,
)
from app.weather_records import (
    ARCHIVE_START,
    COOPS,
    COOPS_APPLICATION,
    CURRENT_STATIONS,
    FORECAST_HORIZON_DAYS,
    GFS,
    HRRR,
    MAX_STATIONS,
    MAX_WINDOW_DAYS,
    OPEN_METEO_ARCHIVE,
    OPEN_METEO_FORECAST,
    OPEN_METEO_MARINE,
    RECORDED_RADIUS_DEG,
    STATION_RADIUS_NM,
    TIDE_RADIUS_NM,
    TIDE_STATIONS,
    WAVE_MODEL,
    WIND_MODELS,
    ConditionsError,
    CurrentSample,
    Mode,
    ModeChoice,
    Model,
    Positioned,
    Provenance,
    ProvenanceMode,
    RecordingMiss,
    Station,
    TideSample,
    WaveSample,
    WindSample,
    _bracket,
    _current_at,
    _from_vector,
    _nearest,
    _vector,
    _wind_at,
)
from app.weather_service import (
    ConditionsService,
)
from app.weather_sources import (
    CachedSource,
    LiveSource,
    PackageTransport,
    RecordedSource,
    Source,
    Transport,
)

__all__ = [
    "ARCHIVE_START",
    "CHART_HEIGHT_PX",
    "CHART_WIDTH_PX",
    "COOPS",
    "COOPS_APPLICATION",
    "CURRENT_STATIONS",
    "CachedSource",
    "Conditions",
    "ConditionsError",
    "ConditionsSeries",
    "ConditionsService",
    "COURSE_MARGIN_NM",
    "Current",
    "CurrentSample",
    "FORECAST_HORIZON_DAYS",
    "GFS",
    "GRID_MAX_STATIONS",
    "HRRR",
    "LiveSource",
    "MAX_GRID_DIM",
    "MAX_STATIONS",
    "MAX_WINDOW_DAYS",
    "Mode",
    "ModeChoice",
    "Model",
    "OPEN_METEO_ARCHIVE",
    "OPEN_METEO_FORECAST",
    "OPEN_METEO_MARINE",
    "PackageTransport",
    "PlaceCurrent",
    "Positioned",
    "Provenance",
    "ProvenanceMode",
    "RECORDED_RADIUS_DEG",
    "RecordedSource",
    "RecordingMiss",
    "STATION_RADIUS_NM",
    "Source",
    "Station",
    "TIDE_RADIUS_NM",
    "TIDE_STATIONS",
    "Tide",
    "TideSample",
    "Transport",
    "WAVE_MODEL",
    "WAVE_SPACING_PX",
    "WIND_MODELS",
    "WIND_SPACING_PX",
    "WaveSample",
    "Waves",
    "WeatherGrid",
    "WeatherGridService",
    "Wind",
    "WindSample",
    "_bracket",
    "_current_at",
    "_from_vector",
    "_hours",
    "_joined",
    "_list",
    "_mode_for",
    "_nearest",
    "_number",
    "_object",
    "_planner_waves",
    "_provenance",
    "_text",
    "_utc",
    "_vector",
    "_wave_series",
    "_wind_at",
    "conditions_series",
    "course_box",
    "lattice",
    "parse_currents",
    "parse_tide",
    "parse_waves",
    "parse_wind",
    "wind_model",
]
