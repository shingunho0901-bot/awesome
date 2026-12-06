#!/bin/bash
set -eo pipefail

# Compare against the base branch. In a pull_request run, HEAD is the merge
# commit and HEAD^1 is the base branch, so only two commits need fetching.
BASE_REF="${BASE_REF:-HEAD^1}"

# Find every repo added in the diff.
REPOS_TO_LINT=$(
	git diff "$BASE_REF" HEAD -- readme.md |
	# Look for added lines (starting with +, but not the +++ header).
	(grep -E '^\+[^+]' || true) |
	# Get the URLs that point at a readme.
	(grep -Eo 'https://[^)[:space:]]*#readme' || true) |
	# Get just the URL.
	sed 's/#readme$//' |
	sort -u)

# If there's no repo found, exit quietly.
if [ -z "$REPOS_TO_LINT" ]; then
	echo "No new link found in the format:  https://....#readme"
	exit 0
fi

status=0
index=0
while IFS= read -r repo; do
	index=$((index + 1))
	dir="cloned/$index"
	echo "::group::Linting $repo"
	# Only the latest snapshot is needed to lint the list.
	if git clone --depth 1 --single-branch "$repo" "$dir" &&
		(cd "$dir" && npx --yes awesome-lint); then
		echo "::endgroup::"
	else
		echo "::endgroup::"
		echo "::error::awesome-lint failed for $repo"
		status=1
	fi
done <<< "$REPOS_TO_LINT"

exit "$status"
