"""Pin check for the files this repository copies out of other repositories (SCRUM-650, SCRUM-700).

`tools.lock` groups every copied file by the repository and tag it came from. A group names a
`repo`, a `tag` and a row per copied file: the `dest` in this repository, the `path` inside the
source repository and the `sha256` of the bytes copied. Adding the next vendored module is a row
in a group — or a group, when the module set comes from a second repository — and never a change
to this script; a malformed lock is refused with the field that is wrong.

    python3 scripts/tools.py check

`check` refetches each tagged file and fails when the copy, the tag or a row differs from the pin.
It needs the network, which is why that half is a CI job: `scripts/tests/test_tools.py` covers the
copy-against-pin half without one, and runs in `./dev verify` and in the `tools tests` job.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "tools.lock"
TIMEOUT_SECONDS = 30
SHA256 = re.compile(r"^[0-9a-f]{64}$")

Fetcher = Callable[[str, str, str], bytes]


class LockError(Exception):
    """`tools.lock` does not have the shape this script reads; the message names the field."""


@dataclass(frozen=True)
class FilePin:
    """One copied file: where it lives here, where it came from and the bytes' sha256."""

    dest: str
    path: str
    sha256: str


@dataclass(frozen=True)
class Group:
    """One repository and tag, with everything copied from it."""

    name: str
    repo: str
    tag: str
    files: tuple[FilePin, ...]


def _string(where: str, mapping: dict[str, object], key: str) -> str:
    """A required non-empty string field, refused by its own name rather than a KeyError."""
    value = mapping.get(key)
    if not isinstance(value, str) or not value:
        raise LockError(f"{where}: '{key}' must be a non-empty string")
    return value


def load(path: Path = LOCK) -> tuple[Group, ...]:
    """The lockfile as ordered groups, or a `LockError` naming the field that is wrong."""
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise LockError(f"{path.name}: not JSON ({error})") from error
    if not isinstance(loaded, dict):
        raise LockError(f"{path.name}: the lock is an object with a 'groups' map")
    raw_groups = loaded.get("groups")
    if not isinstance(raw_groups, dict) or not raw_groups:
        raise LockError(f"{path.name}: 'groups' must be a non-empty object")

    groups: list[Group] = []
    for name, raw in sorted(raw_groups.items()):
        where = f"{path.name}: group '{name}'"
        if not isinstance(raw, dict):
            raise LockError(f"{where} must be an object")
        repo = _string(where, raw, "repo")
        tag = _string(where, raw, "tag")
        raw_files = raw.get("files")
        if not isinstance(raw_files, dict):
            raise LockError(f"{where}: 'files' must be an object, empty when nothing is pinned yet")
        files: list[FilePin] = []
        for dest, row in sorted(raw_files.items()):
            at = f"{where}: file '{dest}'"
            if not isinstance(row, dict):
                raise LockError(f"{at} must be an object with 'path' and 'sha256'")
            pin = FilePin(
                dest=_string(at, {"dest": dest}, "dest"),
                path=_string(at, row, "path"),
                sha256=_string(at, row, "sha256"),
            )
            if pin.dest.startswith("/") or ".." in Path(pin.dest).parts:
                raise LockError(f"{at}: 'dest' must stay inside the repository")
            if not SHA256.match(pin.sha256):
                raise LockError(f"{at}: 'sha256' must be 64 lowercase hex characters")
            files.append(pin)
        groups.append(Group(name=name, repo=repo, tag=tag, files=tuple(files)))
    return tuple(groups)


def fetch(repo: str, tag: str, path: str) -> bytes:
    """The tagged file's bytes, exactly as a fresh copy would receive them."""
    url = f"https://raw.githubusercontent.com/{repo}/{tag}/{path}"
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - https
        return bytes(response.read())


def check(
    lock: tuple[Group, ...] | None = None,
    fetch_file: Fetcher | None = fetch,
) -> int:
    """Compare every pin with its copy, and its copy with the tag; return the problems found.

    `fetch_file=None` compares the copies only, which is the half that needs no network and the
    half the unit test covers.
    """
    groups = load() if lock is None else lock
    problems = 0
    for group in groups:
        if not group.files:
            print(f"{group.name}: {group.repo}@{group.tag} is declared, no files pinned yet")
            continue
        for pin in group.files:
            name = f"{group.name}:{pin.dest}"
            local = ROOT / pin.dest
            if not local.is_file():
                print(f"{name}: {pin.dest} is missing")
                problems += 1
                continue
            copied = hashlib.sha256(local.read_bytes()).hexdigest()
            if copied != pin.sha256:
                print(f"{name}: {pin.dest} is not the pinned bytes")
                problems += 1
                continue
            if fetch_file is None:
                print(f"{name}: ok")
                continue
            try:
                tagged = hashlib.sha256(
                    fetch_file(group.repo, group.tag, pin.path)
                ).hexdigest()
            except OSError as error:
                print(
                    f"{name}: could not fetch {group.repo}@{group.tag}:{pin.path} ({error})"
                )
                problems += 1
                continue
            if tagged != pin.sha256:
                print(f"{name}: {group.tag} no longer hashes to the pinned value")
                problems += 1
                continue
            print(f"{name}: ok")
    return problems


def main(arguments: list[str]) -> int:
    """`check` is the only command; anything else is a usage error."""
    if arguments != ["check"]:
        print("usage: python3 scripts/tools.py check", file=sys.stderr)
        return 2
    try:
        problems = check()
    except LockError as error:
        print(f"tools.lock: {error}", file=sys.stderr)
        return 1
    if problems:
        print(f"\n{problems} pin(s) failed", file=sys.stderr)
        return 1
    print("\nEvery copy is the tagged file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
