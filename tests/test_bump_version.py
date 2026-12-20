"""Tests for scripts/bump_version.sh."""

import os
import pathlib
import shutil
import subprocess
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "bump_version.sh"
VERSION_FILE = pathlib.Path("src") / "enecoq_data_fetcher" / "__init__.py"
PLACEHOLDER = '__version__ = "0.0.0"'

# Isolate git from the user's global config, such as commit signing.
GIT_ENV = dict(
    os.environ,
    GIT_CONFIG_GLOBAL=os.devnull,
    GIT_CONFIG_NOSYSTEM="1",
    GIT_AUTHOR_NAME="Test",
    GIT_AUTHOR_EMAIL="test@example.com",
    GIT_COMMITTER_NAME="Test",
    GIT_COMMITTER_EMAIL="test@example.com",
)


def _git(repo, *args):
    """Run git in repo and return its stdout."""
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        env=GIT_ENV,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _make_repo(tmpdir, tag: str | None = "v1.2.3"):
    """Create a work repository pushed to a bare origin.

    Args:
        tmpdir: Directory to create the repositories in.
        tag: Release tag to put on the initial commit and push, or None.

    Returns:
        Path to the work repository.
    """
    origin = pathlib.Path(tmpdir) / "origin.git"
    work = pathlib.Path(tmpdir) / "work"
    subprocess.run(
        ["git", "init", "--quiet", "--bare", "-b", "main", str(origin)],
        env=GIT_ENV,
        check=True,
    )
    subprocess.run(
        ["git", "init", "--quiet", "-b", "main", str(work)],
        env=GIT_ENV,
        check=True,
    )
    (work / "scripts").mkdir()
    shutil.copy(SCRIPT, work / "scripts" / "bump_version.sh")
    (work / VERSION_FILE).parent.mkdir(parents=True)
    (work / VERSION_FILE).write_text(PLACEHOLDER + "\n", encoding="utf-8")
    _git(work, "add", ".")
    _git(work, "commit", "--quiet", "-m", "initial")
    _git(work, "remote", "add", "origin", str(origin))
    _git(work, "push", "--quiet", "-u", "origin", "main")
    if tag:
        _push_tag(work, tag)
    # Leave HEAD unreleased, as after work merged since the last release.
    _git(work, "commit", "--quiet", "--allow-empty", "-m", "feat: work")
    _git(work, "push", "--quiet", "origin", "main")
    return work


def _push_tag(work, tag, rev=None):
    """Tag rev (the initial commit by default), push the tag, and keep it."""
    if rev is None:
        rev = _git(work, "rev-list", "--max-parents=0", "HEAD")
    _git(work, "tag", tag, rev)
    _git(work, "push", "--quiet", "origin", tag)


def _bump(work, *args):
    """Run the copied script in the work repository."""
    return subprocess.run(
        ["bash", "scripts/bump_version.sh", *args],
        cwd=work,
        env=GIT_ENV,
        capture_output=True,
        text=True,
        check=False,
    )


def _version(work):
    """Return the version line of the work repository."""
    return (work / VERSION_FILE).read_text(encoding="utf-8").strip()


def _commit_count(work):
    """Return the number of commits on HEAD."""
    return _git(work, "rev-list", "--count", "HEAD")


def _remote_tags(work):
    """Return the tag names on origin."""
    lines = _git(work, "ls-remote", "--tags", "--refs", "origin").splitlines()
    return {line.split("refs/tags/")[1] for line in lines}


def test_bump_patch_tags_head_without_commit():
    """Test that a patch bump tags HEAD and creates no commit."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        commits = _commit_count(work)

        result = _bump(work, "patch")

        assert result.returncode == 0, result.stderr
        assert _git(work, "rev-parse", "v1.2.4^{commit}") == _git(
            work, "rev-parse", "HEAD"
        )
        assert _commit_count(work) == commits
        assert _version(work) == PLACEHOLDER
        assert _remote_tags(work) == {"v1.2.3"}
        assert "git push --no-follow-tags origin refs/tags/v1.2.4" in result.stdout
    print("✓ Bump patch tags HEAD without commit test passed")


def test_bump_minor_and_major_reset_lower_parts():
    """Test that minor and major bumps reset the lower version parts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        assert _bump(work, "minor", "--push").returncode == 0
        assert "v1.3.0" in _remote_tags(work)
        _git(work, "commit", "--quiet", "--allow-empty", "-m", "feat: more")
        _git(work, "push", "--quiet", "origin", "main")
        assert _bump(work, "major").returncode == 0
        assert "v2.0.0" in _git(work, "tag", "--list")
    print("✓ Bump minor and major test passed")


def test_bump_with_push_sends_only_the_tag():
    """Test that --push sends the new tag and nothing else."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        origin_main = _git(work, "rev-parse", "origin/main")
        _git(work, "tag", "local-only")

        result = _bump(work, "patch", "--push")

        assert result.returncode == 0, result.stderr
        assert _remote_tags(work) == {"v1.2.3", "v1.2.4"}
        assert _git(work, "ls-remote", "origin", "refs/heads/main").split()[0] == (
            origin_main
        )
    print("✓ Bump with push test passed")


def test_bump_uses_tags_only_on_origin():
    """Test that a release tag missing locally still counts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _push_tag(work, "v1.3.0")
        _git(work, "tag", "--delete", "v1.3.0")

        result = _bump(work, "patch")

        assert result.returncode == 0, result.stderr
        assert "v1.3.1" in _git(work, "tag", "--list")
    print("✓ Bump uses tags only on origin test passed")


