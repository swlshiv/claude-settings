import re

P = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest/lint/compliance_probes.py'
s = open(P).read()
pat = re.compile(r'<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n', re.S)
parts = pat.findall(s)
assert len(parts) == 2, len(parts)
ours, theirs = parts[1]
head = '    def draft_load(self, job, root, files):\n'
old = '    def draft_load(self, job):\n'
assert ours.endswith(head) and theirs.endswith(old)
joined = iter([parts[0][0] + parts[0][1], ours[:-len(head)] + theirs[:-len(old)] + head])
s = pat.sub(lambda m: next(joined), s)
open(P, 'w').write(s)
