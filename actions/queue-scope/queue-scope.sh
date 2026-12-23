#!/usr/bin/env bash
# Prints true when the branch BASE_REF of REPO has a merge_queue rule, else false: one REST read of the branch's rules.
# The one home of this read: actions/queue-scope/action.yml and .github/scripts/ci-scope.sh both run it.
# An empty REPO or BASE_REF (a push or a queue run has no base branch) and a failed or unreadable read print false, so a
# caller keeps its full checks. Needs GH_TOKEN. Always exits 0 and writes no $GITHUB_OUTPUT: the caller owns its outputs.
if [ -n "${REPO:-}" ] && [ -n "${BASE_REF:-}" ] && rules=$(gh api "repos/$REPO/rules/branches/$BASE_REF?per_page=100" 2>/dev/null) &&
   printf '%s' "$rules" | python3 -I -c 'import json,sys; sys.exit(0 if any(r.get("type") == "merge_queue" for r in json.load(sys.stdin)) else 1)' 2>/dev/null; then
  echo true
else
  echo false
fi
