"""Print the build stamp, for whatever is about to start (SCRUM-713).

    python3 scripts/stamp.py         # 0.0.0-ab563bb
    python3 scripts/stamp.py --sha   # ab563bb

The logic lives in `apps/api/app/version.py`, so the page, `/health` and the shell that exports
`APP_VERSION` and `APP_BUILD_SHA` cannot drift apart; this file is its command line. `./dev` uses it
for the two variables every loop exports, so `./dev api` and `./dev web` name the merge they serve
instead of starting unstamped.
"""

from __future__ import annotations

import sys
from pathlib import Path

API = Path(__file__).resolve().parents[1] / "apps" / "api"
sys.path.insert(0, str(API))

from app.version import build_sha, build_stamp  # noqa: E402 - the path above has to come first

USAGE = "usage: python3 scripts/stamp.py [--sha]"


def main(arguments: list[str]) -> int:
    """Print the whole stamp, or just its sha; anything else is a usage error."""
    if arguments == []:
        print(build_stamp())
        return 0
    if arguments == ["--sha"]:
        print(build_sha())
        return 0
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
