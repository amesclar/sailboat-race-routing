"""The capped extraction path: the cache, the two caps, the refusals and the one route.

No test here reaches the network. The live transport is exercised by patching `urlopen`, so its
body, its headers and its error handling are covered without a provider call, and the service is
given a fake transport everywhere else.
"""

from __future__ import annotations

import base64
import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas as pdf_canvas
from sqlalchemy.orm import Session, sessionmaker

from app import db
from app.config import DEFAULT_MAX_RUN_TOKENS, Settings
from app.extract import (
    PROMPT,
    ExtractionCache,
    ExtractionRefused,
    ExtractionService,
    TransportReply,
    TransportRequest,
    document_hash,
    estimate_tokens,
    parse_document,
    pdf_text,
    urllib_transport,
)
from app.extract_api import MAX_DOCUMENT_CHARS
from app.intake import SiNorDocument
from app.main import create_app
from app.models import Base

DOCS = Path(__file__).resolve().parents[3] / "docs"
CLOCK = lambda: datetime(2026, 12, 5, 12, tzinfo=UTC)  # noqa: E731 (a fixture-free fixed clock)


def _document() -> dict[str, Any]:
    """The smallest object the contract accepts: one course, one placed mark."""
    return {
        "schema_version": "1.0",
        "event": {"name": "Winter Vashon", "venue": "Puget Sound"},
        "start_line": {"description": "Committee boat and pin"},
        "courses": [
            {
                "id": "winter-vashon",
                "legs": [
                    {
                        "order": 1,
                        "mark": "Start",
                        "lat": 47.3,
                        "lon": -122.5,
                        "rounding": "port",
                        "source": "SI 7.1: the start is between the committee boat and the pin.",
                    }
                ],
            }
        ],
        "finish_line": {"description": "Committee boat and pin"},
        "time_limits": {},
    }


def _pdf(text: str) -> bytes:
    """A one-page PDF with a text layer; empty text is a page with nothing to extract."""
    buffer = io.BytesIO()
    page = pdf_canvas.Canvas(buffer)
    if text:
        page.drawString(72, 720, text)
    page.showPage()
    page.save()
    return buffer.getvalue()


# Rendered once: reportlab stamps each render with its own creation date and document id, so two
# renders of the same words are two different files, and the cache is keyed on the bytes.
NOTICE = _pdf("Notice of Race and Sailing Instructions")
BLANK = _pdf("")


def _settings(
    *,
    key: str | None = "test-key",
    url: str | None = "https://provider.test/v1/chat",
    model: str | None = "small-model",
    max_run: int = DEFAULT_MAX_RUN_TOKENS,
    month: int = 300_000,
) -> Settings:
    return Settings(
        environment="test",
        extraction_api_key=key,
        extraction_api_url=url,
        extraction_model=model,
        extraction_max_run_tokens=max_run,
        extraction_month_tokens=month,
    )


class _FakeTransport:
    """A provider that answers from a fixed reply and records what it was asked."""

    def __init__(self, reply: TransportReply) -> None:
        self.reply = reply
        self.calls: list[TransportRequest] = []

    def __call__(self, request: TransportRequest) -> TransportReply:
        self.calls.append(request)
        return self.reply


def _factory() -> sessionmaker[Session]:
    engine = db.build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return db.build_session_factory(engine)


def _answered(tokens: int | None = None) -> _FakeTransport:
    return _FakeTransport(TransportReply(text=json.dumps(_document()), tokens=tokens))


def _seed(factory: sessionmaker[Session], tokens: int, created_at: datetime) -> None:
    with db.session_scope(factory) as session:
        session.add(
            ExtractionCache(
                document_hash="0" * 64,
                document=_document(),
                model="small-model",
                tokens=tokens,
                created_at=created_at,
            )
        )


