"""The deploy container's start-up, as the pinned Litestream reads it.

The deployed image runs `deploy/entrypoint.sh`: write a Litestream config, restore the database,
then replicate it while uvicorn serves. Litestream 0.3.14 — the version the image pins — takes a
replica as a URL, and knows the GCS client as `gcs://`; `gs://` and the pre-0.3 `type:`/`bucket:`
block are refused with "unknown replica type in config", which on Cloud Run is a revision that exits
before it ever listens (SCRUM-773).

There is no Litestream and no bucket here, so the script runs with a stand-in on `PATH` that prints
what it was handed: the assertions are about the command the container really issues.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ENTRYPOINT = Path(__file__).resolve().parents[3] / "deploy" / "entrypoint.sh"
DEFAULT_BUCKET = "route-planner-516903-planner-data"

# Prints its arguments and the config they point at, then exits: the script's own work is what is
# under test, not this stand-in's.
STAND_IN = """#!/bin/sh
printf 'called: %s\\n' "$*"
for argument in "$@"; do
  if [ -f "$argument" ]; then printf 'config:\\n%s\\n' "$(cat "$argument")"; fi
done
"""


def _started(tmp_path: Path, **environment: str) -> str:
    """Run the entrypoint with a stand-in Litestream, and answer everything it printed."""
    tools = tmp_path / "bin"
    tools.mkdir()
    litestream = tools / "litestream"
    litestream.write_text(STAND_IN)
    litestream.chmod(0o755)
    completed = subprocess.run(
        ["/bin/sh", str(ENTRYPOINT)],
        cwd=tmp_path,
        env={
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "DATABASE_PATH": str(tmp_path / "data" / "app.db"),
            **environment,
        },
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout


def test_the_replica_is_a_url_the_pinned_litestream_knows(tmp_path: Path) -> None:
    printed = _started(tmp_path, LITESTREAM_BUCKET="crew-bucket", PORT="8080")

    assert "url: gcs://crew-bucket/sqlite/app.db" in printed
    assert "sync-interval: 10s" in printed
    # The shape 0.3.14 refuses: a container that exits before the port is opened.
    assert "type: gs" not in printed


def test_a_deployment_that_names_no_bucket_keeps_the_default(tmp_path: Path) -> None:
    printed = _started(tmp_path, PORT="8080")

    assert f"url: gcs://{DEFAULT_BUCKET}/sqlite/app.db" in printed


def test_the_database_is_restored_before_it_is_replicated(tmp_path: Path) -> None:
    """An empty replica is the first deploy; a replica that is there must be read first."""
    printed = _started(tmp_path, PORT="8080")

    assert printed.index("restore -if-replica-exists") < printed.index("replicate")


def test_the_page_is_served_on_the_port_cloud_run_names(tmp_path: Path) -> None:
    printed = _started(tmp_path, PORT="9091")

    assert "--port 9091" in printed
