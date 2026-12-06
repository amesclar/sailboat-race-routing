"""The capped API path: PDFs in, the same SI/NOR document out.

The paste-in path costs nothing and always works; this path costs money and can be capped, which is
why it is built to fail in a way a crew can act on. Two caps govern it — a per-call limit on the
tokens one document may cost, and a monthly limit on the whole month — and both refuse *before* the
call is made, naming the cap and pointing at the paste-in path that still works.

A race is paid for once: the PDFs are hashed and the validated document is cached under that
hash, so a second import of the same documents makes no second call. The cache row also carries
the tokens each call used, which is what the monthly cap sums; the entries are an estimate when the
provider does not report usage, and the docs say so.

Nothing here creates a course. It returns the same validated `SiNorDocument` a chat would produce,
and the workspace posts that to the existing import route: one importer, one contract, so the two
paths cannot drift apart.

The key never leaves the server. It is read from the environment, never returned, never logged, and
`/health` reports only whether one is configured.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from pypdf import PdfReader
from sqlalchemy import JSON, DateTime, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from app.config import Settings
from app.db import session_scope
from app.intake import SiNorDocument
from app.models import Base, utcnow

# The prompt is the one documented in `docs/si-nor-intake.md`; `test_extract.py` fails when the two
# drift, and `apps/web/src/IntakePanel.tsx` carries the same text for the paste-in pane.
PROMPT = """\
You are extracting race course data from a Notice of Race (NOR) and Sailing Instructions (SI) for a
sailboat race, for a route planner that cannot read prose.

Rules for your answer:
- Use only the attached documents. Do not use general knowledge of the venue or the race.
- Answer all ten questions. If a document does not say, use null and add that question number to
  "unanswered". Never guess a coordinate, a rounding side or a time.
- For every answer, name the document and the section it came from in "source".
- Copy coordinates exactly as printed into "coordinate_as_written", and also give decimal degrees in
  WGS84. If the printed value is degrees and decimal minutes, convert it and keep the original
  string. Latitude is negative south of the equator, longitude negative west of Greenwich.
- Give times as 24-hour local time with the event's time zone named separately.
- If the documents describe more than one course, return every course and say which divisions sail
  which one. Do not merge them.
- Return one JSON object only. No prose before or after it, no Markdown code fence, no comments.

The ten questions:
1. Event: name, organizing club, venue, race date or dates, and time zone.
2. Divisions: which classes, rating systems (ORC, PHRF, one design) or fleets race, and the warning
   or start time of each.
3. Starting line: location, the marks or boats at each end, and the start procedure.
4. Course: the ordered list of marks for each course, with each mark's name, position and rounding
   side (leave to port or starboard). Say whether the course is fixed or chosen by signal on the
   day, and which divisions sail which course.
5. Finish line: location and the marks or boats at each end.
6. Changes: shortened-course rules, alternate courses and how a change is signalled.
7. Restricted areas: prohibited zones, traffic separation schemes, shoals, obstructions and any area
   the fleet must avoid, with a boundary where one is given.
8. Time limits: finish deadline, mark-rounding time limits and the scoring method.
9. Rules that affect routing: engine use, tide or current gates, mandatory waypoints and anything
   that limits where boats may sail.
10. Conflicts: amendments, addenda, and any place where the NOR and SI disagree, with which takes
   precedence.

