"""A saved plan as a document: the schedule frozen, and what the exports need to render it.

A saved plan keeps the numbers it was computed with (SCRUM-839). Nothing here fetches or
evaluates: `plan_document` writes the evaluation down, `plan_from_document` reads it back, and the
exports render that copy, so a polar edited or a course renamed after the save cannot rewrite a
plan somebody kept. The inputs document carries the same provenance `Run.pins` records, plus the
start, the conditions and their source, the margin, the step and whether the leg was routed.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from app.boat_tuning import tuning_from_inputs
from app.evaluate import (
    DepthPlan,
    DepthPlans,
    Gap,
    LegSailChange,
    Plan,
    PlannedLeg,
    TrackPoint,
    Waypoint,
)
from app.manoeuvres import Manoeuvre
from app.models import SavedPlan
from app.pdf import PlanSource
from app.schemas import PlanLegOut


def plan_document(plan: Plan) -> dict[str, Any]:
    """The schedule as JSON: every leg's numbers, and the line a routed leg was sailed along."""
    return {
        "legs": [
            {
                **PlanLegOut.model_validate(leg).model_dump(mode="json"),
                "points": [
                    {
                        "latitude": point.latitude,
                        "longitude": point.longitude,
                        "arrived_at": point.arrived_at.isoformat(),
                        "heading_deg": point.heading_deg,
                        "twa_deg": point.twa_deg,
                    }
                    for point in leg.points
                ],
            }
            for leg in plan.legs
        ],
        "distance_nm": plan.distance_nm,
        "duration_seconds": plan.duration_seconds,
        "arrived_at": plan.arrived_at.isoformat(),
        "warnings": list(plan.warnings),
        # A saved plan keeps its gaps (SCRUM-1105), so a sheet rendered later still says where
        # the water stopped the boat.
        "gaps": [
            {
                "index": gap.index,
                "from_waypoint": gap.from_waypoint,
                "to_waypoint": gap.to_waypoint,
                "reason": gap.reason,
            }
            for gap in plan.gaps
        ],
        # The planner's waypoints and its depth plans (SCRUM-1420) travel with the schedule.
        "waypoints": waypoints_document(plan.waypoints),
        "depth_plans": depth_plans_document(plan.depth_plans),
    }


def waypoints_document(waypoints: Iterable[Waypoint]) -> list[dict[str, Any]]:
    """The plan's waypoints as JSON (SCRUM-1420): id, position, kind, order and the lock."""
    return [
        {
            "id": waypoint.id,
            "latitude": waypoint.latitude,
            "longitude": waypoint.longitude,
            "kind": waypoint.kind,
            "order": waypoint.order,
            "user_moved": waypoint.user_moved,
        }
        for waypoint in waypoints
    ]


def _track_document(points: Iterable[TrackPoint]) -> list[dict[str, Any]]:
    """A depth plan's track as JSON, the same point shape a leg's routed line uses."""
    return [
        {
            "latitude": point.latitude,
            "longitude": point.longitude,
            "arrived_at": point.arrived_at.isoformat(),
            "heading_deg": point.heading_deg,
            "twa_deg": point.twa_deg,
        }
        for point in points
    ]


def depth_plans_document(depth_plans: DepthPlans) -> dict[str, Any]:
    """The baseline and alternate depth plans as JSON (SCRUM-1420)."""

    def one(depth_plan: DepthPlan | None) -> dict[str, Any] | None:
        if depth_plan is None:
            return None
        return {
            "elapsed_seconds": depth_plan.elapsed_seconds,
            "track": _track_document(depth_plan.track),
            "message": depth_plan.message,
            "warning": depth_plan.warning,
        }

    return {
        "baseline": one(depth_plans.baseline),
        "alternate": one(depth_plans.alternate),
        "shown": depth_plans.shown,
    }


def _waypoints_from_document(document: dict[str, Any]) -> tuple[Waypoint, ...]:
    """The plan's waypoints, read back; a plan saved before SCRUM-1420 holds none."""
    return tuple(
        Waypoint(
            id=str(waypoint["id"]),
            latitude=float(waypoint["latitude"]),
            longitude=float(waypoint["longitude"]),
            kind=str(waypoint["kind"]),
            order=int(waypoint.get("order", 0)),
            user_moved=bool(waypoint.get("user_moved", False)),
        )
        for waypoint in document.get("waypoints", ())
    )


