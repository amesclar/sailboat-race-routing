# ADR 0002 — Hosting moves to Cloud Run

- **Status:** accepted, 2026-12-06
- **Deciders:** the owner, on [SCRUM-606](https://nehes.atlassian.net/browse/SCRUM-606); the reasoning
  behind the change is recorded in [SCRUM-666](https://nehes.atlassian.net/browse/SCRUM-666)
- **Supersedes:** the **Hosting** row of [ADR 0001](0001-v1-decisions.md) — "e2-micro with Caddy and
  Docker Compose" — and the owner answer of 2026-12-05 on SCRUM-606 that put the deployment in
  wind-map's project
- **Scope:** where the planner runs, and how its data survives there. The data-store, map-engine and
  access-control calls of ADR 0001 are untouched.

## Context

ADR 0001 chose a free `e2-micro` with Caddy and Docker Compose, and left one item to the owner: a
hostname and its certificate. That item was the only thing between a working stack and a URL the crew
could open, and it was the whole of SCRUM-606's blocker: no domain, no deployment.

The application did not need a virtual machine to justify itself. It is one Python process beside one
SQLite file; nginx exists to give the browser one origin, and the fixtures service exists so CI needs
no network. Meanwhile wind-map — the other project in the same account — runs on Cloud Run, and has
no VM, no hostname and no certificate to copy.

A Cloud Run service URL is `https://<service>-<hash>-<region>.a.run.app` — `-uc` in `us-central1`,
which is the region this decision names: unlisted, HTTPS, with a certificate Google issues and
renews. It is exactly the access model ADR 0001 chose, without the
registration step.

## Decision

1. **One Cloud Run service**, in the project `route-planner-516903`, region `us-central1`, built from
   one image in this repository.
2. **One process serves both**: the built page at `/` and the JSON API at `/api/v1`, the prefix the
   bundle was built to call. nginx stays in the composed stack and is not in the deployed image.
3. **SQLite stays the store.** Litestream replicates `/data/app.db` to a bucket in the project and
   restores it before the API opens the file, so a cold start rebuilds the database instead of
   starting empty.
4. **`--max-instances=1` and instance-based billing.** One writer, and a CPU between requests for
   the replication loop. `--min-instances=0` keeps an idle service free.
5. **No domain.** The service URL is the unlisted URL, and TLS is Google's.

## Consequences

- **Gone:** the static IP and its ~$3.65 a month, Caddy and certificate renewal, the firewall rules,
  the hostname, and patching a machine. The maintenance this ADR removes was the majority of
  SCRUM-606 as it was written.
- **New:** a cold start of a few seconds plus the restore, a build pipeline (Cloud Build plus
  Artifact Registry), a replication window of up to ten seconds, and a free tier shared with every
  other project on the billing account — a second project does **not** buy a second allowance.
- **The compose stack stays** as the local and CI shape, and `./dev stack` still runs it. Two
  serving shapes now exist (nginx in front, or the API serving the bundle); they answer the same
  paths, which is the contract, and each is tested in its own place.
- **A deploy is an image plus a revision**, and the stamp at `/health` names the commit, so the
  running build stays traceable without a tag being moved.
- **Verification moves out of the repository.** A deployment cannot be checked by a gate here, so
  [`docs/deploy.md`](../deploy.md) is the runbook and the owner runs it.

## Reopen when

- **A second writer is needed** — another instance, a background job, or a queue. SQLite with this
  shape cannot do it: Cloud SQL, or the `e2-micro` with a volume, is then the answer.
- **The free tier stops covering the traffic.** vCPU-seconds run out long before requests do.
- **A custom hostname becomes a requirement.** Version 1 has none on purpose
  ([deploy.md](../deploy.md)); the answer would be a load balancer in front of the service, or a
  region whose domain mapping suits, and it is a decision this ADR has not taken. (Corrected
  2026-12-09, SCRUM-685: this clause named `us-west1`, a region the service never ran in.)
- **A solve outgrows the 900 s request timeout.** The route then becomes a job, not a request, and
  the shape here changes with it.