Return exactly this object, with every key present: follow the JSON template printed in
docs/si-nor-intake.md — schema_version, event, divisions, start_line, courses (each with legs,
rounding and source), finish_line, restricted_areas, time_limits, routing_rules, conflicts,
unanswered.
"""


class ExtractionRefused(Exception):
    """A refusal with the HTTP status the route should answer with, and a sentence for the crew."""

    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class TransportRequest:
    """One provider call: the fixed prompt, the document text, and how much output to allow."""

    model: str
    prompt: str
    document_text: str
    max_output_tokens: int


@dataclass(frozen=True)
class TransportReply:
    """What a provider answered, and what it says the call cost when it says anything."""

    text: str
    tokens: int | None = None


Transport = Callable[[TransportRequest], TransportReply]


@dataclass(frozen=True)
class Extraction:
    """One extraction, cached or fresh, with what it cost and which model produced it."""

    document: SiNorDocument
    cached: bool
    tokens: int
    model: str
    document_hash: str


class ExtractionCache(Base):
    """A document hash, the object it produced, and what that call cost.

    The hash is the cache key, so the same NOR and SI are never paid for twice; `tokens` is also
    what the monthly cap sums, which is why it is stored rather than only reported.
    """

    __tablename__ = "extraction_cache"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_hash: Mapped[str] = mapped_column(String(64), unique=True)
    document: Mapped[dict[str, Any]] = mapped_column(JSON)
    model: Mapped[str] = mapped_column(String(120))
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def estimate_tokens(text: str) -> int:
    """A deliberately crude token estimate: four characters per token, rounded up.

    It is used only for the caps, so an estimate that runs slightly high is the safe direction: it
    refuses a call that might exceed the cap instead of spending past it. When the provider reports
    its own usage, that number is what is recorded and summed.
    """
    return math.ceil(len(text) / 4)


def document_hash(documents: Iterable[bytes]) -> str:
    """The cache key: a sha256 over each page, length-prefixed so two files cannot collide."""
    digest = hashlib.sha256()
    for content in documents:
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def pdf_text(content: bytes, index: int) -> str:
    """The text layer of one PDF, or a refusal naming the document that has none."""
    try:
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as error:  # pypdf raises its own errors for anything that is not a PDF
        raise ExtractionRefused(
            f"document {index} could not be read as a PDF ({error}); the paste-in path still works"
        ) from error


def parse_document(reply: str) -> SiNorDocument:
    """The validated object a provider returned, or a refusal naming what the contract rejected."""
    try:
        payload = json.loads(reply.strip())
    except json.JSONDecodeError as error:
        raise ExtractionRefused(
            f"the extraction service did not return JSON ({error}); use the paste-in path and edit "
            "the answer by hand",
            502,
        ) from error
    try:
        return SiNorDocument.model_validate(payload)
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"]) or "document"
        raise ExtractionRefused(
            f"the extraction service returned an object the contract refuses at {where}: "
            f"{first['msg']}; the paste-in path lets a person fix it",
            502,
        ) from error


def urllib_transport(key: str, url: str, *, timeout: float = 120.0) -> Transport:
    """The live provider call, built from configuration and never from the browser.

    It is a closure rather than a method so the tests can hand the service a fake and this code path
    stays a single covered function: `urlopen` is patched in `test_extract.py`, and no test reaches
    the network.
    """

    def send(request: TransportRequest) -> TransportReply:
        body = json.dumps(
            {
                "model": request.model,
                "max_tokens": request.max_output_tokens,
                "messages": [
                    {
                        "role": "user",
                        "content": f"{request.prompt}\n\n---\n\n{request.document_text}",
                    }
                ],
            }
        ).encode()
        http = urllib.request.Request(
            url,
            data=body,
            headers={"content-type": "application/json", "authorization": f"Bearer {key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(http, timeout=timeout) as response:  # noqa: S310 (config)
                payload = json.loads(response.read().decode())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise ExtractionRefused(
                f"the extraction service could not be reached ({error}); the paste-in path still "
                "works",
                502,
            ) from error
        try:
            text = payload["choices"][0]["message"]["content"]
            used = payload.get("usage", {}).get("total_tokens")
        except (KeyError, IndexError, TypeError) as error:
            raise ExtractionRefused(
                "the extraction service answered in an unexpected shape; the paste-in path still "
                "works",
                502,
            ) from error
        return TransportReply(text=str(text), tokens=int(used) if used is not None else None)

    return send


class ExtractionService:
    """The caps, the cache and the provider call, in the order a request meets them."""

    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        transport: Transport | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._transport = transport
        self._clock = clock

    def _provider(self) -> tuple[Transport, str]:
        """The transport and the model, refusing until the three settings are present."""
        settings = self._settings
        key, url, model = (
            settings.extraction_api_key,
            settings.extraction_api_url,
            settings.extraction_model,
        )
        if key is None or url is None or model is None:
            raise ExtractionRefused(
                "no extraction key is configured (EXTRACTION_API_KEY, EXTRACTION_API_URL, "
                "EXTRACTION_MODEL); use the paste-in path",
                503,
            )
        if self._transport is None:
            self._transport = urllib_transport(key, url)
        return self._transport, model

    def extract(self, documents: list[bytes]) -> Extraction:
        """The document for these PDFs, from the cache when they have been seen, else one call."""
        transport, model = self._provider()
        settings = self._settings
        digest = document_hash(documents)
        now = self._clock()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        with session_scope(self._sessions) as session:
            cached = session.scalar(
                select(ExtractionCache).where(ExtractionCache.document_hash == digest)
            )
            if cached is not None:
                return Extraction(
                    document=SiNorDocument.model_validate(cached.document),
                    cached=True,
                    tokens=0,
                    model=cached.model,
                    document_hash=digest,
                )
            text = "\n".join(pdf_text(content, index) for index, content in enumerate(documents))
            if not text.strip():
                raise ExtractionRefused(
                    "the PDFs carry no extractable text, so this is a scan: OCR is out of "
                    "scope for this path — paste the documents into a chat instead"
                )
            prompt_tokens = estimate_tokens(PROMPT) + estimate_tokens(text)
            wanted = prompt_tokens + settings.extraction_max_output_tokens
            if wanted > settings.extraction_max_run_tokens:
                raise ExtractionRefused(
                    f"this document is about {wanted} tokens, over the per-call cap of "
                    f"{settings.extraction_max_run_tokens} (EXTRACTION_MAX_RUN_TOKENS); the "
                    "paste-in path has no cap"
                )
            spent = session.scalar(
                select(func.coalesce(func.sum(ExtractionCache.tokens), 0)).where(
                    ExtractionCache.created_at >= month_start
                )
            )
            spent = int(spent or 0)
            if spent + wanted > settings.extraction_month_tokens:
                raise ExtractionRefused(
                    f"the monthly extraction cap of {settings.extraction_month_tokens} tokens "
                    f"(EXTRACTION_MONTH_TOKENS) is reached: {spent} used since "
                    f"{month_start:%Y-%m-%d}; the paste-in path still works",
                    429,
                )
            reply = transport(
                TransportRequest(
                    model=model,
                    prompt=PROMPT,
                    document_text=text,
                    max_output_tokens=settings.extraction_max_output_tokens,
                )
            )
            document = parse_document(reply.text)
            tokens = (
                reply.tokens
                if reply.tokens is not None
                else prompt_tokens + estimate_tokens(reply.text)
            )
            if tokens > settings.extraction_max_run_tokens:
                raise ExtractionRefused(
                    f"the call used {tokens} tokens, over the per-call cap of "
                    f"{settings.extraction_max_run_tokens} (EXTRACTION_MAX_RUN_TOKENS); nothing "
                    "was cached, so use the paste-in path for this document"
                )
            session.add(
                ExtractionCache(
                    document_hash=digest,
                    document=document.model_dump(mode="json"),
                    model=model,
                    tokens=tokens,
                    created_at=now,
                )
            )
            return Extraction(
                document=document,
                cached=False,
                tokens=tokens,
                model=model,
                document_hash=digest,
            )
