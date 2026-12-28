"""The API's contract, pinned: every path and every model name (SCRUM-999).

The models moved into `*_schemas` modules, and the document is the thing a client reads. This case
fails on a renamed path or a model that quietly leaves the document, which a compile error inside
the API cannot catch. The build stamp in `info.version` is not pinned: it changes with every commit.
"""

from fastapi.testclient import TestClient

from app.main import create_app

PATHS = [
    "/api/feedback",
    "/health",
    "/v1/boat-types",
    "/v1/boat-types/{type_id}",
    "/v1/boat-types/{type_id}/polar-sets",
    "/v1/boat-types/{type_id}/polar-sets/import",
    "/v1/boats",
    "/v1/boats/{boat_id}",
    "/v1/boats/{boat_id}/polar-sets",
    "/v1/boats/{boat_id}/polar-sets/estimate",
    "/v1/boats/{boat_id}/polar-sets/import",
    "/v1/boats/{boat_id}/polar-sets/{polar_set_id}/speed",
    "/v1/boats/{boat_id}/sails",
    "/v1/boats/{boat_id}/sails/order",
    "/v1/boats/{boat_id}/sails/{sail_id}",
    "/v1/chart/tiles/{source}/{z}/{x}/{y}.png",
    "/v1/conditions",
    "/v1/courses/{course_id}",
    "/v1/courses/{course_id}/confirm",
    "/v1/depth",
    "/v1/depth/recordings",
    "/v1/depth/recordings/{job_id}",
    "/v1/documents/extract",
    "/v1/events",
    "/v1/forecast-models",
    "/v1/legs/{leg_id}/courses",
    "/v1/legs/{leg_id}/courses/import",
    "/v1/legs/{leg_id}/plans",
    "/v1/legs/{leg_id}/plans.csv",
    "/v1/legs/{leg_id}/plans.pdf",
    "/v1/legs/{leg_id}/plans/gpx",
    "/v1/legs/{leg_id}/plans/saved",
    "/v1/legs/{leg_id}/routes",
    "/v1/legs/{leg_id}/routes/gpx",
    "/v1/legs/{leg_id}/runs/import",
    "/v1/legs/{leg_id}/validation",
    "/v1/map/google-session",
    "/v1/place-lookup",
    "/v1/places",
    "/v1/places/{place_id}",
    "/v1/polar-sets/sample",
    "/v1/polar-sets/{polar_set_id}",
    "/v1/runs",
    "/v1/runs/{run_id}",
    "/v1/runs/{run_id}/export",
    "/v1/saved-plans/{saved_id}",
    "/v1/saved-plans/{saved_id}/csv",
    "/v1/saved-plans/{saved_id}/gpx",
    "/v1/saved-plans/{saved_id}/pdf",
    "/v1/water-coverage",
]

MODELS = [
    "AnchorOut",
    "BoatIn",
    "BoatOut",
    "BoatPatch",
    "BoatTypeIn",
    "BoatTypeOut",
    "BoxOut",
    "CheckedAgainstOut",
    "ConditionsIn",
    "ConditionsOut",
    "ConditionsSeriesIn",
    "ConditionsSourceIn",
    "CourseConfirmIn",
    "CourseImportOut",
    "CourseIn",
    "CourseOut",
    "CurrentOut",
    "CurrentSampleOut",
    "DepthOut",
    "DepthPlanOut",
    "DepthPlansOut",
    "EventIn",
    "EventOut",
    "ExtractionIn",
    "ExtractionOut",
    "FeedbackResponse",
    "FindingOut",
    "ForecastModelOut",
    "HTTPValidationError",
    "HardWaypointIn",
    "ImportedMarkOut",
    "IntakeConflict",
    "IntakeCourse",
    "IntakeDivision",
    "IntakeEnd",
    "IntakeEvent",
    "IntakeLeg",
    "IntakeLine",
    "IntakeRestrictedArea",
    "IntakeRule",
    "IntakeTimeLimits",
    "LegIn",
    "LegOut",
    "LegSailChangeOut",
    "LineIn",
    "ManoeuvreOut",
    "MarkIn",
    "MarkOut",
    "PlaceIn",
    "PlaceLookupOut",
    "PlaceOut",
    "PlacePatch",
    "PlanGapOut",
    "PlanIn",
    "PlanLegOut",
    "PlanOut",
    "PolarEstimateIn",
    "PolarImportIn",
    "PolarPointIn",
    "PolarPointOut",
    "PolarSetIn",
    "PolarSetOut",
    "PolarSpeedOut",
    "PolarTableIn",
    "PositionIn",
    "ProvenanceOut",
    "RecordingIn",
    "RecordingOut",
    "RouteGpxIn",
    "RouteIn",
    "RouteLegOut",
    "RouteOut",
    "RoutePointOut",
    "RouteRunOut",
    "RunDocument",
    "RunIn",
    "RunOut",
    "SailIn",
    "SailOrder",
    "SailOut",
    "SailRuleIn",
    "SavedPlanDocument",
    "SavedPlanIn",
    "SavedPlanLegOut",
    "SavedPlanOut",
    "SavedPlanPatch",
    "SavedPlanSummaryOut",
    "SavedTrackPointOut",
    "SiNorDocument",
    "SiNorImport",
    "TideOut",
    "TideSampleOut",
    "UnplaceableIn",
    "ValidationError",
    "ValidationIn",
    "ValidationOut",
    "WaterCoverageIn",
    "WaterCoverageOut",
    "WaveSampleOut",
    "WavesOut",
    "WaypointOut",
    "WindOut",
    "WindSampleOut",
]


def test_the_document_lists_exactly_the_paths_and_models_the_api_has() -> None:
    document = TestClient(create_app()).get("/openapi.json").json()

    paths = sorted(document["paths"])
    assert paths == PATHS, f"first difference: {_first_difference(paths, PATHS)}"

    models = sorted(document["components"]["schemas"])
    assert models == MODELS, f"first difference: {_first_difference(models, MODELS)}"


def _first_difference(found: list[str], pinned: list[str]) -> str:
    """The first name that is missing or extra, or the two lists when they only reorder."""
    for left, right in zip(found, pinned, strict=False):
        if left != right:
            return f"{left!r} where {right!r} was expected"
    if len(found) > len(pinned):
        return f"extra {found[len(pinned)]!r}"
    if len(pinned) > len(found):
        return f"missing {pinned[len(found)]!r}"
    return "none"
