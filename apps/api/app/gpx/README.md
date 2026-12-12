# The vendored GPX 1.1 schema

## `gpx.xsd`

The official GPX 1.1 schema, vendored so that the schema a plotter checks a file against is the one
this repository checks it against — in the tests and, from SCRUM-605, in the export path itself.
It lives under `app/` rather than under `tests/` because the server reads it at request time: a
document that breaks the schema is refused before it reaches a device, not only in CI.

| | |
| --- | --- |
| Source | <https://www.topografix.com/GPX/1/1/gpx.xsd> |
| Retrieved | 2026-12-05 |
| Size | 26,665 bytes |
| sha256 | `9e4d1988b862edbe556305b130f8f6f1b29864fefd0dc02d5dab04ccdd1f34d6` |
| Target namespace | `http://www.topografix.com/GPX/1/1` |

It imports and includes nothing, so it validates offline with `xmlschema` (a pinned runtime
dependency from SCRUM-605) and needs no network at request or test time. Re-fetch only to replace it
deliberately; a checksum change is a decision, not a refresh.
