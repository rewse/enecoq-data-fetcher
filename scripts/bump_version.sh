#!/bin/bash
# Tags HEAD with the release after the latest vX.Y.Z tag on origin.
#
# Usage: scripts/bump_version.sh {major|minor|patch} [--push]
#
# The repository keeps a placeholder version; release.yml writes the tag's
# version before building, so a release needs no commit. With --push, sends
# only the new tag to origin, which triggers the release workflow.

set -euo pipefail

readonly RELEASE_BRANCH="main"
readonly TAG_PATTERN='^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'

die() {
  echo "Error: $*" >&2
  exit 1
}

usage() {
  echo "Usage: $0 {major|minor|patch} [--push]" >&2
  exit 2
}

cd "$(dirname "$0")/.."

[[ $# -eq 1 || $# -eq 2 ]] || usage
bump_type="$1"
case "$bump_type" in
  major | minor | patch) ;;
  *) usage ;;
esac
push=false
if [[ $# -eq 2 ]]; then
  [[ "$2" == "--push" ]] || usage
  push=true
fi

# Refuse to release anything but a clean, pushed main, so the tag points at
# published history.
[[ -z "$(git status --porcelain)" ]] \
  || die "Working tree has uncommitted or untracked files"
[[ "$(git symbolic-ref --quiet --short HEAD || true)" == "$RELEASE_BRANCH" ]] \
  || die "Releases must be made from $RELEASE_BRANCH"
git fetch --quiet origin "$RELEASE_BRANCH"
[[ "$(git rev-parse HEAD)" == "$(git rev-parse "origin/$RELEASE_BRANCH")" ]] \
  || die "$RELEASE_BRANCH is not in sync with origin/$RELEASE_BRANCH"

# Origin is the record of published releases, so local-only tags do not count.
# Without --refs, an annotated tag also lists the commit it points at.
remote_tags="$(git ls-remote --tags origin)"
head_commit="$(git rev-parse HEAD)"
latest=""
released=""
while read -r object ref; do
  name="${ref#refs/tags/}"
  name="${name%^\{\}}"
  [[ "$name" =~ $TAG_PATTERN ]] || continue
  latest+="${name#v}"$'\n'
  [[ "$object" == "$head_commit" ]] && released="$name"
done <<<"$remote_tags"
latest="$(printf '%s' "$latest" | sort -u -t . -k 1,1n -k 2,2n -k 3,3n | tail -n 1)"
[[ -n "$latest" ]] || die "No release tag found on origin"
# A second tag on a released commit would repeat that release's notes.
[[ -z "$released" ]] || die "HEAD is already released as $released"
[[ "v$latest" =~ $TAG_PATTERN ]]
major="${BASH_REMATCH[1]}"
minor="${BASH_REMATCH[2]}"
patch="${BASH_REMATCH[3]}"

case "$bump_type" in
  major) new_version="$((major + 1)).0.0" ;;
  minor) new_version="$major.$((minor + 1)).0" ;;
  patch) new_version="$major.$minor.$((patch + 1))" ;;
esac
readonly tag="v$new_version"

! git rev-parse --quiet --verify "refs/tags/$tag" >/dev/null \
  || die "Tag $tag already exists locally"

git tag "$tag"
echo "Tagged HEAD as $tag (previous release v$latest)"

if [[ "$push" == true ]]; then
  # push.followTags would also send other annotated tags.
  git push --no-follow-tags origin "refs/tags/$tag"
else
  echo "Run 'git push --no-follow-tags origin refs/tags/$tag' to publish"
fi
