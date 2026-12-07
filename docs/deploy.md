# Deploying

The planner runs as **one Cloud Run service in the project `route-planner-516903`**, built from this
repository. [ADR 0002](adr/0002-cloud-run-hosting.md) records why, and what would reopen it; SCRUM-606
is the change that built it. This page is the runbook: what the project needs once, how an image is
built and deployed, how the data is restored, and what is deliberately left to a person.

Nothing here runs from CI. A release is still the only routine way production changes
(`.rules/core/05-release.md`), and the deploy is asked for by name.

## What the deployed shape is

One container, one port:

- `apps/api/Dockerfile`, target `deploy` — the API, the built web bundle and Litestream. `WEB_DIST`
  makes the API answer `/` (the page, with `index.html` as the fallback) and `/api/v1` (the JSON
  API, the prefix the bundle was built to call). nginx is in the composed stack, not in this image.
- The database is `/data/app.db` inside the container. A Cloud Run instance has no disk to keep it
  on, so Litestream restores it from the bucket at start-up and replicates it back every 10 seconds
  (`deploy/entrypoint.sh`). Its replica is `gcs://<LITESTREAM_BUCKET>/sqlite/app.db` — Litestream's
  scheme, not gcloud's `gs://`, which the pinned 0.3 line refuses as an unknown replica type
  (SCRUM-773).
- The service URL is `https://planner-<hash>-uw.a.run.app` (or `-uc` in `us-central1`). It is the
  unlisted URL version 1 asked for, its certificate is Google's, and there is no hostname to renew.

`docker compose` is unchanged and remains the local and CI shape: two images, nginx in front.

## What the project needs once

The Cloud Run free tier is **per billing account, aggregated across projects** (180,000
vCPU-seconds, 360,000 GiB-seconds and 2 million requests a month). A new project does not add a
second allowance, so check which account this project is on before assuming it is free:

```sh
gcloud billing projects describe route-planner-516903 \
  --format='value(billingAccountName)'
```

If that is the same account as wind-map, the two services share one free tier.

**APIs to enable:**

```sh
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  secretmanager.googleapis.com \
  billingbudgets.googleapis.com \
  storage.googleapis.com \
  --project=route-planner-516903
```

**An Artifact Registry repository for the image:**

```sh
gcloud artifacts repositories create planner \
  --repository-format=docker \
  --location=us-central1 \
  --description="Sailboat race planner images" \
  --project=route-planner-516903
```

**The bucket Litestream replicates to.** Versioning is on so a bad replication can be rolled back
rather than only forward, and a restore can name an earlier generation:

```sh
gcloud storage buckets create gs://route-planner-516903-planner-data \
  --location=us-central1 --uniform-bucket-level-access --project=route-planner-516903
gcloud storage buckets update gs://route-planner-516903-planner-data --versioning
```

The name is a default, not a requirement: set `LITESTREAM_BUCKET` on the service to use another.

**The service account the container runs as**, with object access on that bucket and nothing else:

```sh
gcloud iam service-accounts create planner-run \
  --display-name="Sailboat planner Cloud Run" --project=route-planner-516903
gcloud storage buckets add-iam-policy-binding gs://route-planner-516903-planner-data \
  --member=serviceAccount:planner-run@route-planner-516903.iam.gserviceaccount.com \
  --role=roles/storage.objectAdmin
```

**Permission for Cloud Build to push the image:**

```sh
gcloud projects add-iam-policy-binding route-planner-516903 \
  --member=serviceAccount:$(gcloud projects describe route-planner-516903 \
    --format='value(projectNumber)')@cloudbuild.gserviceaccount.com \
  --role=roles/artifactregistry.writer
```

**A budget alert**, so a routing burst is reported rather than discovered:

```sh
gcloud billing budgets create \
  --billing-account=BILLING_ACCOUNT_ID \
  --display-name="route-planner" \
  --budget-amount=5USD \
  --filter-projects=projects/route-planner-516903 \
  --threshold-rule=percent=0.5 \
  --threshold-rule=percent=0.9 \
  --threshold-rule=percent=1.0
```

**The extraction key, if the paid path is wanted.** Create the secret `extraction-api-key` in the
console (Secret Manager → Create secret) or with `gcloud secrets create --data-file`. Do not put the
key in a command line, a file in this repository or a build argument: it reaches the process as an
environment variable from Secret Manager, and `/health` reports only whether one is configured.

