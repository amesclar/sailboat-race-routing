# The nightly copy and the restore

The planner's database is one SQLite file, and where its copy comes from depends on the shape it runs
in. This page covers both: the deployed Cloud Run service, which replicates the file to a bucket with
Litestream, and a long-lived host with the file on a volume, where a script in the repository makes
one dated copy a night.

## The deployed service

Production is one Cloud Run service (ADR 0002): no VM and no volume. `/data/app.db` is rebuilt from
`gcs://route-planner-516903-planner-data/sqlite/app.db` at start-up and replicated back every ten
seconds (`deploy/entrypoint.sh`), and the bucket has versioning on, so an earlier generation can be
rolled back to rather than only forward. That replica is the deployed backup, and restoring it is
[deploy.md](deploy.md#restoring-a-backup)'s section, not this page's.

## The dated copy, on a long-lived host

`apps/api/scripts/backup.py` writes one file per UTC date, `app-<YYYY-MM-DD>.db`, into the directory
it is pointed at. It is the copy for a host that keeps the database on a volume — the compose stack,
and the VM shape ADR 0001 chose before ADR 0002 replaced it — and it is not what backs up the Cloud
Run service above:

```sh
uv --directory apps/api run python scripts/backup.py --database /data/app.db --target /srv/backups
```

- One night is one file: a second run in the same night is refused rather than overwriting the
  earlier copy, because the later file is not always the better one.
- The copy goes through SQLite's own backup API rather than `cp`, which can capture a torn page
  while a plan is being written; a copy of a busy file is not a backup.
- The byte count is printed, so the cron log holds the size of last night's copy.
- The target is a directory outside the volume: a copy beside the file it copies is lost with it.

On such a host this is one cron entry, written on the instance rather than in the image, because the
path it writes to is the owner's choice:

```cron
15 4 * * * cd /srv/planner && /usr/bin/docker compose exec -T api \
    python scripts/backup.py --database /data/app.db --target /srv/backups >> /var/log/backup.log 2>&1
```

No cron entry is installed anywhere today. SCRUM-668 carries the VM deployment and its drill and is
still open; the deployment the repository describes is the Cloud Run service above.

## What is kept and what is not

- Kept: every night's dated file, for as long as the disk allows; there is no rotation and no
  off-site copy, and this page says so rather than implying one.
- Kept: the extraction cache is `extraction_cache` in the database, so a dated copy carries it and a
  restore does not pay for the same race's documents twice.
- Not in the copy: the conditions recordings and the fixtures, which are committed to the repository
  or mounted read-only, so they are restored by checking out the tag.
- Not in the copy, and not committed either: the constraints file. `CONSTRAINTS_PATH` names an
  operator's own JSON document; the only polygon file in the repository is the synthetic set in
  `apps/api/tests/fixtures/obstacles.json`, which is test data rather than chart data.
- In the copy because it is in the image: the GLOBE 1 km land grid at
  `apps/api/app/data/land_mask_1km.bin.z`, which `app/land_mask.py` reads and `LAND_MASK_PATH`
  renames. It is committed, so a restore gets it by checking out the tag, and a build that loses it
  makes every route say land was not checked (SCRUM-694).

## The restore, on that host

These are the steps for the dated copy on a long-lived host; the deployed service's restore is
[deploy.md](deploy.md#restoring-a-backup).

1. Stop the stack: `docker compose down`, which leaves the `api-data` volume.
2. Copy last night's file over the volume's file. Find the volume's path with
   `docker volume inspect sailboat-race-routing_api-data`, then copy the dated file to
   `<mountpoint>/app.db` and remove any `app.db-wal` and `app.db-shm` beside it: the stale write
   ahead log would replay over the restored file.
3. Start the stack: `docker compose up -d --wait`.
4. Read `/health` and check the build stamp is the tag being restored, then read one run back
   (`GET /v1/runs/<id>`) and check its pins name the boat, polar and course it was planned from.
5. Plan one leg again and compare it with the run's saved plan: the same body must give the same
   schedule, because the evaluator is deterministic and a restored file that plans differently is a
   restore that lost something.

A restore that only shows `/health` answering has not been tried: `/health` reads nothing from the
database, so step 4's run read is the first evidence the file is the one that was copied.

## Not verified

- Neither restore has been run. No dated copy has been put back on a host, and no Litestream
  restore has been taken from the bucket: there is no Docker, VM or GCP access in this workspace, so
  both drills are the owner's, and SCRUM-668 carries the host one.
- The script is tested against a temporary directory and a database it writes itself
  (`apps/api/tests/test_backup.py`), not the live file.
