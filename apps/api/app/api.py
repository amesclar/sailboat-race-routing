"""The JSON API: boats, their inventory and polars, events, courses and pinned runs.

Every route works inside one transaction (`get_session`), and every route that names more than one
object checks the relation between them: a polar set must belong to the boat being planned, a
course must belong to the leg being planned. A payload that names something it does not own is
refused with 409 rather than quietly used.

The routes are grouped by resource in their own modules (SCRUM-993). This module joins them under
the one prefix, so `main.py` mounts one router and `/openapi.json` keeps the paths it had.
"""

from fastapi import APIRouter

from app.boats_api import router as boats_router
from app.conditions_api import router as conditions_router
from app.courses_api import router as courses_router
from app.places_api import router as places_router
from app.plans_api import router as plans_router
from app.polars_api import router as polars_router
from app.runs_api import router as runs_router

router = APIRouter(prefix="/v1", tags=["race planning"])
for part in (
    boats_router,
    polars_router,
    conditions_router,
    places_router,
    courses_router,
    runs_router,
    plans_router,
):
    router.include_router(part)
