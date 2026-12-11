# Deploying

The planner runs as **one Cloud Run service in the project `route-planner-516903`**, built from this
repository. [ADR 0002](adr/0002-cloud-run-hosting.md) records why, and what would reopen it; SCRUM-606
is the change that built it. This page is the runbook: what the project needs once, how an image is
built and deployed, how the data is restored, and what is deliberately left to a person.

Two deployments, two rules. The service this project runs today is the **development** one, and it
follows `develop` from CI (SCRUM-774). **Production** is still only a release
(`.rules/core/05-release.md`): it is asked for by name, and it does not exist yet.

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
- The service URL is `https://planner-758697028019.us-central1.run.app` — the unlisted URL version 1
  asked for, in `us-central1` (its suffix is `-uc`), with Google's certificate and no hostname to
  renew.
- The chart data rides in the image: `apps/api/app/data/chart/` holds one recorded OpenStreetMap
  extract and one NOAA ENC response (SCRUM-658), so the route check has a shoreline and charted
  water without any setting. `CHART_DIR` names another recording, and `/health` reports `chart` as
  `ready` or `missing` beside the land grid.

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

Cloud Run pulls the image as this account, so it also needs read on the repository that holds it:
without the binding a revision is created but never starts, and the service keeps serving the old one.

```sh
gcloud artifacts repositories add-iam-policy-binding planner \
  --location=us-central1 --project=route-planner-516903 \
  --member=serviceAccount:planner-run@route-planner-516903.iam.gserviceaccount.com \
  --role=roles/artifactregistry.reader
```

**Permission for Cloud Build to push the image:**

```sh
gcloud projects add-iam-policy-binding route-planner-516903 \
  --member=serviceAccount:$(gcloud projects describe route-planner-516903 \
    --format='value(projectNumber)')@cloudbuild.gserviceaccount.com \
  --role=roles/artifactregistry.writer
```

**A budget alert**, so a routing burst is reported rather than discovered. The budget belongs to the
billing account, not the project, so the account is read first: its name is `billingAccounts/<id>`
and the command wants the `<id>` alone.

```sh
BILLING_ACCOUNT=$(gcloud billing projects describe route-planner-516903 \
  --format='value(billingAccountName)')

gcloud billing budgets create \
  --billing-account="${BILLING_ACCOUNT#billingAccounts/}" \
  --display-name="route-planner" \
  --budget-amount=5USD \
  --filter-projects=projects/route-planner-516903 \
  --threshold-rule=percent=0.5 \
  --threshold-rule=percent=0.9 \
  --threshold-rule=percent=1.0
```

A project with no billing account answers `INVALID_ARGUMENT: Invalid billing account name`; one you
cannot read there needs `roles/billing.viewer` on the account before the budget command works.

**The extraction key, if the paid path is wanted.** This whole part is optional: without it the
service plans, restores and files feedback, and `/health` reports `extraction: not configured`.

**Create the secret first.** The binding below answers `404 ... Secret [...] not found` on a project
where nobody created it, which is the failure this section used to walk into. Do not put the key in
a command line, a file in this repository or a build argument: it reaches the process as an
environment variable from Secret Manager, and `/health` reports only whether one is configured.

```sh
read -rs EXTRACTION_KEY
printf '%s' "$EXTRACTION_KEY" | gcloud secrets create extraction-api-key \
  --project=route-planner-516903 --data-file=-
unset EXTRACTION_KEY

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

Two optional values decide the repository a report is filed against (SCRUM-854):
`FEEDBACK_SYSTEM_FIELD` and `FEEDBACK_SYSTEM_VALUE`, a custom field id and the option id to set on
every filed issue. Here they are `customfield_10037` and `10070`, the `System` field's
`sailboat-race-routing` option. The option id is sent rather than its text, so renaming the option in
the tracker does not break filing. With both set a report arrives owned; with either empty no field is
sent, so a deployment that sets neither files exactly as it did before.

```sh
gcloud secrets add-iam-policy-binding jira-api-token \
  --member=serviceAccount:planner-run@route-planner-516903.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor \
  --project=route-planner-516903
