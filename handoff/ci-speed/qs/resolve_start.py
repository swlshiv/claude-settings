import re
p='lint/compliance_probes.py'
s=open(p,encoding='utf-8').read()
a=s.index('<<<<<<< HEAD\n'); b=s.index('>>>>>>> origin/main\n')+len('>>>>>>> origin/main\n')
s=s[:a]+'''  the child, in place: one table, columns Group, Score, Gold standard, Gap, Source.
strict: every group but scorecard and lag, and lint/find_copies.py, over one child in this process (decision
  `strict-run`). strict does not count the `lag` group yet: read all of its items in the start line or with `lag`.
'''+s[b:]
assert '<<<<<<<' not in s
open(p,'w',encoding='utf-8').write(s)
p='skills/compliance-check/SKILL.md'
s=open(p,encoding='utf-8').read()
a=s.index('<<<<<<< HEAD\n'); b=s.index('>>>>>>> origin/main\n')+len('>>>>>>> origin/main\n')
s=s[:a]+'''Run it last, after step 4, with the scorecard committed and a clean tree. Its output is the verdict. It is not input for
`scorecard`: pipe each probe's own output there.

`python3 <parent>/lint/compliance_probes.py strict <child root>` runs every probe but `scorecard` and `lag`, and the copy
'''+s[b:]
old='probe, in one call (decision `strict-run`). It sets the base'
assert s.count(old)==1
s=s.replace(old,'probe, in one call (decision `strict-run`). It does not count the `lag` group yet: read all of its items in the start\nline of the child, or with `lag`. It sets the base')
open(p,'w',encoding='utf-8').write(s)
