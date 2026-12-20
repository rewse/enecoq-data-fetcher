"""Tests for scripts/set_version.sh."""

import pathlib
import shutil
import subprocess
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "set_version.sh"
VERSION_FILE = pathlib.Path("src") / "enecoq_data_fetcher" / "__init__.py"
SOURCE = '"""Package docstring."""\n\n__version__ = "0.0.0"\n'


def _make_tree(tmpdir):
    """Copy the script next to a module at the placeholder version.

    Args:
        tmpdir: Directory to create the tree in.

    Returns:
        Path to the tree.
    """
    root = pathlib.Path(tmpdir)
    (root / "scripts").mkdir()
    shutil.copy(SCRIPT, root / "scripts" / "set_version.sh")
    (root / VERSION_FILE).parent.mkdir(parents=True)
    (root / VERSION_FILE).write_text(SOURCE, encoding="utf-8")
    return root


def _set(root, *args):
    """Run the copied script in the tree."""
    return subprocess.run(
        ["bash", "scripts/set_version.sh", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def _source(root):
    """Return the module source of the tree."""
    return (root / VERSION_FILE).read_text(encoding="utf-8")


def test_set_writes_the_tag_version():
    """Test that a release tag sets __version__ and nothing else."""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = _make_tree(tmpdir)

        result = _set(root, "v1.2.4")

        assert result.returncode == 0, result.stderr
        assert _source(root) == SOURCE.replace("0.0.0", "1.2.4")
    print("✓ Set writes the tag version test passed")


def test_set_is_repeatable():
    """Test that setting the same tag twice gives the same result."""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = _make_tree(tmpdir)

        assert _set(root, "v1.2.4").returncode == 0
        result = _set(root, "v1.2.4")

        assert result.returncode == 0, result.stderr
        assert _source(root) == SOURCE.replace("0.0.0", "1.2.4")
    print("✓ Set is repeatable test passed")


def test_set_rejects_invalid_tags():
    """Test that a tag other than vX.Y.Z leaves the module unchanged."""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = _make_tree(tmpdir)

        for tag in ("1.2.4", "v1.2", "v1.2.4-rc1", "v1.2.4\n", "v1.2.010", "v01.2.4"):
            result = _set(root, tag)
            assert result.returncode == 1, tag
            assert "invalid release tag" in result.stderr
            assert _source(root) == SOURCE
    print("✓ Set rejects invalid tags test passed")


def test_set_requires_one_argument():
    """Test that a missing or extra argument prints usage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = _make_tree(tmpdir)

        for args in ((), ("v1.2.4", "extra")):
            result = _set(root, *args)
            assert result.returncode == 2
            assert "Usage" in result.stderr
            assert _source(root) == SOURCE
    print("✓ Set requires one argument test passed")


if __name__ == "__main__":
    print("Running set_version tests...\n")

    test_set_writes_the_tag_version()
    test_set_is_repeatable()
    test_set_rejects_invalid_tags()
    test_set_requires_one_argument()

    print("\n✓ All set_version tests passed!")
