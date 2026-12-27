#!/bin/sh
# Counts the no-rule lines of the pick check over the newest 20 changes, with the lane's code, in degen and mailaudit.
cd /home/user/claude-settings/.claude/worktrees/wf_efb3c6af-dfd-2 || exit 9
O=/tmp/claude-0/s/536499221305/scratchpad/qs
for pair in "degen degen" "mailaudit swlshiv/mailaudit"; do
  set -- $pair
  python3 skills/ci-hygiene/pick_check.py --root /home/user/$2 --profile $1 --count 20 > $O/pick-$1.txt 2> $O/pick-$1.err
  echo "$1 exit $? no-rule $(grep -c '^no-rule:' $O/pick-$1.txt) missing-test $(grep -c '^missing-test' $O/pick-$1.txt) shared $(grep -c '^shared:' $O/pick-$1.txt) $(grep '^skip-any' $O/pick-$1.txt)"
  grep -E '^ERROR' $O/pick-$1.txt | cut -c1-200
done
