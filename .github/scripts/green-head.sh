#!/usr/bin/env bash
# Prints the head sha of a pull request's newest earlier fully green run of one workflow, for ci-scope.sh (env GREEN_HEAD), for actions/queue-scope (with BEFORE_RUN, draft_proven) and for the
# draft run's selector (lane-touched-tests.yml, which passes the draft workflow's env below). Prints one line. The line is the sha only when
# the newest earlier run (event pull_request, a head sha other than HEAD_SHA) is completed, concluded success, and each job of
# REQUIRED_JOBS concluded success too. In every other case the line is empty: no earlier run, a red, running or cancelled newest run
# (an older green run never counts when a newer run is not green), a skipped required job (a draft run of `checks` on a base with no merge queue), a gh error or
# malformed JSON. Unknown is never green. Always exits 0.
# Inputs (env): REPO (owner/name), PR (number), HEAD_SHA, GH_TOKEN (read by gh). Optional: WORKFLOW (default checks.yml), REQUIRED_JOBS
# (space-separated job names, default "scope all-jobs-passed"), HEAD_REF (the pull request's branch: the runs read then asks only for
# that branch, so the workflow's newest 100 runs of other branches cannot hide this pull request's run).
# BEFORE_RUN (a run id), when set: the run read is instead the newest run of HEAD_SHA itself with a smaller id (queue-scope.sh's draft_proven). A value that is not a number
# prints an empty line.
# Cost: one runs read and one jobs read per run. Fork pull requests list no pull_requests on their runs, so they print an empty line.
set -u
none() { printf '\n'; exit 0; }
[ -n "${REPO:-}" ] && [ -n "${PR:-}" ] && [ -n "${HEAD_SHA:-}" ] || none
command -v gh >/dev/null 2>&1 && command -v jq >/dev/null 2>&1 || none

workflow=${WORKFLOW:-checks.yml}
required=${REQUIRED_JOBS:-scope all-jobs-passed}
# The workflow is a file name in a URL path: nothing else is read.
case "$workflow" in ''|*[!A-Za-z0-9._-]*) none ;; esac
before=${BEFORE_RUN-}
if [ -n "${BEFORE_RUN+set}" ]; then
  case "$before" in ''|*[!0-9]*) none ;; esac
fi
query="event=pull_request&per_page=100"
if [ -n "${HEAD_REF:-}" ]; then
  branch=$(jq -rn --arg b "$HEAD_REF" '$b | @uri' 2>/dev/null) || none
  [ -n "$branch" ] || none
  query="$query&branch=$branch"
fi

runs=$(gh api "repos/$REPO/actions/workflows/$workflow/runs?$query" 2>/dev/null) || none
# The newest earlier run of this pull request, whatever its state: only its own conclusion can make it green.
pick=$(printf '%s' "$runs" | jq -r --arg pr "$PR" --arg head "$HEAD_SHA" --arg before "$before" '
  [.workflow_runs[]
   | select(.event == "pull_request" and (if $before == "" then .head_sha != $head else .head_sha == $head and .id < ($before | tonumber) end) and any(.pull_requests[]?; (.number | tostring) == $pr))]
  | sort_by(.created_at) | reverse | .[0] // empty
  | select(.status == "completed" and .conclusion == "success")
  | "\(.id) \(.head_sha)"' 2>/dev/null) || none
run_id=${pick%% *}
sha=${pick#* }
case "$run_id" in ''|*[!0-9]*) none ;; esac
case "$sha" in ''|*[!0-9a-f]*) none ;; esac

jobs=$(gh api "repos/$REPO/actions/runs/$run_id/jobs?per_page=100" 2>/dev/null) || none
ok=$(printf '%s' "$jobs" | jq -r --arg names "$required" '
  ($names | split(" ") | map(select(length > 0))) as $req
  | .jobs as $jobs
  | ($req | length) > 0 and all($req[]; . as $n | [$jobs[] | select(.name == $n and .conclusion == "success")] | length == 1)' 2>/dev/null) || none
[ "$ok" = true ] || none
printf '%s\n' "$sha"
