# The nightly copy and the restore

The planner's database is one SQLite file on the `api-data` volume, and a free VM has no managed
backup. The copy is a script in the repository, the restore is this page, and neither is a promise
the service makes on its own.

## The copy

`apps/api/scripts/backup.py` writes one file per UTC date, `app-<YYYY-MM-DD>.db`, into the
directory it is pointed at:

```sh
uv --directory apps/api run python scripts/backup.py --database /data/app.db --target /srv/backups
```

- One night is one file: a second run in the same night is refused rather than overwriting the
  earlier copy, because the later file is not always the better one.
- The copy goes through SQLite's own backup API rather than `cp`, which can capture a torn page
  while a plan is being written; a copy of a busy file is not a backup.
- The byte count is printed, so the cron log holds the size of last night's copy.
- The target is a directory outside the volume: a copy beside the file it copies is lost with it.

On the VM this is one cron entry (SCRUM-668), written on the instance rather than in the image,
because the path it writes to is the owner's choice:

```cron
15 4 * * * cd /srv/planner && /usr/bin/docker compose exec -T api \
    python scripts/backup.py --database /data/app.db --target /srv/backups >> /var/log/backup.log 2>&1
```

## What is kept and what is not

- Kept: every night's dated file, for as long as the disk allows; there is no rotation and no
  off-site copy, and this page says so rather than implying one.
- Not kept: the extraction cache is `extraction_cache` in the database, so a copy carries it and a
  restore does not pay for the same race's documents twice.
- Not in the copy: the conditions recordings, the constraints file and the fixtures, which are
  committed to the repository or mounted read-only, so they are restored by checking out the tag.

## The restore

The drill is part of SCRUM-668; the steps are these, run against the VM:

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

- No backup has been restored from the VM: there is no VM, no Docker and no GCP project in the
  workspace, so the drill in step 4 is the owner's, recorded in SCRUM-668.
- The script is tested against a temporary directory and a database it writes itself
  (`apps/api/tests/test_backup.py`), not the live file.
