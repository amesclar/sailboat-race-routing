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


def test_repo_root_honours_the_configured_mount(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A container names the mounted checkout, whose path is not above `app/` (compose.yaml)."""
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("APP_REPO_ROOT", str(tmp_path))
    assert version.repo_root() == tmp_path


def test_repo_root_ignores_a_configured_path_that_is_not_a_repository(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A stale or wrong path must not hide the repository the walk would have found."""
    claimed = tmp_path / "repo"
    claimed.mkdir()
    monkeypatch.setenv("APP_REPO_ROOT", str(claimed))
    assert version.repo_root() == ROOT


def test_build_stamp_reads_git_and_marks_a_dirty_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_VERSION", "1.2.3")
    monkeypatch.delenv("APP_BUILD_SHA", raising=False)
    monkeypatch.setattr(version, "VERSION_FILE", None)

    def fake_git(*arguments: str) -> str | None:
        return "abc1234" if arguments[0] == "rev-parse" else " M apps/web/src/App.tsx"

    monkeypatch.setattr(version, "_git", fake_git)
    assert version.build_stamp() == "1.2.3-abc1234-dirty"


def _mounted_repository(
    root: Path, head: str, *, ref: str = "", sha: str = "", packed: str = ""
) -> Path:
    """A repository's files and nothing else: what a container mounts, with no git CLI."""
    git = root / ".git"
    git.mkdir()
    (git / "HEAD").write_text(f"{head}\n", encoding="utf-8")
    if ref:
        loose = git / ref
        loose.parent.mkdir(parents=True, exist_ok=True)
        loose.write_text(sha, encoding="utf-8")
    if packed:
        (git / "packed-refs").write_text(packed, encoding="utf-8")
    (root / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    return root


def _without_git(monkeypatch: pytest.MonkeyPatch, root: Path) -> None:
    """The container's conditions: the repository is there, the git CLI is not."""
    monkeypatch.delenv("APP_BUILD_SHA", raising=False)
    monkeypatch.setattr(version, "_git", lambda *arguments: None)
    monkeypatch.setattr(version, "repo_root", lambda start=None: root)
    monkeypatch.setattr(version, "VERSION_FILE", root / "VERSION")


def test_build_stamp_ignores_untracked_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """A scratch folder must not mark a build that matches its commit as edited (SCRUM-714)."""
    asked: list[tuple[str, ...]] = []

    def fake_git(*arguments: str) -> str | None:
        asked.append(arguments)
        return "abc1234" if arguments[0] == "rev-parse" else None

    monkeypatch.setattr(version, "_git", fake_git)
    assert version.build_stamp().endswith("-abc1234")
    assert ("status", "--porcelain", "--untracked-files=no") in asked


def test_build_stamp_reads_the_branch_file_without_git(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A container mounts .git and no CLI: the ref file names the commit (SCRUM-713)."""
    _without_git(
        monkeypatch,
        _mounted_repository(
            tmp_path, "ref: refs/heads/develop", ref="refs/heads/develop", sha="abcdef1234567890\n"
        ),
    )
    assert version.build_stamp() == "1.2.3-abcdef1"


def test_build_stamp_reads_a_packed_ref_without_git(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A repository collected by `git gc` keeps the sha in packed-refs instead of the ref file."""
    _without_git(
        monkeypatch,
        _mounted_repository(
            tmp_path,
            "ref: refs/heads/develop",
            packed="# pack-refs with: peeled\n1111111222222 refs/heads/develop\n",
        ),
    )
    assert version.build_stamp() == "1.2.3-1111111"


def test_build_stamp_reads_a_detached_head_without_git(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A detached HEAD holds the sha itself, so there is no ref to follow."""
    _without_git(monkeypatch, _mounted_repository(tmp_path, "9876543210abcdef"))
    assert version.build_stamp() == "1.2.3-9876543"


def test_build_stamp_says_unknown_when_the_ref_is_in_no_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _without_git(
        monkeypatch,
        _mounted_repository(
            tmp_path, "ref: refs/heads/develop", packed="# pack-refs with: peeled\n"
        ),
    )
    assert version.build_stamp().endswith("-unknown")


def test_build_stamp_says_unknown_without_a_loose_ref_or_packed_refs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """HEAD names a branch whose ref was never written, and there is no packed-refs either."""
    _without_git(monkeypatch, _mounted_repository(tmp_path, "ref: refs/heads/develop"))
    assert version.build_stamp().endswith("-unknown")


def test_build_stamp_says_unknown_without_a_head_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A .git directory that cannot be read names nothing, and says so rather than guessing."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    _without_git(monkeypatch, tmp_path)
    assert version.build_stamp().endswith("-unknown")


def test_build_stamp_says_unknown_when_the_head_is_empty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _without_git(monkeypatch, _mounted_repository(tmp_path, ""))
    assert version.build_stamp().endswith("-unknown")


def test_build_stamp_says_unknown_when_the_ref_file_is_empty(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _without_git(
        monkeypatch,
        _mounted_repository(
            tmp_path, "ref: refs/heads/develop", ref="refs/heads/develop", sha="\n"
        ),
    )
    assert version.build_stamp().endswith("-unknown")


def _linked_worktree(
    root: Path,
    gitdir: Path,
    *,
    head: str = "ref: refs/heads/develop",
    ref: str = "",
    sha: str = "",
    packed: str = "",
    pointer: str | None = None,
) -> Path:
    """A `git worktree add` checkout: `.git` is a file naming the gitdir, not a directory."""
    gitdir.mkdir(parents=True, exist_ok=True)
    (gitdir / "HEAD").write_text(f"{head}\n", encoding="utf-8")
    if ref:
        loose = gitdir / ref
        loose.parent.mkdir(parents=True, exist_ok=True)
        loose.write_text(sha, encoding="utf-8")
    if packed:
        (gitdir / "packed-refs").write_text(packed, encoding="utf-8")
    named = pointer if pointer is not None else f"gitdir: {gitdir}\n"
    (root / ".git").write_text(named, encoding="utf-8")
    (root / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    return root


def test_build_stamp_follows_a_gitfile_to_an_absolute_gitdir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A linked worktree names its commit through the gitdir its `.git` file names (SCRUM-733)."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(
            checkout,
            tmp_path / "main.git" / "worktrees" / "one",
            ref="refs/heads/develop",
            sha="abcdef1234567890\n",
        ),
    )
    assert version.build_stamp() == "1.2.3-abcdef1"


def test_build_stamp_follows_a_relative_gitdir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`git worktree add` may write the gitdir relative to the worktree root."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(
            checkout,
            tmp_path / "main" / ".git" / "worktrees" / "one",
            ref="refs/heads/develop",
            sha="abcdef1234567890\n",
            pointer="gitdir: ../main/.git/worktrees/one\n",
        ),
    )
    assert version.build_stamp() == "1.2.3-abcdef1"


def test_build_stamp_reads_a_detached_head_through_a_gitfile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A worktree left on a detached HEAD holds the sha in the gitdir's HEAD file."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(
            checkout, tmp_path / "main.git" / "worktrees" / "one", head="9876543210abcdef"
        ),
    )
    assert version.build_stamp() == "1.2.3-9876543"


def test_build_stamp_reads_a_packed_ref_through_a_gitfile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The shared gitdir keeps its refs in packed-refs once `git gc` has run there too."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(
            checkout,
            tmp_path / "main.git" / "worktrees" / "one",
            packed="# pack-refs with: peeled\n1111111222222 refs/heads/develop\n",
        ),
    )
    assert version.build_stamp() == "1.2.3-1111111"


def test_build_stamp_says_unknown_when_the_gitdir_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A gitfile naming a directory that is not there names nothing, and says so."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(
            checkout,
            tmp_path / "main.git" / "worktrees" / "one",
            ref="refs/heads/develop",
            sha="abcdef1234567890\n",
            pointer="gitdir: ../gone/worktrees/one\n",
        ),
    )
    assert version.build_stamp().endswith("-unknown")


def test_build_sha_falls_back_to_the_builds_own_sha_when_the_gitdir_is_out_of_reach(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A container mounts a worktree whose gitdir is on the host: the build names its own sha."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _linked_worktree(
        checkout,
        tmp_path / "main.git" / "worktrees" / "one",
        ref="refs/heads/develop",
        sha="abcdef1234567890\n",
        pointer="gitdir: /nonexistent/worktrees/one\n",
    )
    monkeypatch.setenv("APP_BUILD_SHA", "d85e958")
    monkeypatch.setattr(version, "_git", lambda *arguments: None)
    monkeypatch.setattr(version, "repo_root", lambda start=None: checkout)
    monkeypatch.setattr(version, "VERSION_FILE", checkout / "VERSION")
    assert version.build_stamp() == "1.2.3-d85e958"


def test_build_stamp_stops_after_one_gitfile_hop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A gitdir that is itself a gitfile is refused rather than followed a second time."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    second = tmp_path / "nested"
    second.write_text(f"gitdir: {tmp_path / 'main.git'}\n", encoding="utf-8")
    (tmp_path / "main.git").mkdir()
    (tmp_path / "main.git" / "HEAD").write_text("ref: refs/heads/develop\n", encoding="utf-8")
    (checkout / ".git").write_text(f"gitdir: {second}\n", encoding="utf-8")
    (checkout / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    _without_git(monkeypatch, checkout)
    assert version.build_stamp().endswith("-unknown")


def test_git_dir_refuses_a_file_that_names_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A `.git` file without the `gitdir:` line is not a repository pointer."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    _without_git(
        monkeypatch,
        _linked_worktree(checkout, tmp_path / "main.git", pointer="not a gitfile\n"),
    )
    assert version._git_dir(checkout) is None
    assert version.build_stamp().endswith("-unknown")


def test_git_dir_refuses_a_gitfile_that_names_a_file(tmp_path: Path) -> None:
    """The line must name a directory; a file at that path is refused."""
    checkout = tmp_path / "worktree"
    checkout.mkdir()
    named = tmp_path / "main.git"
    named.write_text("not a directory\n", encoding="utf-8")
    (checkout / ".git").write_text(f"gitdir: {named}\n", encoding="utf-8")
    assert version._git_dir(checkout) is None


def test_git_dir_refuses_an_empty_gitfile(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An empty `.git` file has no line to read."""
    (tmp_path / ".git").write_text("", encoding="utf-8")
    assert version._git_dir(tmp_path) is None


def test_git_dir_ignores_a_missing_gitfile(tmp_path: Path) -> None:
    """Nothing at `.git` is no repository, which is the image's own case."""
    assert version._git_dir(tmp_path) is None


def test_git_dir_returns_a_checkouts_directory(tmp_path: Path) -> None:
    """A normal clone keeps `.git` a directory, and that path is unchanged."""
    (tmp_path / ".git").mkdir()
    assert version._git_dir(tmp_path) == tmp_path / ".git"


def test_a_sha_is_shortened_to_the_form_the_stamp_carries() -> None:
    assert version._short(None) is None
    assert version._short("  ") is None
    assert version._short("abcdef1234") == "abcdef1"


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