def test_the_prompt_is_the_documented_one() -> None:
    """The API sends the prompt the contract page prints, not a copy that has drifted from it.

    The page continues past the prompt with the JSON template the model is asked to fill in, so the
    API's copy is the documented opening plus one sentence pointing at that template; a change to
    the shared words on either side fails here.
    """
    page = (DOCS / "si-nor-intake.md").read_text()
    start = page.index("```text\n", page.index("## The prompt")) + len("```text\n")
    documented = page[start : page.index("\n```", start)].split()
    recorded = PROMPT.split()

    # The page ends the shared words with "with every key present:" and then prints the template the
    # model fills in; the API's copy says where to find it instead of repeating it.
    shared = documented.index("present:") + 1
    assert recorded[:shared] == documented[:shared]
    assert "JSON template" in PROMPT


def test_a_pdf_is_read_and_the_second_import_makes_no_call() -> None:
    """Same documents, one call: the hash caches the object and reports the hit."""
    factory = _factory()
    transport = _answered(tokens=1234)
    service = ExtractionService(factory, _settings(), transport, clock=CLOCK)

    first = service.extract([NOTICE])
    second = service.extract([NOTICE])

    assert first.cached is False
    assert first.tokens == 1234
    assert first.model == "small-model"
    assert second.cached is True
    assert second.tokens == 0
    assert second.document == first.document
    assert len(transport.calls) == 1


def test_the_hash_separates_two_files_from_their_concatenation() -> None:
    """Each page is length-prefixed, so `a` + `b` is never the same key as `ab`."""
    assert document_hash([b"a", b"b"]) != document_hash([b"ab"])
    assert document_hash([b"a", b"b"]) == document_hash([b"a", b"b"])


def test_tokens_are_estimated_from_the_character_count() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2


def test_a_file_that_is_not_a_pdf_is_refused_by_its_index() -> None:
    with pytest.raises(ExtractionRefused) as refused:
        pdf_text(b"not a pdf at all", 1)
    assert "document 1" in str(refused.value)
    assert refused.value.status == 422


def test_a_scan_is_refused_rather_than_sent_to_the_provider() -> None:
    """A page with no text layer is the case OCR would fix, and OCR is out of scope."""
    transport = _answered()
    service = ExtractionService(_factory(), _settings(), transport, clock=CLOCK)

    with pytest.raises(ExtractionRefused) as refused:
        service.extract([BLANK])

    assert "OCR is out of" in str(refused.value)
    assert transport.calls == []


def test_the_per_call_cap_refuses_before_any_call_is_made() -> None:
    transport = _answered()
    service = ExtractionService(_factory(), _settings(max_run=500), transport, clock=CLOCK)

    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])

    assert "EXTRACTION_MAX_RUN_TOKENS" in str(refused.value)
    assert "paste-in" in str(refused.value)
    assert refused.value.status == 422
    assert transport.calls == []


def test_the_monthly_cap_refuses_and_points_at_the_paste_in_path() -> None:
    factory = _factory()
    month_cap = 5_000
    _seed(factory, tokens=month_cap - 1, created_at=datetime(2026, 12, 2, 9, tzinfo=UTC))
    transport = _answered()
    service = ExtractionService(factory, _settings(month=month_cap), transport, clock=CLOCK)

    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])

    assert "EXTRACTION_MONTH_TOKENS" in str(refused.value)
    assert "2026-12-01" in str(refused.value)
    assert refused.value.status == 429
    assert transport.calls == []


def test_last_months_spend_does_not_count_against_this_month() -> None:
    """The cap is per UTC calendar month, so a busy November does not refuse a December race."""
    factory = _factory()
    _seed(factory, tokens=1_000_000, created_at=datetime(2026, 11, 20, 9, tzinfo=UTC))
    transport = _answered(tokens=100)
    service = ExtractionService(factory, _settings(month=5_000), transport, clock=CLOCK)

    extraction = service.extract([NOTICE])

    assert extraction.cached is False
    assert len(transport.calls) == 1


def test_without_a_key_the_path_refuses_and_names_the_settings() -> None:
    transport = _answered()
    service = ExtractionService(_factory(), _settings(key=None), transport, clock=CLOCK)

    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])

    assert refused.value.status == 503
    assert "EXTRACTION_API_KEY" in str(refused.value)
    assert "paste-in" in str(refused.value)
    assert transport.calls == []


