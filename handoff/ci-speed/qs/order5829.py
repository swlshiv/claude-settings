import re
import sys

p = '/tmp/claude-0/s/536499221305/scratchpad/qs/pr-push-guard.md'
s = open(p).read()
retire = ''.join(line + '\n' for line in s.splitlines() if line.startswith('Retire-run:'))
body = re.sub(r'\n+Retire-run:.*', '', s).rstrip('\n')
head, tail = body.split('\n\n🤖 Generated with', 1)
open(p, 'w').write(head + '\n\n' + retire + '\n🤖 Generated with' + tail + '\n')
sys.path[:0] = ['lint', 'hooks']
import check_debt_retire as d
t = open(p).read()
print(d.cites(t))
print(t[-620:])
