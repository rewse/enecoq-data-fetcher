#!/bin/bash
# Writes a release tag's version into the package, so the build reports it.
#
# Usage: scripts/set_version.sh <tag>
#
# The repository keeps __version__ at a placeholder, and release.yml runs
# this before building. The tag must be vX.Y.Z.

set -euo pipefail

readonly VERSION_FILE="src/enecoq_data_fetcher/__init__.py"
readonly TAG_PATTERN='^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <tag>" >&2
  exit 2
fi
readonly tag="$1"
if ! [[ "$tag" =~ $TAG_PATTERN ]]; then
  echo "error: invalid release tag '$tag'" >&2
  exit 1
fi
readonly version="${tag#v}"

cd "$(dirname "$0")/.."

sed -i.bak "s/^__version__ = \"[^\"]*\"$/__version__ = \"$version\"/" \
  "$VERSION_FILE"
rm "$VERSION_FILE.bak"

written="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$VERSION_FILE")"
if [[ "$written" != "$version" ]]; then
  echo "error: $VERSION_FILE has version '$written', want '$version'" >&2
  exit 1
fi
echo "Set $VERSION_FILE to $version"
