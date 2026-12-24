#!/bin/zsh
# The pre-push checks for the current checkout, run side by side. Prints one verdict line per check.
S=/private/tmp/claude-501/s/940648382709/scratchpad
M=${1:-origin/main}
export BASE_SHA=$(git merge-base HEAD $M)
run() { local n=$1; shift; "$@" > $S/q-$n.log 2>&1; echo "$n exit $?"; }
git rev-parse HEAD
( run cites python3 lint/stale_cites.py --range $M...HEAD
  run glossary python3 lint/check_glossary.py
  run slugs python3 lint/check_record_slugs.py ) &
( run undo python3 lint/check_silent_undo.py
  run ruff ruff check merge hooks lint
  PR_BODY="$(cat $S/${B:-p2-pr-body.md})" run aligned python3 lint/compliance_probes.py aligned . ) &
run copied python3 lint/check_copied_lists.py --base $BASE_SHA &
run comments python3 lint/check_comment_narration.py --base $M &
run redrun python3 lint/check_red_run.py --base $M &
run ruleaudit python3 lint/rule_audit.py &
run cases python3 $S/casecheck.py $M &
wait
for n in comments redrun ruleaudit cites glossary slugs undo ruff aligned copied cases; do echo "== $n"; tail -n 4 $S/q-$n.log | cut -c1-300; done