def test_an_answer_that_is_not_json_is_refused() -> None:
    service = ExtractionService(
        _factory(), _settings(), _FakeTransport(TransportReply("not json")), clock=CLOCK
    )
    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])
    assert refused.value.status == 502
    assert "paste-in" in str(refused.value)


def test_an_answer_the_contract_refuses_names_the_field() -> None:
    service = ExtractionService(
        _factory(),
        _settings(),
        _FakeTransport(TransportReply(json.dumps({"schema_version": "2.0"}))),
        clock=CLOCK,
    )
    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])
    assert refused.value.status == 502
    assert "schema_version" in str(refused.value)


def test_the_provider_usage_is_what_is_recorded() -> None:
    """Cost comes from the provider's own count when it reports one, and is what the month sums."""
    factory = _factory()
    service = ExtractionService(factory, _settings(), _answered(tokens=4321), clock=CLOCK)

    service.extract([NOTICE])

    with db.session_scope(factory) as session:
        row = session.query(ExtractionCache).one()
        assert row.tokens == 4321


def test_a_provider_that_reports_no_usage_is_estimated() -> None:
    factory = _factory()
    service = ExtractionService(factory, _settings(), _answered(), clock=CLOCK)

    extraction = service.extract([NOTICE])

    assert extraction.tokens > 0
    with db.session_scope(factory) as session:
        assert session.query(ExtractionCache).one().tokens == extraction.tokens


def test_a_call_that_ends_over_the_cap_is_not_cached() -> None:
    """The pre-call estimate can be beaten by a chatty model; that answer is refused, not stored."""
    factory = _factory()
    transport = _answered(tokens=9_000)
    service = ExtractionService(factory, _settings(max_run=5_000), transport, clock=CLOCK)

    with pytest.raises(ExtractionRefused) as refused:
        service.extract([NOTICE])

    assert "9,000" in str(refused.value) or "9000" in str(refused.value)
    with db.session_scope(factory) as session:
        assert session.query(ExtractionCache).all() == []


class _Response:
    """The bit of an `http.client` response the transport reads."""

    def __init__(self, payload: object) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode()

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_: object) -> None:
        return None


def _patch_urlopen(
    monkeypatch: pytest.MonkeyPatch, handler: Callable[[urllib.request.Request], _Response]
) -> list[urllib.request.Request]:
    sent: list[urllib.request.Request] = []

    def fake(request: urllib.request.Request, timeout: float | None = None) -> _Response:
        sent.append(request)
        return handler(request)

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    return sent


def test_the_live_transport_sends_the_prompt_and_reads_the_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = _patch_urlopen(
        monkeypatch,
        lambda _: _Response(
            {
                "choices": [{"message": {"content": json.dumps(_document())}}],
                "usage": {"total_tokens": 321},
            }
        ),
    )
    send = urllib_transport("secret-key", "https://provider.test/v1/chat")

    reply = send(
        TransportRequest(
            model="small-model", prompt="the prompt", document_text="the text", max_output_tokens=99
        )
    )

    assert reply.tokens == 321
    assert json.loads(reply.text)["schema_version"] == "1.0"
    assert len(sent) == 1
    body = sent[0].data
    assert isinstance(body, bytes)
    posted = json.loads(body.decode())
    assert posted["model"] == "small-model"
    assert posted["max_tokens"] == 99
    assert "the prompt" in posted["messages"][0]["content"]
    assert "the text" in posted["messages"][0]["content"]
    headers = {name.lower(): value for name, value in sent[0].headers.items()}
    assert headers["authorization"] == "Bearer secret-key"
    assert headers["content-type"] == "application/json"


def test_the_live_transport_reports_a_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_: urllib.request.Request) -> _Response:
        raise urllib.error.URLError("connection refused")

    _patch_urlopen(monkeypatch, refuse)
    send = urllib_transport("secret-key", "https://provider.test/v1/chat")

    with pytest.raises(ExtractionRefused) as refused:
        send(TransportRequest(model="m", prompt="p", document_text="t", max_output_tokens=1))
    assert refused.value.status == 502
    assert "paste-in" in str(refused.value)


