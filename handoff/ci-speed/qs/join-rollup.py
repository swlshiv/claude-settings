p = 'skills/compliance-check/probes.md'
s = open(p, encoding='utf-8').read()
assert s.count('<<<<<<< ') == 1
a = s.index('<<<<<<< ')
m = s.index('=======\n', a)
b = s.index('>>>>>>> ', m)
b2 = s.index('\n', b) + 1
theirs = s[m + 8:b]
old = '`queue-ready`, `edited-tests`'
assert theirs.count(old) == 1
s = s[:a] + theirs.replace(old, '`queue-ready`, `rollup`, `edited-tests`') + s[b2:]
open(p, 'w', encoding='utf-8').write(s)
print('joined')
