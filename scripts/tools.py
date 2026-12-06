"""Pin check for the files this repository copies out of `amesclar/repo-tools` (SCRUM-650).

`tools.lock` names, for every copied file, the tag it came from, its path inside that repository and
the sha256 of the bytes that were copied. This script fetches each tagged file and fails when the
copy differs, so an edit to a vendored file without a new tag and a refreshed hash cannot land.

    python3 scripts/tools.py check

It needs the network, which is why it is a CI job and not part of `./dev verify`; the local gate runs
the copied tools' own tests instead.
"""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "tools.lock"
TIMEOUT_SECONDS = 30


def pinned() -> dict[str, dict[str, str]]:
    """The lockfile, as tool name to entry."""
    loaded: dict[str, dict[str, str]] = json.loads(LOCK.read_text(encoding="utf-8"))
    return loaded


def fetch(repo: str, tag: str, path: str) -> bytes:
    """The tagged file's bytes, exactly as a fresh copy would receive them."""
    url = f"https://raw.githubusercontent.com/{repo}/{tag}/{path}"
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - https
        return bytes(response.read())


def check() -> int:
    """Compare every pin with its copy and its source; return the number of problems."""
    problems = 0
    for name, entry in sorted(pinned().items()):
        local = ROOT / entry["dest"]
        if not local.is_file():
            print(f"{name}: {entry['dest']} is missing")
            problems += 1
            continue
        copied = hashlib.sha256(local.read_bytes()).hexdigest()
        if copied != entry["sha256"]:
            print(f"{name}: {entry['dest']} is not the pinned bytes")
            problems += 1
            continue
        try:
            tagged = hashlib.sha256(fetch(entry["repo"], entry["tag"], entry["path"])).hexdigest()
        except OSError as error:
            print(f"{name}: could not fetch {entry['repo']}@{entry['tag']}:{entry['path']} ({error})")
            problems += 1
            continue
        if tagged != entry["sha256"]:
            print(f"{name}: {entry['tag']} no longer hashes to the pinned value")
            problems += 1
            continue
        print(f"{name}: ok")
    return problems


def main(arguments: list[str]) -> int:
    """`check` is the only command; anything else is a usage error."""
    if arguments != ["check"]:
        print("usage: python3 scripts/tools.py check", file=sys.stderr)
        return 2
    problems = check()
    if problems:
        print(f"\n{problems} pin(s) failed", file=sys.stderr)
        return 1
    print("\nEvery copy is the tagged file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
