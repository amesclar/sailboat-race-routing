# Vendored test schemas

## `gpx.xsd`

The official GPX 1.1 schema, vendored so the export test validates against the real thing rather
than against a shape we invented.

| | |
| --- | --- |
| Source | <https://www.topografix.com/GPX/1/1/gpx.xsd> |
| Retrieved | 2026-12-05 |
| Size | 26,665 bytes |
| sha256 | `9e4d1988b862edbe556305b130f8f6f1b29864fefd0dc02d5dab04ccdd1f34d6` |
| Target namespace | `http://www.topografix.com/GPX/1/1` |

It imports and includes nothing, so it validates offline with `xmlschema` (the pinned dev
dependency) and needs no network at test time. Re-fetch only to replace it deliberately; a checksum
change is a decision, not a refresh.