```

**The same four on a local stack.** `./dev up` and `docker compose up` read them from the root
`.env`, which is gitignored and never committed: compose substitutes the four into the API container,
so a checkout with a filled `.env` files feedback exactly as the deployed service does. With no
`.env` each value stays empty — absent to the tool's own check — and `GET /api/feedback` names all
four as before. `./dev api` is the other local shape, a process on the host where compose plays no
part: export the same four first, with `set -a; . ./.env; set +a`. The optional pair rides the same
way: `FEEDBACK_SYSTEM_FIELD=customfield_10037` and `FEEDBACK_SYSTEM_VALUE=10070` go in that `.env`
with the rest, and leave a report without its `System` when they are absent.

The token belongs in that `.env` and nowhere else: it is the value the tracker's API page hands out,
not a copy of one pasted into a command line, an issue or a file in this repository.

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
  --set-env-vars=JIRA_BASE_URL=https://your-instance.atlassian.net,JIRA_EMAIL=crew@example.org,JIRA_FEEDBACK_PROJECT=SCRUM,FEEDBACK_SYSTEM_FIELD=customfield_10037,FEEDBACK_SYSTEM_VALUE=10070
```

Both secrets in that list must exist before the deploy runs, or the revision fails with a message
naming the one it could not mount: `extraction-api-key` for the paid path, `jira-api-token` for the
feedback dialog. Drop either from the list and its feature stays off; the rest of the service is
unaffected.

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

`/health` must name the commit that was built (`<version>-<sha>`), say `"conditions": "live"`,
report the extraction key as configured or not, and name both `land_mask` and `chart` as `ready`. The page must be HTML, and `/api/v1/boats` must
answer `[]` or the boats that exist.

The one check that is not a `curl` is the restore: save a run, deploy the same image again (a new
revision starts with an empty `/data`), and confirm the run is still listed. That is the path a cold
start takes every time the service scales to zero.

## The development service, deployed from CI

`.github/workflows/deploy-develop.yml` deploys this service on every push to `develop`, and by hand
from the Actions tab. The shape does not change: it runs the same `gcloud builds submit` and
`gcloud run deploy` strings as the sections above, against the development bucket.

- **The stamp is the checkout's commit.** The build's `_SHA` and the image tag both come from
  `git rev-parse` on the runner, never from a repository variable, and the last step asks the
  revision it started for `/health` and fails when the answer is not `<VERSION>-<sha>`. The deploy
  that came before this workflow shipped `a60fbfe`'s source under the tag `959dc60`: the hash was
  typed on the command line, and `gcloud builds submit` uploads whatever is on disk.
- **It is inert until the federation exists.** The job is skipped, not failed, while the repository
  variables `WIF_PROVIDER` and `DEPLOY_SA` are unset, so merging the file deploys nothing.
- **The checkout must be the commit, with one exception.** Before building, the job refuses any
  difference between the runner's tree and `GITHUB_SHA`, tracked or untracked. The one path it
  allows is `gha-creds-*.json`, the credential file the auth step writes into the workspace: without
  that exception every run refuses itself before `gcloud builds submit` (SCRUM-786, which is what
  the first runs did).
- **One deploy at a time.** The job's `concurrency` group never cancels a rollout in flight: two
  revisions are two writers on one SQLite file.

**The one-time federation is the owner's**, and no service-account key is created or stored — the
workflow exchanges a GitHub OIDC token for a short-lived one:

```sh
PROJECT=route-planner-516903
NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')

gcloud iam workload-identity-pools create github --location=global --project=$PROJECT
gcloud iam workload-identity-pools providers create-oidc github \
  --location=global --workload-identity-pool=github --project=$PROJECT \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping=google.subject=assertion.sub,attribute.repository=assertion.repository \
  --attribute-condition="assertion.repository=='amesclar/sailboat-race-routing'"

gcloud iam service-accounts create planner-deploy --project=$PROJECT \
  --display-name="Sailboat planner CI deploy"

for role in roles/run.admin roles/cloudbuild.builds.editor roles/iam.serviceAccountUser \
            roles/serviceusage.serviceUsageConsumer roles/storage.bucketViewer; do
  gcloud projects add-iam-policy-binding $PROJECT \
    --member=serviceAccount:planner-deploy@$PROJECT.iam.gserviceaccount.com --role=$role
done

gcloud iam service-accounts add-iam-policy-binding \
  planner-deploy@$PROJECT.iam.gserviceaccount.com --project=$PROJECT \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/amesclar/sailboat-race-routing"

gcloud storage buckets add-iam-policy-binding gs://$PROJECT_cloudbuild \
  --project=$PROJECT \
  --member=serviceAccount:planner-deploy@$PROJECT.iam.gserviceaccount.com \
  --role=roles/storage.admin

gcloud artifacts repositories add-iam-policy-binding planner \
  --location=us-central1 --project=$PROJECT \
  --member=serviceAccount:planner-deploy@$PROJECT.iam.gserviceaccount.com \
  --role=roles/artifactregistry.reader
```