def _depth_plans_from_document(document: dict[str, Any] | None) -> DepthPlans:
    """The depth plans, read back; a plan saved before SCRUM-1420 holds neither."""
    if not document:
        return DepthPlans()

    def one(entry: dict[str, Any] | None) -> DepthPlan | None:
        if not entry:
            return None
        return DepthPlan(
            elapsed_seconds=float(entry["elapsed_seconds"]),
            track=tuple(
                TrackPoint(
                    latitude=float(point["latitude"]),
                    longitude=float(point["longitude"]),
                    arrived_at=datetime.fromisoformat(point["arrived_at"]),
                    heading_deg=(
                        None if point.get("heading_deg") is None else float(point["heading_deg"])
                    ),
                    twa_deg=None if point.get("twa_deg") is None else float(point["twa_deg"]),
                )
                for point in entry.get("track", ())
            ),
            message=entry.get("message"),
            warning=bool(entry.get("warning", False)),
        )

    shown = document.get("shown")
    return DepthPlans(
        baseline=one(document.get("baseline")),
        alternate=one(document.get("alternate")),
        shown=None if shown is None else str(shown),
    )


def plan_from_document(document: dict[str, Any]) -> Plan:
    """The schedule a saved plan holds, rebuilt as the type the exports render."""
    return Plan(
        legs=tuple(_leg_from(leg) for leg in document["legs"]),
        distance_nm=float(document["distance_nm"]),
        duration_seconds=float(document["duration_seconds"]),
        arrived_at=datetime.fromisoformat(document["arrived_at"]),
        # Old saved plans may carry the removed course-provenance warning (SCRUM-1454): it is
        # dropped on read so the warning, sheet and export show no confirmation text.
        warnings=tuple(
            str(warning)
            for warning in document["warnings"]
            if "not verified by the crew" not in str(warning)
        ),
        # A plan saved before SCRUM-1105 holds no gaps, and reads back as one that can be sailed.
        gaps=tuple(
            Gap(
                index=int(gap["index"]),
                from_waypoint=str(gap["from_waypoint"]),
                to_waypoint=str(gap["to_waypoint"]),
                reason=str(gap["reason"]),
            )
            for gap in document.get("gaps", ())
        ),
        waypoints=_waypoints_from_document(document),
        depth_plans=_depth_plans_from_document(document.get("depth_plans")),
    )


def _leg_from(leg: dict[str, Any]) -> PlannedLeg:
    """One leg, with its own warnings and the track points a routed line carries."""
    return PlannedLeg(
        index=int(leg["index"]),
        from_waypoint=str(leg["from_waypoint"]),
        to_waypoint=str(leg["to_waypoint"]),
        from_mark=str(leg["from_mark"]),
        to_mark=str(leg["to_mark"]),
        bearing_deg=float(leg["bearing_deg"]),
        distance_nm=float(leg["distance_nm"]),
        twa_deg=float(leg["twa_deg"]),
        tws_knots=float(leg["tws_knots"]),
        wind_from_deg=float(leg["wind_from_deg"]),
        current_set_deg=float(leg["current_set_deg"]),
        current_drift_knots=float(leg["current_drift_knots"]),
        boat_speed_knots=float(leg["boat_speed_knots"]),
        ground_speed_knots=float(leg["ground_speed_knots"]),
        sail=str(leg["sail"]),
        outside_range=bool(leg["outside_range"]),
        started_at=datetime.fromisoformat(leg["started_at"]),
        arrived_at=datetime.fromisoformat(leg["arrived_at"]),
        warnings=tuple(str(warning) for warning in leg.get("warnings", ())),
        # A plan saved before SCRUM-1105 holds only planned legs.
        state=str(leg.get("state", "planned")),
        # A saved plan from before SCRUM-1103 holds one reading per leg, so its end figures are
        # absent rather than copied from the start.
        end_wind_from_deg=(
            None if leg.get("end_wind_from_deg") is None else float(leg["end_wind_from_deg"])
        ),
        end_tws_knots=None if leg.get("end_tws_knots") is None else float(leg["end_tws_knots"]),
        # A plan saved before SCRUM-1104 chose its sail once per leg, so it holds no mid-leg
        # change and reads back with an empty list.
        sail_changes=tuple(
            LegSailChange(
                sail=str(change["sail"]),
                distance_nm=float(change["distance_nm"]),
                from_seconds=float(change["from_seconds"]),
                latitude=float(change["latitude"]),
                longitude=float(change["longitude"]),
            )
            for change in leg.get("sail_changes", ())
        ),
        # The tacks and gybes the routed line makes (SCRUM-1124). A plan saved before them, or on
        # a track with no heading, reads back with none.
        manoeuvres=tuple(
            Manoeuvre(
                kind=mark["kind"],
                latitude=float(mark["latitude"]),
                longitude=float(mark["longitude"]),
                arrived_at=datetime.fromisoformat(mark["arrived_at"]),
            )
            for mark in leg.get("manoeuvres", ())
        ),
        points=tuple(
            TrackPoint(
                latitude=float(point["latitude"]),
                longitude=float(point["longitude"]),
                arrived_at=datetime.fromisoformat(point["arrived_at"]),
                heading_deg=(
                    None if point.get("heading_deg") is None else float(point["heading_deg"])
                ),
                twa_deg=None if point.get("twa_deg") is None else float(point["twa_deg"]),
            )
            for point in leg.get("points", ())
        ),
    )


