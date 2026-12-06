# The paid extraction path: a capped API call instead of a paste

The SI/NOR contract has two ways in, and both hand the same object to the same importer:

| Path | Who reads the documents | Cost |
| --- | --- | --- |
| Chat paste-in (`docs/si-nor-intake.md`) | The crew's own AI chat, by hand | Nothing |
| App API call (`POST /v1/documents/extract`) | The planner, one capped call per race | A few cents per race, inside two caps |

This page is the operator page for the second path. The contract it fills is the one in
[si-nor-intake.md](si-nor-intake.md); nothing downstream knows which path produced a document.

Tracked by SCRUM-611. Implemented by `apps/api/app/extract.py` (the cache, the caps and the
provider call) and `apps/api/app/extract_api.py` (the route).

## Why it stops at the document

`POST /v1/documents/extract` reads the PDFs and returns the validated `SiNorDocument`. It does
**not** create a course: the workspace posts that object to
`POST /v1/legs/<leg>/courses/import`, exactly as it posts a pasted one. One importer, one set of
checks, one confirmation gate — so the paid path cannot drift from the free one.

## Settings

The path is off until all three of these are set. The key is read from the process environment,
never from the repository, never sent to the browser, and no route returns it.

| Variable | Default | What it does |
| --- | --- | --- |
| `EXTRACTION_API_KEY` | unset | The provider key. A bearer token, sent only from the server. |
| `EXTRACTION_API_URL` | unset | The chat-completions endpoint. |
| `EXTRACTION_MODEL` | unset | The model name, in configuration rather than code, so a cheaper or free-tier model is a setting away. |
| `EXTRACTION_MAX_RUN_TOKENS` | 30000 | The per-call cap: estimated prompt tokens plus the allowed reply must fit inside it. |
| `EXTRACTION_MONTH_TOKENS` | 300000 | The per-UTC-month cap, summed from what each recorded call cost. |
| `EXTRACTION_MAX_OUTPUT_TOKENS` | 4000 | The reply length asked for; also part of the per-call estimate. |

**Cost per race.** A NOR and an SI come to roughly 5–10k tokens of text and the answer to 2–4k, so a
race is about 10k tokens. At a small model's input price that is a few cents; the monthly cap of
300k tokens is therefore about thirty races a month. Raise either cap deliberately, knowing what the
key is worth.

`/health` reports `"extraction": "configured"` or `"not configured"` — never the key, the model or
the URL. A key without a model is not a working path and reads as not configured.

## The cache

The PDFs are hashed (sha256 over each page, length-prefixed) and the validated document is stored
under that hash in `extraction_cache`. Re-importing the same race makes no second call and is
reported as `"cached": true` with `"tokens": 0`. The hash is over the bytes, so a re-exported PDF
with a new creation date is a new document and is read again — which is right, because it may have
new words in it.

## The caps, and what a refusal says

Both caps refuse **before** the call, and both name the setting and the paste-in path, because the
free path is always still available:

| Answer | When | What the message says |
| --- | --- | --- |
| 503 | the key, URL or model is missing | which variable to set, and to paste the documents instead |
| 422 | the document is about more tokens than `EXTRACTION_MAX_RUN_TOKENS` | the estimate, the cap, and that the paste-in path has no cap |
| 422 | the PDF has no text layer (a scan) | OCR is out of scope for this path |
| 422 | the provider's answer used more than the per-call cap | the call was not cached, so use the paste-in path |
| 429 | the month's recorded spend plus this call exceeds `EXTRACTION_MONTH_TOKENS` | the cap, the spend so far, and the paste-in path |
| 502 | the provider could not be reached, or answered with something the contract refuses | the field the contract refused, and the paste-in path |

Tokens are counted twice over: the pre-call estimate (four characters per token, rounded up, so it
errs towards refusing) decides whether the call happens, and the provider's reported `usage` is what
is recorded and summed afterwards. When a provider reports nothing, the estimate is recorded instead
and the cache row is the only ledger.

## What is not verified yet

No live provider call has been made: this repository's tests patch the transport, so the request
body, the headers, the usage handling and every refusal are covered without a network call, but no
real key has been spent here. Pointing it at a provider and running one race is the first thing to
do after setting the three variables. The workspace control that uploads the PDFs is in
`apps/web/src/IntakePanel.tsx`; it only fills the JSON box, so the document still goes through the
one import route and the one confirmation gate.
