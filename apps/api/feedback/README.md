# feedback

A feedback dialog and the endpoint that files its report as a tracker issue, for a web app whose
frontend and API are in this rule set. It replaces the copy-per-repository version of the feature that
wind-map carried: the dialog, the attachments, the caps and the Jira write path, with nothing of
wind-map's own left in them.

Tag: `feedback-v0.2.4`. Copy the directory at that tag into the consuming repository; see the
[repository README](../README.md) for the pin.

## What it is

- `web/` — a React dialog (`FeedbackDialog`), the toolbar control (`FeedbackButton`), the client for
the endpoint (`api.ts`), the attachment rules the server also applies (`attachments.ts`), the pasted
screenshot naming and shrink helper (`screenshotPaste.ts`) and the report a version badge copies
(`report.ts`).

While the dialog is open, a screenshot pasted into it joins the attachments under a timestamped
name, and one over the 4 MiB cap is re-encoded as a JPEG (falling qualities, then smaller scales)
rather than refused. Dropped files take the picker's path and checks and are never re-encoded.
- `api/` — a FastAPI router mounted at `/api/feedback`: multipart or JSON in, one tracker issue out,
  with per-address and global hourly caps, content-sniffed attachments, and configuration entirely
  from the environment.

The two halves are one tool on purpose: a dialog with nowhere to post is the failure this replaces.

## Mounting the API

```python
from feedback.api import build_router

app.include_router(build_router())
```

`build_router()` reads the settings on every request, so a deployment without them answers `503` and
the UI can hide the control rather than offer a form that cannot work.

The API's floor is Python 3.11, which is what `fastapi` requires; it is a service, not a script copied
into a consumer's own interpreter.

### Routes

- `GET /api/feedback` answers `{"enabled": bool, "missing": [names]}`: whether the deployment can
  file, and what is unset.
- `POST /api/feedback` takes `application/json` or `multipart/form-data` and answers
  `201 {"issue_key", "issue_url"}`, plus `"attachments_failed": true` when the issue was filed but
  its files were not.

Failures answer with a code object and never echo the submitted text: `422` (a field, or `extra`),
`413` (too large), `415` (media type or file type), `429` (`feedback_rate_limited`, with
`Retry-After`), `502` (`feedback_failed`), `503` (`feedback_unavailable`).

The fields are `type`, `subject`, `comments`, `contact_email`, `app_version`, `timezone`,
`user_agent` and `viewport`; files go in `files`. `extra` is the extension point: a JSON object of at
most ten lower-case keys whose scalar values land on the issue as further `Key: value` lines, after
the standard breadcrumbs. An app that knows something the generic form does not (a map zoom, a record
id) sends it there.

### Configuration

`JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` and `JIRA_FEEDBACK_PROJECT` are required; without all
four the endpoint answers `503` and `GET` names what is missing.

Optional, with their defaults: `FEEDBACK_LABELS` (none), `FEEDBACK_SYSTEM_FIELD` /
`FEEDBACK_SYSTEM_VALUE` (none: a custom field id and the option id to set on every filed issue, e.g.
`customfield_10037` and `10070`, so the issue carries the repository it came from; with either unset no
field is sent), `FEEDBACK_ISSUE_TYPES`
(`bug:Bug,new feature:Task,comment:Task`), `FEEDBACK_FALLBACK_ISSUE_TYPE` (`Task`),
`FEEDBACK_MAX_PER_HOUR` (5) and `FEEDBACK_GLOBAL_MAX_PER_HOUR` (50), `FEEDBACK_MAX_FILES` (3),
`FEEDBACK_MAX_FILE_BYTES` (4 MiB) and `FEEDBACK_MAX_FILES_BYTES` (12 MiB),
`FEEDBACK_MAX_REQUEST_BYTES` (13 MiB) and `FEEDBACK_MAX_BODY_BYTES` (64 KiB), `JIRA_TIMEOUT_SECONDS`
(15, one attempt and no retry: filing an issue is not safe to replay), and `TRUSTED_PROXY_HOPS` /
`TRUSTED_PROXY_IPS` (none: the client address is read from `X-Forwarded-For` only from the right, by
as many entries as proxies you declare).

## Mounting the UI

```tsx
<FeedbackButton onOpen={() => setOpen(true)} enabled={capability.enabled} />
<FeedbackDialog
  open={open}
  onClose={() => setOpen(false)}
  appVersion={APP_VERSION}       // X.Y.Z-<hash> from the release rule's one file
  extra={{ map_zoom: zoom }}      // optional: this app's own fields
  onFiled={(url) => setFiledUrl(url)}
/>
```

The dialog fills the report's `timezone`, `user_agent` and `viewport` from `clientInfo` in `report.ts`, so
a filed issue says which browser, screen and zone the reporter used even though the form never asks.

The rules put the control in the toolbar's upper right, beside settings; the button's `aria-label` is
`Send feedback`, so the placement can be asserted in a test.

## Gates

The `pytest feedback` job installs `feedback/api/requirements-dev.txt` and runs this directory's suite;
`ruff` lints and formats the tree at the 3.9 floor; `web tools` finds `web/`'s manifest one level down
and runs lint, typecheck and the tests with coverage. The repository README lists the same commands for
a local run.