```sh
gcloud secrets add-iam-policy-binding extraction-api-key \
  --member=serviceAccount:planner-run@route-planner-516903.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor \
  --project=route-planner-516903
```

**The tracker, if the feedback dialog is wanted.** The copied endpoint files its reports with four
values in the deployment's environment: `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` and
`JIRA_FEEDBACK_PROJECT`. The token is a secret like the extraction key and reaches the process the
same way; the other three are plain settings. Until all four are present the endpoint answers `503`,
`GET /api/feedback` names what is missing, and the build stamp then stays a copyable badge rather than
opening the dialog — the app never offers a form that cannot file.

```sh
gcloud secrets add-iam-policy-binding jira-api-token \
  --member=serviceAccount:planner-run@route-planner-516903.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor \
  --project=route-planner-516903
```

## Building the image

```sh
gcloud builds submit \
  --config deploy/cloudbuild.yaml \
  --project=route-planner-516903 \
  --substitutions=_VERSION=$(sed -n 1p VERSION),_SHA=$(git rev-parse --short HEAD)
```

That builds `apps/api/Dockerfile` target `deploy` with the two build arguments the compose stack also
passes — the version and the commit — and pushes
`us-central1-docker.pkg.dev/route-planner-516903/planner/planner:<sha>`. They are build arguments
because neither half can read them from a repository that the image does not carry:

```sh
--substitutions=_VERSION=...,_SHA=...
```

An image built without them says `v0.0.0-unknown`, which the badge draws in the warning colour: a
build that cannot name its commit is visible rather than assumed (SCRUM-713). The compose stack is
the exception: it mounts the checkout read-only at `/repo` and the API reads both halves from it, so
a plain `docker compose up` names the commit it serves without a rebuild (SCRUM-726).

## Deploying

```sh
IMAGE=us-central1-docker.pkg.dev/route-planner-516903/planner/planner:$(git rev-parse --short HEAD)

gcloud run deploy planner \
  --project=route-planner-516903 \
  --region=us-central1 \
  --image="$IMAGE" \
  --service-account=planner-run@route-planner-516903.iam.gserviceaccount.com \
  --port=8080 \
  --memory=1Gi \
  --cpu=1 \
  --min-instances=0 \
  --max-instances=1 \
  --no-cpu-throttling \
  --timeout=900 \
  --allow-unauthenticated \
  --set-secrets=EXTRACTION_API_KEY=extraction-api-key:latest,JIRA_API_TOKEN=jira-api-token:latest \
  --set-env-vars=JIRA_BASE_URL=https://your-instance.atlassian.net,JIRA_EMAIL=crew@example.org,JIRA_FEEDBACK_PROJECT=SCRUM
```

Every setting on that list is a decision, not a default:

- **`--max-instances=1`** — SQLite has one writer. Two instances are two writers on two copies of
  the file, and the replica cannot arbitrate. Scaling is vertical until the store changes.
- **`--no-cpu-throttling`** (instance-based billing) — Litestream replicates between requests, and
  request-based billing throttles the CPU to almost nothing when nobody is asking, so the replica
  silently stops. The price is that an instance is billed for its whole life.
- **`--min-instances=0`** — with instance-based billing, an idle service has to be able to go away.
- **`--timeout=900`** — `/v1/legs/<leg>/routes` solves inside the request, and the 300 s default is
  not enough for a long horizon. Past 900 s the solve has to become a job.
- **`--memory=1Gi`** — PDF rendering and the isochrone frontier are not a 128 MiB workload.
- **`--allow-unauthenticated`** — the access control is the unlisted URL plus the plan limits
  below; there is no sign-in to offer.

The URL is the deploy's output, or:

```sh
gcloud run services describe planner --region=us-central1 --project=route-planner-516903 \
  --format='value(status.url)'
```

## Checking a deploy

```sh
URL=$(gcloud run services describe planner --region=us-central1 \
  --project=route-planner-516903 --format='value(status.url)')
curl -fsS "$URL/health"
curl -fsS "$URL/api/v1/boats"
curl -fsS "$URL/" | head -c 200
```

`/health` must name the commit that was built (`<version>-<sha>`), say `"conditions": "live"` and
report the extraction key as configured or not. The page must be HTML, and `/api/v1/boats` must
answer `[]` or the boats that exist.