Then set two repository variables (Settings → Secrets and variables → Actions → Variables):

| variable | value |
| --- | --- |
| `WIF_PROVIDER` | `projects/<number>/locations/global/workloadIdentityPools/github/providers/github` |
| `DEPLOY_SA` | `planner-deploy@route-planner-516903.iam.gserviceaccount.com` |

`roles/iam.serviceAccountUser` is what lets the deploy act as `planner-run`, and without it the
rollout fails before the container is ever checked. The rest arrive as refusals that name a bucket or
a repository rather than the missing permission, so they are worth knowing before they happen
(SCRUM-787):

- `roles/storage.bucketViewer` at the project, next to `roles/storage.admin` on
  `gs://<project>_cloudbuild`. `gcloud builds submit` lists the project's buckets to choose a staging
  one before it writes, and no bucket-level grant carries a project-level list: object create alone
  is refused with "forbidden from accessing the bucket".
- `roles/artifactregistry.reader` on the repository for `planner-deploy`. `gcloud run deploy` resolves
  the image digest as the caller before Cloud Run ever sees the revision, and fails in under a second
  with `artifactregistry.repositories.downloadArtifacts` when it cannot — a different failure from the
  one the runtime account produces.
- the same role for `planner-run`, above, so the revision can pull the image it starts from.

These bindings and the workflow have been exercised end to end: run #15 deployed `0.1.0-fa67196` and
`/health` reported that stamp. A new project still needs every command on this page run in order.

## The same deploy from a laptop

`./dev deploy` runs the build, the rollout and the health check for a clean `develop`:

```sh
git checkout develop && git pull --ff-only
./dev deploy
```

It reads the hash from `git rev-parse` rather than taking one, and refuses when a tracked file
differs from `HEAD` — the mistake that made an image stamped `959dc60` carry `a60fbfe`. Untracked
files are not refused: `artifacts/` is never committed, and the Dockerfile copies named paths rather
than the upload. It prints the service URL and the stamp it confirmed, and exits non-zero when
`/health` names another build.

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

## Security headers (SCRUM-998)

Every response carries `Content-Security-Policy`, `X-Content-Type-Options: nosniff`,
`Referrer-Policy: no-referrer` and `X-Frame-Options: DENY`.

- **The single container sets them once,** in `app/security_headers.py`: the page, the JSON API and
  `/health` all pass through it, and so does a 413 or a 429 from the work limiter.
- **The composed stack's nginx sets its own copy** and hides the proxied one, so a response carries
  one of each rather than two. Its `add_header` lines and the API's constant are the same policy,
  kept in step by hand: each server is its own source.
- **The policy admits what the map needs and nothing else:** the page's own script, the inline styles
  MapLibre writes, its `blob:` workers, and the chart, imagery, sprite and glyph origins the rows in
  `apps/web/src/chartSources.ts` give. A new chart row or a new asset origin is also a change to the
  policy, and the stack smoke test fails when the headers go missing.

## Deliberately not here

- **A tag-triggered deploy workflow.** It needs Workload Identity Federation in the project (a pool,
  a provider and a service account binding), which the owner creates; until then the build and
  deploy above are run by hand.
- **A custom hostname.** Version 1 does not need a name: the service URL is the unlisted URL in
  `us-central1`. A name later is a load balancer in front of the service, which is a decision for a
  later increment, not a setting here.
- **A second instance, or any background write.** `--max-instances=1` is the shape, not a setting to
  raise: see ADR 0002 for what would have to change first.
