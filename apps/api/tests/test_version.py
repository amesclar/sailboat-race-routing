"""The build stamp and the manifests it has to agree with."""

import json
import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from app import version

ROOT = Path(__file__).resolve().parents[3]


def test_the_manifests_agree_on_the_version() -> None:
    """`VERSION` is the source; the two manifests carry the same number, and a test says so."""
    declared = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    pyproject = tomllib.loads(
        (ROOT / "apps" / "api" / "pyproject.toml").read_text(encoding="utf-8")
    )
    package = json.loads((ROOT / "apps" / "web" / "package.json").read_text(encoding="utf-8"))

    assert re.fullmatch(r"\d+\.\d+\.\d+", declared), declared
    assert pyproject["project"]["version"] == declared
    assert package["version"] == declared


def test_read_version_prefers_the_repository_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The mounted repository names the version, so a pull is not overruled by the start's env."""
    monkeypatch.setenv("APP_VERSION", "9.9.9")
    declared = tmp_path / "VERSION"
    declared.write_text("2.3.4\n", encoding="utf-8")
    monkeypatch.setattr(version, "VERSION_FILE", declared)
    assert version.read_version() == "2.3.4"


def test_read_version_falls_back_to_the_environment_in_an_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The image has no VERSION file, so the build argument names the version."""
    monkeypatch.setenv("APP_VERSION", "1.2.3")
    monkeypatch.setattr(version, "VERSION_FILE", None)
    assert version.read_version() == "1.2.3"


def test_read_version_falls_back_to_the_version_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APP_VERSION", raising=False)
    declared = tmp_path / "VERSION"
    declared.write_text("2.3.4\n", encoding="utf-8")
    monkeypatch.setattr(version, "VERSION_FILE", declared)
    assert version.read_version() == "2.3.4"


def test_read_version_defaults_when_the_file_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.setattr(version, "VERSION_FILE", tmp_path / "absent")
    assert version.read_version() == "0.0.0"


def test_read_version_defaults_in_a_tree_shallower_than_the_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The image copies app/ alone, so there is no VERSION file to read and the env names it."""
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.setattr(version, "VERSION_FILE", None)
    assert version.read_version() == "0.0.0"


def test_format_stamp_marks_a_dirty_tree() -> None:
    assert version.format_stamp("0.0.0", "abc1234") == "0.0.0-abc1234"
    assert version.format_stamp("0.0.0", "abc1234", dirty=True) == "0.0.0-abc1234-dirty"


def test_build_stamp_falls_back_to_the_supplied_sha_without_a_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An image has no repository, so its build arguments name both halves of the stamp."""
    monkeypatch.setenv("APP_VERSION", "1.2.3")
    monkeypatch.setenv("APP_BUILD_SHA", "def5678")
    monkeypatch.setattr(version, "VERSION_FILE", None)
    monkeypatch.setattr(version, "repo_root", lambda start=None: None)
    assert version.build_stamp() == "1.2.3-def5678"


def test_build_stamp_prefers_the_repository_over_a_supplied_sha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dev server that outlives a merge names the commit it serves, not the one it started on."""
    monkeypatch.setenv("APP_BUILD_SHA", "stale123")

    def fake_git(*arguments: str) -> str | None:
        return "abc1234" if arguments[0] == "rev-parse" else None

    monkeypatch.setattr(version, "_git", fake_git)
    assert version.build_stamp().endswith("-abc1234")


def test_repo_root_starts_at_the_module_by_default() -> None:
    """The walk starts at the module's own directory when no start is given."""
    assert version.repo_root() == ROOT


def test_repo_root_walks_up_to_the_git_directory(tmp_path: Path) -> None:
    """The module sits at apps/api/app, so the walk reaches the repository at its root."""
    (tmp_path / ".git").mkdir()
    nested = tmp_path / "apps" / "api" / "app"
    nested.mkdir(parents=True)
    assert version.repo_root(nested) == tmp_path


def test_repo_root_is_none_without_a_repository(tmp_path: Path) -> None:
    """A tree shallower than a repository has no .git to find, so the image has none either."""
    nested = tmp_path / "app"
    nested.mkdir(parents=True)
    assert version.repo_root(nested) is None


def test_build_stamp_reads_git_and_marks_a_dirty_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_VERSION", "1.2.3")
    monkeypatch.delenv("APP_BUILD_SHA", raising=False)
    monkeypatch.setattr(version, "VERSION_FILE", None)

    def fake_git(*arguments: str) -> str | None:
        return "abc1234" if arguments[0] == "rev-parse" else " M apps/web/src/App.tsx"

    monkeypatch.setattr(version, "_git", fake_git)
    assert version.build_stamp() == "1.2.3-abc1234-dirty"


def test_build_stamp_says_unknown_without_git(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_BUILD_SHA", raising=False)
    monkeypatch.setattr(version, "_git", lambda *arguments: None)
    assert version.build_stamp().endswith("-unknown")


def test_git_reports_a_missing_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*arguments: object, **options: object) -> None:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", missing)
    assert version._git("rev-parse", "--short", "HEAD") is None


def test_git_reports_a_failed_command(monkeypatch: pytest.MonkeyPatch) -> None:
    def failed(*arguments: object, **options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["git"], 128, "", "fatal")

    monkeypatch.setattr(subprocess, "run", failed)
    assert version._git("rev-parse", "--short", "HEAD") is None


def test_git_returns_the_trimmed_output(monkeypatch: pytest.MonkeyPatch) -> None:
    def answered(*arguments: object, **options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["git"], 0, "abc1234\n", "")

    monkeypatch.setattr(subprocess, "run", answered)
    assert version._git("rev-parse", "--short", "HEAD") == "abc1234"


def test_git_returns_none_for_empty_output(monkeypatch: pytest.MonkeyPatch) -> None:
    def silent(*arguments: object, **options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(["git"], 0, "\n", "")

    monkeypatch.setattr(subprocess, "run", silent)
    assert version._git("status", "--porcelain") is None
