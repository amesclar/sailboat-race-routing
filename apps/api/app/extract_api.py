"""`POST /v1/documents/extract`: the capped API path, without its own importer.

This route deliberately stops at the validated document. It does not create a course, so the paid
path and the paste-in path cannot produce different courses: both hand the same `SiNorDocument` to
`POST /v1/legs/<leg>/courses/import`, where the checks, the `official` course and the confirmation
gate live. A second creation path here would be a second set of rules to keep in step.
"""

from __future__ import annotations

import base64
import binascii
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.extract import ExtractionRefused, ExtractionService
from app.intake import SiNorDocument

router = APIRouter(prefix="/v1", tags=["intake"])

# A NOR and an SI as base64 PDFs. Four is more than any race needs and small enough that a mistaken
# upload of a chart pack is refused rather than read; the per-file cap is the base64 length.
MAX_DOCUMENTS = 4
MAX_DOCUMENT_CHARS = 6_000_000


class ExtractionIn(BaseModel):
    """The PDFs to read, in the order they should be read."""

    documents: list[str] = Field(min_length=1, max_length=MAX_DOCUMENTS)


class ExtractionOut(BaseModel):
    """The document the API path produced, and what it cost.

    `cached` is true when the same PDFs had been read before and no call was made; `tokens` is what
    this call was recorded as costing, and zero on a cache hit.
    """

    document: SiNorDocument
    cached: bool
    tokens: int
    model: str
    document_hash: str


def get_extraction(request: Request) -> ExtractionService:
    """The service this application was built with: the real one, or a test's fake transport."""
    service: ExtractionService = request.app.state.extraction
    return service


ExtractionDep = Annotated[ExtractionService, Depends(get_extraction)]


@router.post(
    "/documents/extract",
    response_model=ExtractionOut,
    status_code=status.HTTP_201_CREATED,
)
def extract_document(payload: ExtractionIn, service: ExtractionDep) -> ExtractionOut:
    """Read the PDFs with the capped API path and return the contract object they contain.

    Every refusal names what to do next: an oversized document or a reached cap points at the
    paste-in path, a scan says OCR is out of scope, and no key says which settings are missing.
    """
    pages: list[bytes] = []
    for index, value in enumerate(payload.documents):
        if len(value) > MAX_DOCUMENT_CHARS:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"documents[{index}]: over {MAX_DOCUMENT_CHARS} base64 characters; the paste-in "
                "path has no size limit",
            )
        try:
            pages.append(base64.b64decode(value, validate=True))
        except (binascii.Error, ValueError) as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"documents[{index}]: not base64 ({error})",
            ) from error
    try:
        extraction = service.extract(pages)
    except ExtractionRefused as error:
        raise HTTPException(error.status, str(error)) from error
    return ExtractionOut(
        document=extraction.document,
        cached=extraction.cached,
        tokens=extraction.tokens,
        model=extraction.model,
        document_hash=extraction.document_hash,
    )
