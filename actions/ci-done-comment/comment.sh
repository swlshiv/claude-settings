#!/usr/bin/env bash
# Posts a PR comment for a red run; a merge queue run gets none (below). With JOB set (a failing job's own last step), it names that
# job at once, so the watcher wakes while other jobs run. Without JOB (the run-end job), it names
# each job that ended failure or cancelled and was not already announced for this run attempt.
# Prints the body and posts nothing when CI_DONE_DRY=1 (the test seam; ANNOUNCED is then a
# space-separated job list). A green run prints nothing and posts nothing. A skipped job is not
# red: the scope job skips jobs a change does not need. A failed post warns and exits 0, because
# a red job here wakes no one either.
set -euo pipefail
post() { # $1 = body
  if [ "${CI_DONE_DRY:-}" = 1 ]; then printf '%s\n' "$1"; return 0; fi
  gh pr comment "$PR" --repo "$REPO" --body "$1" || echo "::warning::CI done comment not posted on PR $PR"
}
# The comment names a job by the label of its check row, from the workflow files at WORKFLOWS (lint/workflow_steps.py
# folder_job_names, the one home of the map). With no folder, no reader or no checkout, the job keeps its id. The marker
# keeps the id: the run-end read matches on it.
names=''
if [ -n "${WORKFLOWS:-}" ]; then
  for py in python3 python; do
    names="$("$py" -c 'import json, sys; sys.path.insert(0, sys.argv[1]); from workflow_steps import folder_job_names; print(json.dumps(folder_job_names(sys.argv[2])))' \
      "$(dirname "${BASH_SOURCE[0]}")/../../lint" "$WORKFLOWS" 2>/dev/null)" && break
  done
fi
[ -n "$names" ] || names='{}'
label=''
[ -z "${JOB:-}" ] || label="$(jq -nr --argjson n "$names" --arg j "$JOB" '$n[$j] // $j' | tr -d '\r')" || label="$JOB"
# A merge queue run gets no PR comment. With EARLY_RED exactly `true`, a failing job of the front entry (its group's base
# commit is on the base branch already) posts the required check red on the group's head, so the queue drops the entry while the run goes on. The
# conclusion is a fixed word: this route can never post a pass. An entry behind others posts nothing, so it can still be
# re-run to green. A failed read or post only warns: the job is red already (decision run-cancel, a trial).
if [ "${EVENT:-}" = merge_group ]; then
  [ -n "${JOB:-}" ] && [ "${EARLY_RED:-}" = true ] && [ "${CI_DONE_DRY:-}" != 1 ] || exit 0
  status="$(gh api -X GET "repos/${REPO}/compare/${BASE_REF#refs/heads/}...${BASE_SHA}" --jq .status)" \
    || { echo "::warning::the group's base could not be read, so no early check is posted"; exit 0; }
  case "$status" in behind|identical) ;; *) exit 0 ;; esac
  name="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from required_check import REQUIRED_CHECK; print(REQUIRED_CHECK)' \
    "$(dirname "${BASH_SOURCE[0]}")/../../hooks")" \
    && gh api -X POST "repos/${REPO}/check-runs" -f name="$name" -f head_sha="$GROUP_SHA" -f status=completed \
      -f conclusion=failure -f details_url="$RUN_URL" -f "output[title]=CI job ${label} failed" -f "output[summary]=${RUN_URL}" >/dev/null \
    || echo "::warning::the early red check was not posted"
  exit 0
fi
if [ -n "${JOB:-}" ]; then
  post "<!-- ci-done -->
<!-- ci-job:${JOB} -->
CI job ${label} failed on ${SHA:0:7}. Other jobs run on.
Run: ${RUN_URL}"
  exit 0
fi
announced="${ANNOUNCED:-}"
if [ "${CI_DONE_DRY:-}" != 1 ]; then
  # One read per run: the comments this run attempt already posted name their jobs in a marker.
  announced="$(gh api --paginate "repos/${REPO}/issues/${PR}/comments" \
    --jq ".[] | select(.body | contains(\"${RUN_URL}\")) | .body | capture(\"<!-- ci-job:(?<j>[^ ]+) -->\").j" 2>/dev/null | tr '\n' ' ' || true)"
fi
red="$(echo "$NEEDS" | jq -r --arg a "$announced" --argjson n "$names" '($a | split(" ")) as $done
  | [to_entries[] | select(.value.result == "failure" or .value.result == "cancelled")
  | select(.key as $k | $done | index($k) | not) | "\($n[.key] // .key) (\(.value.result))"] | join(", ")')"
[ -n "$red" ] || { echo "No red job: no comment."; exit 0; }
post "<!-- ci-done -->
CI finished red on ${SHA:0:7}: ${red}.
Run: ${RUN_URL}"
