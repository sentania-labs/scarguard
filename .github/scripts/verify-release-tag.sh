#!/usr/bin/env bash
# Verify the release tag is annotated and its commit is reachable from origin/main.
# Inputs: TAG (tag name), GITHUB_SHA (commit the tag was pushed at). Run from a checkout.
set -u
: "${TAG:?TAG is required}"
: "${GITHUB_SHA:?GITHUB_SHA is required}"

# actions/checkout's last step re-fetches the triggering tag as
# "+<commit sha>:refs/tags/$TAG", overwriting the annotated tag ref
# with a bare commit. Re-fetch the real tag object before checking it.
git fetch --no-tags --force origin "refs/tags/$TAG:refs/tags/$TAG" \
  || { echo "FAIL: could not fetch $TAG from origin" >&2; exit 1; }
TYPE=$(git cat-file -t "$TAG" 2>/dev/null) || { echo "FAIL: $TAG does not exist" >&2; exit 1; }
if [ "$TYPE" != "tag" ]; then
  echo "FAIL: $TAG is $TYPE, not an annotated tag" >&2
  exit 1
fi
git fetch --no-tags origin main \
  || { echo "FAIL: could not fetch main from origin" >&2; exit 1; }
if ! git merge-base --is-ancestor "$GITHUB_SHA" origin/main; then
  echo "FAIL: $TAG ($GITHUB_SHA) is not reachable from origin/main" >&2
  exit 1
fi
echo "Tag $TAG is annotated ($TYPE) and on main - provenance OK"