def test_bump_ignores_malformed_tags():
    """Test that tags other than vX.Y.Z do not set the next version."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _push_tag(work, "v9.9.9-rc1")
        _push_tag(work, "8.0.0")
        _push_tag(work, "v1.2.010")
        _push_tag(work, "v01.9.0")

        result = _bump(work, "patch")

        assert result.returncode == 0, result.stderr
        assert "v1.2.4" in _git(work, "tag", "--list")
    print("✓ Bump ignores malformed tags test passed")


def test_bump_refuses_released_head():
    """Test that a commit already released is not tagged again."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _git(work, "tag", "--annotate", "--message", "v1.2.4", "v1.2.4")
        _git(work, "push", "--quiet", "origin", "v1.2.4")
        _git(work, "tag", "--delete", "v1.2.4")

        result = _bump(work, "patch")

        assert result.returncode != 0
        assert "HEAD is already released as v1.2.4" in result.stderr
        assert _remote_tags(work) == {"v1.2.3", "v1.2.4"}
        assert "v1.2.5" not in _git(work, "tag", "--list")
    print("✓ Bump refuses released HEAD test passed")


def test_bump_push_ignores_follow_tags():
    """Test that push.followTags does not send other annotated tags."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _git(work, "config", "push.followTags", "true")
        _git(work, "tag", "--annotate", "--message", "draft", "draft")

        result = _bump(work, "patch", "--push")

        assert result.returncode == 0, result.stderr
        assert _remote_tags(work) == {"v1.2.3", "v1.2.4"}
    print("✓ Bump push ignores followTags test passed")


def test_bump_fails_without_tags():
    """Test that a repository without a release tag is refused."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir, tag=None)

        result = _bump(work, "patch")

        assert result.returncode != 0
        assert "No release tag found" in result.stderr
        assert _git(work, "tag", "--list") == ""
    print("✓ Bump fails without tags test passed")


def _assert_refused(work, result, head_before):
    """Assert that the script stopped without changing anything."""
    assert result.returncode != 0
    assert _version(work) == PLACEHOLDER
    assert _git(work, "rev-parse", "HEAD") == head_before
    assert "v1.2.4" not in _remote_tags(work)


def test_bump_refuses_unclean_tree():
    """Test that staged, modified, or untracked files stop the release."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        head = _git(work, "rev-parse", "HEAD")

        (work / "notes.txt").write_text("draft\n", encoding="utf-8")
        _assert_refused(work, _bump(work, "patch"), head)
        assert "v1.2.4" not in _git(work, "tag", "--list")

        _git(work, "add", "notes.txt")
        _assert_refused(work, _bump(work, "patch"), head)
        assert "v1.2.4" not in _git(work, "tag", "--list")
    print("✓ Bump refuses unclean tree test passed")


def test_bump_refuses_other_branch():
    """Test that releasing from a branch other than main is refused."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _git(work, "switch", "--quiet", "-c", "feature")
        head = _git(work, "rev-parse", "HEAD")

        _assert_refused(work, _bump(work, "patch"), head)
        assert "v1.2.4" not in _git(work, "tag", "--list")
    print("✓ Bump refuses other branch test passed")


def test_bump_refuses_unpushed_commit():
    """Test that a local commit not on origin/main is refused."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _git(work, "commit", "--quiet", "--allow-empty", "-m", "unpushed")
        head = _git(work, "rev-parse", "HEAD")

        _assert_refused(work, _bump(work, "patch"), head)
        assert "v1.2.4" not in _git(work, "tag", "--list")
    print("✓ Bump refuses unpushed commit test passed")


def test_bump_refuses_existing_local_tag():
    """Test that a local tag for the new version is refused."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        _git(work, "tag", "v1.2.4")
        head = _git(work, "rev-parse", "HEAD")

        result = _bump(work, "patch", "--push")

        _assert_refused(work, result, head)
        assert "already exists locally" in result.stderr
    print("✓ Bump refuses existing local tag test passed")


def test_bump_refuses_invalid_arguments():
    """Test that an unknown bump type or extra flag prints usage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        work = _make_repo(tmpdir)
        head = _git(work, "rev-parse", "HEAD")

        for args in (("build",), ("patch", "--force"), ()):
            result = _bump(work, *args)
            _assert_refused(work, result, head)
            assert result.returncode == 2
            assert "Usage" in result.stderr
        assert "v1.2.4" not in _git(work, "tag", "--list")
    print("✓ Bump refuses invalid arguments test passed")


if __name__ == "__main__":
    print("Running bump_version tests...\n")

    test_bump_patch_tags_head_without_commit()
    test_bump_minor_and_major_reset_lower_parts()
    test_bump_with_push_sends_only_the_tag()
    test_bump_uses_tags_only_on_origin()
    test_bump_ignores_malformed_tags()
    test_bump_refuses_released_head()
    test_bump_push_ignores_follow_tags()
    test_bump_fails_without_tags()
    test_bump_refuses_unclean_tree()
    test_bump_refuses_other_branch()
    test_bump_refuses_unpushed_commit()
    test_bump_refuses_existing_local_tag()
    test_bump_refuses_invalid_arguments()

    print("\n✓ All bump_version tests passed!")
