#!/usr/bin/env bash
# The one home of the merge queue read and the stage rules: actions/queue-scope/action.yml and .github/scripts/ci-scope.sh both run it.
#
# With no argument: prints true when the branch BASE_REF of REPO has a merge_queue rule, else false: one REST read of the branch's rules.
# An empty REPO or BASE_REF (a push or a queue run has no base branch) and a failed or unreadable read print false, so a
# caller keeps its full checks.
#
# With the argument `stage`: prints these lines, each name=true|false. Only a pull_request (EVENT) reads anything.
#   queued: the answer above.
#   pr_full: false on a draft (DRAFT=true) and on a queued base, where the queue's run runs the heavy jobs; else true. A failed rules read on a
#     ready pull request writes true, so a heavy job is never turned off without knowing a queue runs it.
#   draft_unqueued: true only on a draft whose base is not known to have a queue (a failed read included): that draft run proves nothing.
#   queued_ready: true only on the run of marking a draft ready (PR_ACTION) while the base has a queue.
#   draft_proven: true only on such a run when the newest earlier run of this head (PR, PR_HEAD, before GITHUB_RUN_ID) passed scope and
#     all-jobs-passed (.github/scripts/green-head.sh, which reads checks.yml and needs actions read). A red, running, missing or unreadable
#     earlier run writes false, so the lint jobs run and decide. Cost: two REST reads on each such run.
#
# Needs GH_TOKEN. Always exits 0 and writes no $GITHUB_OUTPUT: the caller owns its outputs.
queued() {
  if [ -n "${REPO:-}" ] && [ -n "${BASE_REF:-}" ] && rules=$(gh api "repos/$REPO/rules/branches/$BASE_REF?per_page=100" 2>/dev/null) &&
     printf '%s' "$rules" | python3 -I -c 'import json,sys; sys.exit(0 if any(r.get("type") == "merge_queue" for r in json.load(sys.stdin)) else 1)' 2>/dev/null; then
    echo true
  else
    echo false
  fi
}
if [ "${1:-}" != stage ]; then
  queued
  exit 0
fi

queue=false pr_full=true draft_unqueued=false queued_ready=false draft_proven=false
if [ "${EVENT:-}" = pull_request ]; then
  queue=$(queued)
  [ "$queue" = true ] && pr_full=false
  if [ "${DRAFT:-}" = true ]; then
    pr_full=false
    [ "$queue" = true ] || draft_unqueued=true
  elif [ "$queue" = true ] && [ "${PR_ACTION:-}" = ready_for_review ]; then
    queued_ready=true
    [ -n "$(HEAD_SHA="${PR_HEAD:-}" BEFORE_RUN="${GITHUB_RUN_ID:-}" bash "$(dirname "$0")/../../.github/scripts/green-head.sh")" ] && draft_proven=true
  fi
fi
printf '%s\n' "queued=$queue" "pr_full=$pr_full" "draft_unqueued=$draft_unqueued" "queued_ready=$queued_ready" "draft_proven=$draft_proven"
