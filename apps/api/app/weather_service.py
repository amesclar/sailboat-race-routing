"""ConditionsService: the one call that answers a point and a window, and the refusals it makes
(SCRUM-996)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from weather_core.providers.marine import wave_series_warning

from app import currents
from app.weather_model import (
    Conditions,
    Current,
    PlaceCurrent,
    Tide,
    Waves,
    Wind,
)
from app.weather_parse import (
    _hours,
    _joined,
    _mode_for,
    _planner_waves,
    _provenance,
    _wave_series,
    parse_currents,
    parse_wind,
    tide_for,
    wind_model,
)
from app.weather_records import (
    MAX_STATIONS,
    MAX_WINDOW_DAYS,
    STATION_RADIUS_NM,
    WAVE_MODEL,
    WIND_MODELS,
    ConditionsError,
    CurrentSample,
    Mode,
    ModeChoice,
    Model,
    Provenance,
    RecordingMiss,
    Station,
    _nearest,
)
from app.weather_sources import Source

# The sentence a plan or a point report carries when no current station covers it (SCRUM-1368).
# The planning message in Plan Setup (SCRUM-1373) says the same in future tense.
CURRENT_UNAVAILABLE = (
    "Water current data is not available for this area. No water current station is within "
    "{radius} nm of this course. The plan uses wind and wave data only and assumes zero drift."
)


def current_unavailable_sentence() -> str:
    """The warning for a plan or report that runs with zero drift (SCRUM-1368)."""
    return CURRENT_UNAVAILABLE.format(radius=f"{STATION_RADIUS_NM:g}")


def _note_once(notes: list[str], sentence: str) -> None:
    """Add a warning once, so three missing-current paths do not repeat the same words."""
    if sentence not in notes:
        notes.append(sentence)


@dataclass(frozen=True)
class ConditionsService:
    """Fetch conditions for one point and window, or refuse with the reason."""

    source: Source
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)

    def report(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: ModeChoice = "auto",
        *,
        model: str | None = None,
        points: Sequence[tuple[float, float]] | None = None,
        draft_m: float | None = None,
    ) -> Conditions:
        """Wind, current and tide for a point and a window, each with its provenance.

        `model` is a wind model the crew chose (SCRUM-842). Left out, the planner asks HRRR and
        then GFS; given, only that model is asked, and a refusal names it instead of answering
        with a forecast nobody picked.

        `points` are the places the current must answer at — a course's marks — so one plan fetches
        the stations near all of them once (SCRUM-958); left out, the answer is sampled at the
        point being reported. `draft_m` picks the depth bin each station is read at.
        """
        now = self.clock()
        chosen, straddles, warnings = self.window(latitude, longitude, start, end, mode, now)
        pick = wind_model(model)
        wind = (
            self._wind_split(latitude, longitude, start, end, now, warnings, pick)
            if straddles
            else self._wind(latitude, longitude, start, end, chosen, now, warnings, pick)
        )
        current = self._current(
            latitude,
            longitude,
            start,
            end,
            now,
            warnings,
            points=points or ((latitude, longitude),),
            draft_m=draft_m,
        )
        tide = self._tide(latitude, longitude, start, end, now, warnings)
        waves = self._waves(latitude, longitude, start, end, chosen, now, warnings)
        return Conditions(
            latitude=latitude,
            longitude=longitude,
            start=start,
            end=end,
            wind=wind,
            current=current,
            tide=tide,
            waves=waves,
            warnings=tuple(warnings),
        )

    def wind_series(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: ModeChoice = "auto",
        *,
        model: str | None = None,
    ) -> Wind:
        """The wind alone at a point and a window: what one probe reads (SCRUM-1082).

        A plan reads its wind at several probes, and each of them needs the wind and nothing else:
        asking the full report would fetch a current, a tide and a wave series per probe, which is
        quota spent on answers the step never reads. The window is validated and split exactly as
        the report's is, so a probe and the reading at the gun cannot disagree about an hour.
        """
        now = self.clock()
        chosen, straddles, warnings = self.window(latitude, longitude, start, end, mode, now)
        pick = wind_model(model)
        if straddles:
            return self._wind_split(latitude, longitude, start, end, now, warnings, pick)
        return self._wind(latitude, longitude, start, end, chosen, now, warnings, pick)

    def window(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: ModeChoice,
        now: datetime,
    ) -> tuple[Mode, bool, list[str]]:
        """Validate a point and its hours, and choose how the wind is read (SCRUM-1082).

        One copy of the checks, because the report and a plan's probes ask the same question and a
        window one of them refuses must be refused by both. `straddles` says the window lies on
        both sides of this moment, so its wind is the archive joined to the forecast; otherwise
        `chosen` names the one series it lies in.
        """
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ConditionsError(f"{latitude}, {longitude} is not a point on earth")
        if start.tzinfo is None or end.tzinfo is None:
            raise ConditionsError("the window must carry a timezone; times are compared in UTC")
        if end <= start:
            raise ConditionsError("the window must end after it starts")
        if end - start > timedelta(days=MAX_WINDOW_DAYS):
            raise ConditionsError(f"one request covers at most {MAX_WINDOW_DAYS} days")
        # A plan starts now, and a window that runs on from now lies in two series: the hours up
        # to the moment come from the archive and the rest from the forecast. Asking one series for
        # both refused the window a fresh page always asks for (SCRUM-924).
        straddles = mode == "auto" and start <= now < end
        chosen: Mode = "forecast"
        if not straddles:
            chosen = mode if mode != "auto" else _mode_for(start, end, now)
            if chosen == "archived" and end > now:
                raise ConditionsError("an archived request cannot end in the future")
            if chosen == "forecast" and start <= now:
                raise ConditionsError("a forecast request cannot start in the past")
        warnings: list[str] = []
        if straddles:
            warnings.append(
                f"the window spans this moment ({now:%Y-%m-%d %H:%M} UTC): its wind before that "
                "hour is the archive's reconstruction and its wind after it is the forecast, so "
                "the two halves come from different runs of the model"
            )
        return chosen, straddles, warnings

    def _wind(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
        choice: Model | None = None,
    ) -> Wind:
        """The crew's model alone, or HRRR then GFS with a warning when the planner falls back."""
        if choice is not None:
            return self._chosen(choice, latitude, longitude, start, end, mode, now, warnings)
        refused: list[str] = []
        errors: list[ConditionsError] = []
        for model in WIND_MODELS:
            try:
                payload = self.source.wind(
                    model.id, latitude, longitude, start.date(), end.date(), mode
                )
                samples = parse_wind(payload)
            except ConditionsError as error:
                errors.append(error)
                refused.append(f"{model.label}: {error}")
                continue
            if refused:
                warnings.append(f"wind fell back to {model.label} because {'; '.join(refused)}")
            return Wind(provenance=_provenance(model, mode, now, warnings), samples=samples)
        # Every model missed the same recording, so the answer is the coverage, once, rather than
        # each model repeating the whole index (SCRUM-910).
        first = errors[0] if errors and isinstance(errors[0], RecordingMiss) else None
        if first is not None and all(isinstance(error, RecordingMiss) for error in errors):
            raise ConditionsError(
                f"the offline recording covers {first.days} only, and has no wind for "
                f"{latitude:g}, {longitude:g} over {start:%Y-%m-%d %H:%M}–{end:%Y-%m-%d %H:%M} UTC"
            )
        raise ConditionsError("no wind source answered: " + "; ".join(refused))

    def _wind_split(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        now: datetime,
        warnings: list[str],
        choice: Model | None,
    ) -> Wind:
        """The archive up to this moment and the forecast from it, joined into one series.

        Each half keeps the model chain and the fallback warning it earned on its own; the join
        names both sources when they differ, so a reader can see the series changing at the moment.
        """
        before = self._wind(latitude, longitude, start, now, "archived", now, warnings, choice)
        after = self._wind(latitude, longitude, now, end, "forecast", now, warnings, choice)
        source = before.provenance.source
        if source != after.provenance.source:
            source = f"{source} then {after.provenance.source}"
        return Wind(
            provenance=replace(
                after.provenance,
                source=source,
                detail=(
                    f"{after.provenance.detail}; its hours before {now:%H:%M} UTC are the "
                    "archive's reconstruction"
                ),
            ),
            samples=_joined(before.samples, after.samples),
        )

    def _chosen(
        self,
        model: Model,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
    ) -> Wind:
        """One model, asked by name: a refusal says which model could not answer, and why."""
        if mode == "forecast" and model.horizon_hours is not None:
            limit = now + timedelta(hours=model.horizon_hours)
            if end > limit:
                raise ConditionsError(
                    f"{model.label} forecasts {model.horizon_hours:g} h ahead, and this window "
                    f"ends {end:%Y-%m-%d %H:%M} UTC; choose a model that reaches it or shorten "
                    "the window"
                )
        try:
            payload = self.source.wind(
                model.id, latitude, longitude, start.date(), end.date(), mode
            )
            samples = parse_wind(payload)
        except ConditionsError as error:
            raise ConditionsError(
                f"{model.label} was chosen and cannot serve this plan: {error}"
            ) from error
        return Wind(
            provenance=_provenance(model, mode, now, warnings, chosen=True), samples=samples
        )

    def place_current(
        self,
        points: Sequence[tuple[float, float]],
        start: datetime,
        end: datetime,
        *,
        draft_m: float | None = None,
        max_stations: int = MAX_STATIONS,
        warnings: list[str] | None = None,
    ) -> PlaceCurrent:
        """The stations a course can reach, each read at the bin nearest the boat's draft.

        SCRUM-958. A station is fetched once per plan, not once per point, so a course is answered
        from the same handful of series however many marks and steps it has. A station that does
        not answer is named in the warnings and the others still answer.
        """
        notes = warnings if warnings is not None else []
        table = currents.load()
        reach: dict[str, float] = {}
        for latitude, longitude in points:
            for station in table.stations:
                distance = _nearest(station, latitude, longitude)
                if distance <= STATION_RADIUS_NM:
                    reach[station.id] = min(reach.get(station.id, distance), distance)
        if not reach:
            # SCRUM-1368: no station near the course is a warning, not a refusal. The plan runs
            # with zero drift and says so; wind still decides whether a plan can run.
            _note_once(notes, current_unavailable_sentence())
            return PlaceCurrent(places=(), radius_nm=STATION_RADIUS_NM)
        places: list[tuple[Station, tuple[CurrentSample, ...]]] = []
        for station_id, _ in sorted(reach.items(), key=lambda pair: pair[1])[:max_stations]:
            station = table.station(station_id)
            asked = Station(
                station.id,
                station.name,
                station.latitude,
                station.longitude,
                station.bin_for(draft_m).number,
            )
            try:
                payload = self.source.current(asked, start.date(), end.date())
                places.append((asked, parse_currents(payload, asked)))
            except ConditionsError as error:
                notes.append(f"current station {station.name} was skipped: {error}")
        if not places:
            # SCRUM-1368: no station answered for the window, so the plan runs with zero drift.
            _note_once(notes, current_unavailable_sentence())
            return PlaceCurrent(places=(), radius_nm=STATION_RADIUS_NM)
        return PlaceCurrent(places=tuple(places), radius_nm=STATION_RADIUS_NM)

    def _current(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        now: datetime,
        warnings: list[str],
        *,
        points: Sequence[tuple[float, float]],
        draft_m: float | None = None,
    ) -> Current:
        """The stations near the course, blended at the point being read (SCRUM-958).

        The series is one point's hourly current, as before; what changed is that it comes from a
        field sampled here rather than a course-wide average, so a plan reads each pass from the
        station that covers it.
        """
        places = self.place_current(points, start, end, draft_m=draft_m, warnings=warnings)
        blended: list[CurrentSample] = []
        for at in _hours(start, end):
            sample = places.at(latitude, longitude, at)
            if sample is None:
                # SCRUM-1368: a point no station reaches runs with zero drift, not a refusal.
                _note_once(warnings, current_unavailable_sentence())
                sample = CurrentSample(at=at, set_deg=0.0, drift_knots=0.0)
            blended.append(sample)
        near = places.near(latitude, longitude)
        if len(near) == 1:
            warnings.append(
                f"current comes from one station ({near[0][1].name}) because no second "
                f"prediction station is within {STATION_RADIUS_NM:g} nm"
            )
        return Current(
            provenance=self.current_provenance(places, now),
            samples=tuple(blended),
            stations=tuple(station.name for station, _ in places.places),
            places=places,
        )

    def current_provenance(self, places: PlaceCurrent, now: datetime) -> Provenance:
        """Where a current blend came from: the station names and the blending policy."""
        return Provenance(
            source=", ".join(station.name for station, _ in places.places)
            or "no current station in range",
            mode="prediction",
            detail=(
                "harmonic current predictions from NOAA CO-OPS, not measurements; each "
                "station's set is its published mean flood or ebb direction, and the stations "
                f"within {STATION_RADIUS_NM:g} nm of a point are blended as vectors"
            ),
            resolution_km=None,
            retrieved_at=now,
        )

    def _waves(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
    ) -> Waves | None:
        """Waves for the point, or a warning saying why they are not shown. Never planned with."""
        try:
            payload = self.source.waves(latitude, longitude, start.date(), end.date())
            series = _wave_series(payload)
        except ConditionsError as error:
            warnings.append(f"waves are not shown: {error}")
            return None
        # The land cell is a reading of the series, not a parse failure: the hours are kept and
        # the warning says what a flat zero series means (SCRUM-696).
        land = wave_series_warning(series)
        if land is not None:
            warnings.append(f"waves: {land}")
        warnings.append(
            "waves are shown for reference only: the plan does not use them, and this grid is "
            "too coarse to resolve a pass"
        )
        return Waves(
            provenance=Provenance(
                source=WAVE_MODEL.label,
                mode=mode,
                detail="a model wave field on a 0.25° grid, not a measurement at this spot",
                resolution_km=WAVE_MODEL.resolution_km,
                retrieved_at=now,
            ),
            samples=_planner_waves(series),
        )

    def _tide(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        now: datetime,
        warnings: list[str],
    ) -> Tide | None:
        """The nearest tide station's predictions, or nothing when there is none to name."""
        return tide_for(self.source.tide, latitude, longitude, start, end, now, warnings)
