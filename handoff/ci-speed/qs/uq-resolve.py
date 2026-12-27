import re
P = re.compile(r'<<<<<<< [^\n]*\n(.*?)\|\|\|\|\|\|\| [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n', re.S)
D = 'docs/decisions/ci-wait-reads-run-status.md'
s = open(D, encoding='utf-8').read()
s, n = P.subn(lambda m: m[3], s)
assert n == 1, n
open(D, 'w', encoding='utf-8').write(s)
F = 'hooks/stall_watch.py'
s = open(F, encoding='utf-8').read()
ms = list(P.finditer(s))
assert len(ms) == 2, len(ms)
o1, t1 = ms[0][1], ms[0][3]
tail = o1.split('\n', 1)[1]          # ours after its first line: the unnamed confirm
assert tail.lstrip().startswith('if UNNAMED_CONFIRM'), tail
new1 = t1 + tail
o2 = ms[1][1]
old = 'confirms[ev[2]] = rec.get("cwd")'
line = [x for x in ms[1][3].splitlines(True) if 'confirms[ev[2]]' in x][0].strip()
assert o2.count(old) == 1
new2 = o2.replace(old, line)
s = s[:ms[0].start()] + new1 + s[ms[0].end():ms[1].start()] + new2 + s[ms[1].end():]
assert '<<<<<<<' not in s and '|||||||' not in s
open(F, 'w', encoding='utf-8').write(s)
