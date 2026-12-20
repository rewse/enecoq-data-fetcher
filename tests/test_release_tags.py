"""Tests that git-cliff treats the same tags as releases as the scripts do."""

import pathlib
import re

import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _tag_pattern():
    """Return git-cliff's tag_pattern from cliff.toml."""
    config = tomllib.loads((ROOT / "cliff.toml").read_text(encoding="utf-8"))
    return re.compile(config["git"]["tag_pattern"])


def test_cliff_counts_canonical_release_tags():
    """Test that git-cliff starts a release at every canonical vX.Y.Z tag."""
    pattern = _tag_pattern()
    for tag in ("v0.0.1", "v1.2.3", "v10.20.30"):
        assert pattern.search(tag), tag
    print("✓ Cliff counts canonical release tags test passed")


def test_cliff_ignores_other_tags():
    """Test that tags the release scripts reject do not split the notes."""
    pattern = _tag_pattern()
    for tag in ("v1.2.010", "v01.2.3", "v1.2.3-rc1", "1.2.3", "xv1.2.3", "v1.2"):
        assert not pattern.search(tag), tag
    print("✓ Cliff ignores other tags test passed")


if __name__ == "__main__":
    print("Running release tag tests...\n")

    test_cliff_counts_canonical_release_tags()
    test_cliff_ignores_other_tags()

    print("\n✓ All release tag tests passed!")
