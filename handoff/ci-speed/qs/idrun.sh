#!/bin/sh
# The quoted-id case red on the tree with no fix, then green with it.
cd /home/user/claude-settings/.claude/worktrees/compliance-rows-rest || exit 9
O=/tmp/claude-0/s/536499221305/scratchpad/qs
T=$(grep -n "plainly for a push, with an output" lint/test_compliance_probes.py | cut -d: -f1)
N=$(head -$T lint/test_compliance_probes.py | grep -oE "def test_\w+" | tail -1 | cut -c5-)
echo "case ChildCi.$N"
python3 lint/test_compliance_probes.py ChildCi.$N > $O/id-red.txt 2>&1; echo "no fix: exit $?"
grep -E "^(FAIL|AssertionError|FAILED|Ran)" $O/id-red.txt | cut -c1-260
python3 $O/rest1.py idcode
python3 lint/test_compliance_probes.py ChildCi.$N > $O/id-green.txt 2>&1; echo "with the fix: exit $?"
python3 lint/test_compliance_probes.py StrictExceptions Strict > $O/id-strict.txt 2>&1; echo "strict classes: exit $?"
grep -E "^(FAIL|ERROR|FAILED|Ran|OK)" $O/id-strict.txt | cut -c1-200
