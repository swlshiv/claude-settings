#!/bin/sh
# The start line's case red, then green with the code; then the whole probe suite, and the suites of the other joined files.
cd /home/user/claude-settings/.claude/worktrees/compliance-rows-rest || exit 9
O=/tmp/claude-0/s/536499221305/scratchpad/qs
T=ChildLag.test_a_file_that_cannot_be_read_is_unknown
echo "base $(git rev-parse --short=10 HEAD)"
python3 $O/join3b.py test
python3 lint/test_compliance_probes.py $T > $O/b-red.txt 2>&1; echo "case on the old code: exit $?"
grep -E "^(AssertionError|FAILED|Ran)" $O/b-red.txt | cut -c1-240
python3 $O/join3b.py code
python3 lint/test_compliance_probes.py $T > $O/b-green.txt 2>&1; echo "case with the code: exit $?"
for f in lint/test_workflow_steps.py lint/test_check_glossary.py merge/test_merge_split_loader.py lint/test_find_copies.py; do
  [ -f $f ] || { echo "no $f"; continue; }
  python3 $f > $O/b-$(basename $f .py).txt 2>&1; echo "$f: exit $?"
done
python3 lint/test_compliance_probes.py > $O/b-all.txt 2>&1; echo "whole probe suite: exit $?"
grep -E "^(FAIL|ERROR|AssertionError|FAILED|Ran|OK)" $O/b-all.txt | cut -c1-260 | tail -40