The one check that is not a `curl` is the restore: save a run, deploy the same image again (a new
revision starts with an empty `/data`), and confirm the run is still listed. That is the path a cold
start takes every time the service scales to zero.

## Restoring a backup

The bucket holds the SQLite file as Litestream wrote it: `sqlite/app.db`. A restore is the same
command the container runs at start-up, and it can be run anywhere with read access:

```sh
# The CLI, not the VFS library the 0.5 line ships.
curl -fsSLo /tmp/litestream.tgz \
  https://github.com/benbjohnson/litestream/releases/download/v0.3.14/litestream-v0.3.14-linux-amd64.tar.gz
tar -C /tmp -xzf /tmp/litestream.tgz litestream

# Credentials: the default application credentials, not a key file in this repository.
gcloud auth application-default login

/tmp/litestream restore -o ./restored.db \
  gcs://route-planner-516903-planner-data/sqlite/app.db

sqlite3 ./restored.db 'select count(*) from runs;'
```

The path is the same URL the container replicates to, `gcs://<bucket>/sqlite/app.db`: `gcs://` is
Litestream's spelling of GCS and `gs://` here is refused with "unknown replica type in config",
while the `gcloud storage` commands above keep `gs://` because that is gcloud's own.

The restored file is a normal SQLite database: the same boats, courses and runs the service had. A
point in time is a generation of the object (bucket versioning is on), not a different command.

## What it costs

At crew scale this is under the free tier most months: a handful of requests, and CPU spent while
someone is planning. The numbers to keep in mind, at `us-central1` list prices:

- 2 million requests, 180,000 vCPU-seconds and 360,000 GiB-seconds a month are free, per billing
  account. That is about 50 hours of one vCPU, so **vCPU-seconds, not requests, are the number to
  watch** — routing is CPU-bound.
- Artifact Registry storage beyond 0.5 GiB and Cloud Build beyond 120 minutes a day bill per use.
- The bucket is free under 5 GB; object operations are charged but trivial at this size.
- There is no external IPv4 charge, unlike the VM this replaced (~$3.65 a month).

## Limits on work (SCRUM-667)

`app/limits.py` is the whole access control, because the service has no login and one instance is the
whole service (`--max-instances=1`).

- **One address's minute:** `PLAN_REQUESTS_PER_MINUTE` (6), counted by `WorkLimiter` on every route
  that creates work — `POST /legs/{id}/plans` and its `.pdf`, `.csv` and `/gpx` exports,
  `POST /legs/{id}/routes` and `/routes/gpx`, `POST /legs/{id}/validation`, and
  `POST /documents/extract`. It matches those paths rather than trusting each route to call it, so a
  route added later is counted without anyone remembering to ask.
- **The UTC day:** `PLAN_RUNS_PER_DAY` (100) across every address and every one of those routes.
- **What a refusal says:** both are 429s that name the setting and put the wait in `Retry-After`; an
  admitted response carries `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`,
  `X-RateLimit-Day-Limit` and `X-RateLimit-Day-Remaining`.
- **Rows, not memory:** the counts are rows in `plan_requests`, pruned on every write, so a new
  revision starts with the rows the previous one left rather than a fresh day.
- **A course's size:** `PLAN_MAX_MARKS` (500) refuses a larger course as a 422 with its count.
- **A body's size:** `MAX_REQUEST_BYTES` (25 MiB) refuses a POST, PUT or PATCH that declares more,
  before the body is read. The polar import and the SI/NOR document are the two bodies a caller sizes;
  the cap sits above the extraction route's own limits (four documents of six million base64
  characters), so that route keeps making its own, more useful refusal rather than being pre-empted.
- **Chart tiles are their own counter:** the rasters the browser cannot fetch itself (CHS) are
  counted separately, at `CHART_TILE_REQUESTS_PER_MINUTE` (600) per address, because a map asks for
  dozens as it settles and that minute must not spend a crew's planning budget.

## Deliberately not here

- **A tag-triggered deploy workflow.** It needs Workload Identity Federation in the project (a pool,
  a provider and a service account binding), which the owner creates; until then the build and
  deploy above are run by hand.
- **A custom hostname.** Cloud Run domain mappings do not list `us-west1`, and version 1 does not
  need a name: the service URL is the unlisted URL.
- **A second instance, or any background write.** `--max-instances=1` is the shape, not a setting to
  raise: see ADR 0002 for what would have to change first.
