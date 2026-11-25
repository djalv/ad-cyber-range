#!/usr/bin/env bash
# Tell a workflow whether this push or pull request touched the paths it checks.
#
# Usage: DIFF_BASE=<sha> changed-paths.sh PATTERN...
#
# Each PATTERN is a shell glob matched against repository-relative paths; in a
# `case` pattern "*" also matches "/", so "terraform/*" covers the whole tree.
# Writes "relevant=true" or "relevant=false" to $GITHUB_OUTPUT (stdout locally).
#
# Why: a required status check that never reports blocks a pull request
# forever, so the validation workflows run on every push and pull request and
# use this script to skip the jobs whose paths did not change. It fails open:
# without a usable diff base every job runs.
set -euo pipefail

if (($# == 0)); then
  echo "usage: DIFF_BASE=<sha> $0 PATTERN..." >&2
  exit 2
fi

output="${GITHUB_OUTPUT:-/dev/stdout}"
base="${DIFF_BASE:-}"

# An all-zero SHA is what GitHub sends as "before" when a branch is created.
if [[ -z "${base}" || "${base}" =~ ^0+$ ]] || ! git cat-file -e "${base}^{commit}" 2>/dev/null; then
  echo "no usable diff base (${base:-unset}); running every check" >&2
  echo "relevant=true" >>"${output}"
  exit 0
fi

# Collect the list first: a failing `git diff` must abort the step (fail
# closed) rather than look like "nothing changed".
changed="$(git diff --name-only "${base}...HEAD")"

relevant=false
while IFS= read -r path; do
  for pattern in "$@"; do
    # shellcheck disable=SC2254  # the pattern is meant to be matched as a glob
    case "${path}" in
      ${pattern})
        relevant=true
        break 2
        ;;
    esac
  done
done <<<"${changed}"

echo "patterns [$*] relevant=${relevant}" >&2
echo "relevant=${relevant}" >>"${output}"
