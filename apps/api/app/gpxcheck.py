"""The last gate before a GPX file reaches a plotter: the vendored 1.1 schema.

`app.exports` writes the file and `app.gpx/` holds the schema it is written against; this module is
the check in between. It is here rather than in the tests because the promise is about the route,
not about CI: a chartplotter rejects a malformed file at the dock, and the person holding it has no
way to see why. Refusing the document with the schema's own reason is the only version of this that
helps anyone.

The check costs a validation of a document of a few hundred lines, once per export. That is cheap
enough not to cache, and the schema itself is read once per process because parsing it is not.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

import xmlschema

# Next to this module rather than under tests/: the image copies `app/` and nothing else, so a
# schema outside it would be missing at runtime and the gate would fail on a healthy deploy.
SCHEMA_PATH = Path(__file__).with_name("gpx") / "gpx.xsd"


class GpxRefusal(ValueError):
    """A GPX document that does not validate, refused with the schema's own reason."""


@cache
def _schema() -> xmlschema.XMLSchema:
    """The parsed schema, once per process. A missing file is a deploy fault, not a request."""
    return xmlschema.XMLSchema(SCHEMA_PATH)


def check_gpx(document: str) -> None:
    """Validate a GPX 1.1 document, refusing it by naming the first thing the schema objects to.

    The schema's message is long and multi-line; the first line carries the element and the reason,
    which is what a person can act on, and the rest is kept for the caller's logs rather than
    pasted into a 422.
    """
    try:
        _schema().validate(source=document)
    except xmlschema.XMLSchemaException as error:
        reason = getattr(error, "reason", None) or str(error)
        first = str(reason).strip().splitlines()[0]
        raise GpxRefusal(f"the GPX document does not validate against GPX 1.1: {first}") from error