def test_the_live_transport_reports_an_unexpected_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_urlopen(monkeypatch, lambda _: _Response({"choices": []}))
    send = urllib_transport("secret-key", "https://provider.test/v1/chat")

    with pytest.raises(ExtractionRefused) as refused:
        send(TransportRequest(model="m", prompt="p", document_text="t", max_output_tokens=1))
    assert refused.value.status == 502


def test_the_service_builds_the_live_transport_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no fake injected, the service builds the configured transport and reuses it."""
    _patch_urlopen(
        monkeypatch,
        lambda _: _Response({"choices": [{"message": {"content": json.dumps(_document())}}]}),
    )
    service = ExtractionService(_factory(), _settings(), clock=CLOCK)

    service.extract([NOTICE])
    cached = service.extract([NOTICE])

    assert cached.cached is True


def test_parse_document_returns_the_validated_object() -> None:
    document = parse_document(json.dumps(_document()))
    assert isinstance(document, SiNorDocument)
    assert document.courses[0].legs[0].mark == "Start"


@contextmanager
def _client(settings: Settings, transport: _FakeTransport) -> Iterator[TestClient]:
    application = create_app(settings, url="sqlite:///:memory:")
    application.state.extraction = ExtractionService(
        application.state.session_factory, settings, transport, clock=CLOCK
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _post(client: TestClient, documents: list[str]) -> httpx.Response:
    posted: httpx.Response = client.post("/v1/documents/extract", json={"documents": documents})
    return posted


def test_the_route_returns_the_document_and_what_it_cost() -> None:
    with _client(_settings(), _answered(tokens=777)) as client:
        response = _post(client, [base64.b64encode(NOTICE).decode()])

    assert response.status_code == 201
    body = response.json()
    assert body["document"]["schema_version"] == "1.0"
    assert body["document"]["courses"][0]["legs"][0]["mark"] == "Start"
    assert body["cached"] is False
    assert body["tokens"] == 777
    assert body["model"] == "small-model"
    assert len(body["document_hash"]) == 64


def test_the_route_refuses_base64_it_cannot_decode() -> None:
    with _client(_settings(), _answered()) as client:
        response = _post(client, ["not base64!!"])
    assert response.status_code == 422
    assert "documents[0]" in response.json()["detail"]


def test_the_route_refuses_a_document_over_its_size_limit() -> None:
    with _client(_settings(), _answered()) as client:
        response = _post(client, ["A" * (MAX_DOCUMENT_CHARS + 1)])
    assert response.status_code == 422
    assert "base64 characters" in response.json()["detail"]


def test_the_route_answers_with_the_caps_status() -> None:
    with _client(_settings(max_run=500), _answered()) as client:
        response = _post(client, [base64.b64encode(NOTICE).decode()])
    assert response.status_code == 422
    assert "EXTRACTION_MAX_RUN_TOKENS" in response.json()["detail"]


def test_the_route_answers_429_when_the_month_is_spent() -> None:
    settings = _settings(month=5_000)
    application = create_app(settings, url="sqlite:///:memory:")
    _seed(
        application.state.session_factory,
        tokens=4_999,
        created_at=datetime(2026, 12, 1, 7, tzinfo=UTC),
    )
    application.state.extraction = ExtractionService(
        application.state.session_factory, settings, _answered(), clock=CLOCK
    )
    with TestClient(application) as client:
        response = _post(client, [base64.b64encode(NOTICE).decode()])
    application.state.session_factory.kw["bind"].dispose()

    assert response.status_code == 429
    assert "EXTRACTION_MONTH_TOKENS" in response.json()["detail"]


def test_the_route_is_present_without_a_key_and_refuses_with_503() -> None:
    with _client(_settings(key=None), _answered()) as client:
        response = _post(client, [base64.b64encode(NOTICE).decode()])
    assert response.status_code == 503
    assert "EXTRACTION_API_KEY" in response.json()["detail"]
