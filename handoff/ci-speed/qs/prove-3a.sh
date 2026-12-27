#!/bin/sh
# Runs the 3a template case green, then red with the template's old line back in place, then restores the template.
cd /home/user/claude-settings/.claude/worktrees/wf_60d4fc21-39b-2 || exit 9
T=ChildCi.test_the_3a_template_skips_the_slow_check_only_when_grep_finds_no_match
F=skills/ci-hygiene/snippets.md
KEEP=/tmp/claude-0/s/536499221305/scratchpad/qs/snippets.keep
python3 lint/test_compliance_probes.py "$T" > /tmp/claude-0/s/536499221305/scratchpad/qs/3a-green.txt 2>&1; echo "now: exit $?"
cp "$F" "$KEEP"
python3 - "$F" <<'E'
import sys
s = open(sys.argv[1]).read()
new = '|| { [ $? -ne 1 ] || slow=false; }'
assert s.count(new) == 1
open(sys.argv[1], 'w').write(s.replace(new, '|| slow=false'))
E
python3 lint/test_compliance_probes.py "$T" > /tmp/claude-0/s/536499221305/scratchpad/qs/3a-red.txt 2>&1; echo "old template: exit $?"
grep -E "^FAIL|AssertionError" /tmp/claude-0/s/536499221305/scratchpad/qs/3a-red.txt | cut -c1-200
cp "$KEEP" "$F"
git status --short
