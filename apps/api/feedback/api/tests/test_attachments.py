# ruff: noqa: S101 — a test asserts.
"""Attachment rules: the bytes decide the type, the caps decide the size."""

import asyncio
import io

import pytest
from starlette.datastructures import UploadFile

from feedback.api import attachments
from feedback.api.config import Settings

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def settings(**overrides):
    """The settings the rules read, built directly so the test carries no environment."""
    values = {
        "base_url": "https://example.atlassian.net",
        "email": "bot@example.com",
        "token": "",
        "project": "DEMO",
        "labels": (),
        "system_field": "",
        "system_value": "",
        "issue_types": {"bug": "Bug"},
        "fallback_issue_type": "Task",
        "max_per_hour": 5,
        "global_max_per_hour": 50,
        "max_files": 3,
        "max_file_bytes": 4 * 1024 * 1024,
        "max_files_bytes": 12 * 1024 * 1024,
        "max_request_bytes": 13 * 1024 * 1024,
        "max_body_bytes": 64 * 1024,
        "timeout_seconds": 15.0,
        "trusted_proxy_hops": 0,
        "trusted_proxy_ips": (),
    }
    values.update(overrides)
    return Settings(**values)


def upload(name, data):
    return UploadFile(file=io.BytesIO(data), filename=name)


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (PNG, (".png", "image/png")),
        (b"\xff\xd8\xff\xe0", (".jpg", "image/jpeg")),
        (b"GIF89a", (".gif", "image/gif")),
        (b"%PDF-1.7", (".pdf", "application/pdf")),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", (".webp", "image/webp")),
        (b"plain words", None),
    ],
)
def test_the_signature_decides_the_type(data, expected):
    assert attachments.detect_type(data) == expected


def test_a_renamed_png_is_still_a_png():
    item = asyncio.run(attachments.load_attachment(upload("notes.txt", PNG), 10_000, settings()))
    assert (item.name, item.content_type) == ("notes.png", "image/png")


def test_a_document_that_is_not_a_known_image_is_refused():
    with pytest.raises(attachments.AttachmentError) as raised:
        asyncio.run(
            attachments.load_attachment(
                upload("run.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"), 10_000, settings()
            )
        )
    assert raised.value.code == "feedback_attachment_type"


def test_plain_text_must_really_be_text():
    assert asyncio.run(attachments.load_attachment(upload("log.txt", b"line one\nline two"), 10_000, settings()))
    with pytest.raises(attachments.AttachmentError):
        asyncio.run(attachments.load_attachment(upload("log.txt", b"\xff\xfe\x00binary"), 10_000, settings()))


def test_the_caps_refuse_a_file_and_a_total():
    with pytest.raises(attachments.AttachmentError) as raised:
        asyncio.run(attachments.load_attachment(upload("big.png", PNG), 8, settings()))
    assert raised.value.code == "feedback_attachments_too_large"


def test_a_name_loses_its_path_and_keeps_one_extension():
    assert attachments.sanitize_name("shots/one/photo.png", ".png") == "photo.png"
    assert attachments.sanitize_name("C:\\shots\\a b.jpg", ".jpg") == "a b.jpg"
    assert len(attachments.sanitize_name("x" * 300, ".png")) <= attachments.MAX_NAME