def mark_rows(inputs: dict[str, Any]) -> list[tuple[str, float, float]]:
    """The course's marks as the exports name them: label source, latitude, longitude."""
    return [
        (str(mark["name"]), float(mark["latitude"]), float(mark["longitude"]))
        for mark in inputs["marks"]
    ]


def sheet_source(inputs: dict[str, Any], *, generated_at: datetime) -> PlanSource:
    """What the PDF's sheet prints about where the numbers came from, read from the snapshot.

    A saved plan's sheet is a rendering of the plan's own records, not of today's database: the
    polar name, the course version and the conditions belong to the save, not to whatever the boat
    or the course says now.
    """
    pins = inputs["pins"]
    boat = pins["boat"]
    polars = pins["polars"]
    course = pins["course"]
    conditions = inputs["conditions"]
    source = inputs.get("conditions_source")
    request = inputs.get("request") or {}
    # The tuning values the plan was frozen with; an old plan that lacks them reads as 1.00,
    # 0.02 and penalties 0/0 and is never rewritten (SCRUM-1206).
    tuning = tuning_from_inputs(inputs)
    return PlanSource(
        boat_name=str(boat["name"]),
        boat_dimensions=str(inputs["boat_dimensions"]),
        course_name=str(inputs["course_name"]),
        course_version=int(course["version"]),
        polar_name=str(polars["name"]),
        polar_source=str(polars["source"]),
        polar_confidence=str(polars["confidence"]),
        wind_from_deg=float(conditions["wind_from_deg"]),
        wind_knots=float(conditions["wind_knots"]),
        current_set_deg=float(conditions["current_set_deg"]),
        current_drift_knots=float(conditions["current_drift_knots"]),
        time_zone=str(inputs["time_zone"]),
        change_margin=tuning.change_margin,
        adjustment_factor=tuning.adjustment_factor,
        sail_change_penalty_seconds=tuning.sail_change_penalty_seconds,
        tack_gybe_penalty_seconds=tuning.tack_gybe_penalty_seconds,
        generated_at=generated_at,
        rounding=tuple(mark.get("rounding") for mark in inputs["marks"]),
        conditions_source=None if source is None else str(source["source"]),
        conditions_mode=None if source is None else str(source["mode"]),
        conditions_detail=None if source is None else source.get("detail"),
        conditions_retrieved_at=(
            None
            if source is None or source.get("retrieved_at") is None
            else datetime.fromisoformat(source["retrieved_at"])
        ),
        # The data date is the model's, kept as posted; absent, the sheet says so (SCRUM-1106).
        conditions_model_run_at=(
            None
            if source is None or source.get("model_run_at") is None
            else datetime.fromisoformat(source["model_run_at"])
        ),
        conditions_resolution_km=None if source is None else source.get("resolution_km"),
        conditions_per_leg=request.get("conditions_series") is not None,
    )


def summary(saved: SavedPlan) -> dict[str, Any]:
    """One row for the list: enough to choose a plan without reading its schedule."""
    document = saved.plan
    inputs = saved.inputs
    return {
        "id": saved.id,
        "leg_id": saved.leg_id,
        "name": saved.name,
        "created_at": saved.created_at,
        "starts_at": datetime.fromisoformat(inputs["request"]["starts_at"]),
        "legs": len(document["legs"]),
        "distance_nm": float(document["distance_nm"]),
        "duration_seconds": float(document["duration_seconds"]),
        "arrived_at": datetime.fromisoformat(document["arrived_at"]),
        "warnings": len(document["warnings"]),
    }
