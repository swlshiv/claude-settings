#!/usr/bin/env bash
# Alarm when the newest completed run of any (workflow, event group) on BRANCH is red, or when any run in the 100-run window holds a
# job cancelled at its time cap. The verdict is clear_rule.py `judge`, the one home of the selection (which runs decide, what clears a
# red run, what makes a job red), which merge/merge.py calls too; this file fetches and prints. Groups and the judged
# events are in events.json. A run is red on conclusion failure, timed_out or startup_failure; a cancelled run is never red. A red run is
# cleared only by a newer green run of another group (clear_rule.py, with its cost: jobs reads
# of the runs it compares and one read of the workflow file at the clearing run's head). A re-run in flight is unknown,
# never green: the older run under it is the one being re-run.
# Cap end (owner, page items 549 a and 588 a, ruling R53): clear_rule.py `alarm_wakes` names each job a cancel stopped after it ran its whole
# job-level timeout-minutes (a job with none has GitHub's 360), in a cancelled or failed run's newest attempt and in every earlier attempt of a
# re-run, cleared or not. Each attempt with a cap end is woken through wake.sh: a comment on the merged pull request that holds the run's
# commit, once per KEY `cap:<run id>:<attempt>` (its hidden marker is the memory), and no issue. A red run still opens the issue "CI red on
# BRANCH" through issue.sh; the issue names the red runs only. A commit with no merged pull request cannot be woken: wake.sh exits non-zero,
# and after every attempt was handled this script prints its verdict and exits 1, naming the run id and attempt. The same exit repeats on every run until that run leaves the 100-run window.
# A cap end that cannot be judged is unknown, never green: an attempt with no jobs, a cancelled job with an end time and no start time or a start time and no end time, and a
# cancelled job that the workflow file at the run's head does not name or gives a timeout-minutes that is no plain number (clear_rule.py
# alarm_wakes). A cancelled push run that a newer run replaced, with no job started, is no case of it.
# Cost per alarm, besides the clear's reads: one jobs read for each cancelled and each failed run of the 100-run window (a bound of 100, and no
# measure), one per earlier attempt of a re-run, one contents read of the workflow file at a run's head when one of its jobs was cancelled
# after a full minute, and one python3 start (the same one). Every run of this script calls wake.sh for each attempt with a cap end in the window, woken before or not, so these reads repeat
# each cycle until the run leaves the window: per such attempt one pulls read (before the marker check), then one comments read per 100 comments of its pull request and at most one comment
# write, only when the marker is absent (wake.sh). No long-lived process starts; the files written are temp cache files in a folder this
# script removes on exit, and a failed wake appends one message to GITHUB_STEP_SUMMARY.
# Needs python3 (stdlib only), gh, jq and clear_rule.py and wake.sh beside this file; no checkout. Env: BRANCH, SELF (this workflow's name,
# left out), GH_TOKEN, GITHUB_REPOSITORY. Exit 0, except 1 when a cap end could not be woken. Prints "green", "red", "alarm" (a cap end and no
# red run) or "unknown"; a failed read or write is unknown, never red.
set -o pipefail
here="$(cd "$(dirname "$0")" && pwd)"
branch="${BRANCH:-main}"
unknown() { echo unknown; echo "::warning::ci-alarm: $1"; exit 0; }
# In-flight runs are fetched too (no --status): the judge needs a re-run in flight above an older run.
runs="$(gh run list --repo "$GITHUB_REPOSITORY" --branch "$branch" \
  --limit 100 --json workflowName,workflowDatabaseId,databaseId,conclusion,createdAt,url,event,headSha,status,attempt)" \
  || unknown "gh run list failed"
jq -e 'type == "array"' >/dev/null 2>&1 <<<"$runs" || unknown "gh run list gave no list of runs"
# Only workflow files under .github/workflows count, whatever their state but "deleted": clear_rule.py reads this list.
wf="$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows" --paginate)" || unknown "gh api workflows failed"
flows="$(jq -e -s 'if length > 0 and all(.[]; (.workflows | type) == "array") then [.[].workflows[]] else empty end' <<<"$wf" 2>/dev/null)" \
  || unknown "gh api workflows gave no list of workflows"
cache="$(mktemp -d)" || unknown "could not make a temp dir"
trap 'rm -rf "$cache"' EXIT
printf '%s' "$runs" > "$cache/runs"
printf '%s' "$flows" > "$cache/flows"
res="$(python3 "$here/clear_rule.py" --judge "$cache/runs" --flows "$cache/flows" --repo "$GITHUB_REPOSITORY" --self "${SELF:-}" \
  --branch "$branch" --wakes "$cache/wakes")" || unknown "clear_rule.py failed"
verdict="${res%%$'\n'*}"
detail="${res#"$verdict"}"
detail="${detail#$'\n'}"
case "$verdict" in
  green) echo green; exit 0 ;;
  unknown) unknown "$detail" ;;
  red|alarm) ;;
  *) unknown "clear_rule.py gave no verdict" ;;
esac
# A red run opens the issue; a cap end with no red run opens none (owner, R53). issue.sh prints nothing on success and `unknown` plus
# a warning when the issue write fails.
if [ "$verdict" = red ]; then
  res="$(bash "$here/issue.sh" "CI red on $branch" "$(printf 'Latest run is red on %s:\n\n%s' "$branch" "$detail")")"
  if grep -qx unknown <<<"$res"; then verdict="$res"; fi
fi
# Each cap-end attempt wakes the batch runner whatever the verdict. wake.sh's stdout would break the verdict line, so it goes to stderr.
while IFS= read -r note; do
  [ -n "$note" ] && echo "::warning::ci-alarm: $note"
done < <(jq -r '.notes[]?' "$cache/wakes" 2>/dev/null)
unwoken=""
while IFS= read -r w; do
  [ -n "$w" ] || continue
  key="$(jq -r .key <<<"$w")"
  REPO="$GITHUB_REPOSITORY" BASE="$branch" SHA="$(jq -r .sha <<<"$w")" KEY="$key" TEXT="$(jq -r .text <<<"$w")" bash "$here/wake.sh" >&2 \
    || unwoken+="${unwoken:+, }${key#cap:}"
done < <(jq -c '.wakes[]?' "$cache/wakes" 2>/dev/null)
echo "$verdict"
[ -z "$unwoken" ] || { echo "::error::ci-alarm: the cap end of run:attempt $unwoken could not be woken" >&2; exit 1; }
