import re
P='docs/decisions/hang-stop.md'
s=open(P).read()
m=re.search(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/main\n',s,re.S)
o,t=m.group(1),m.group(2)
K='- A child repo has no `bin/hang-shell`'
line=[l for l in o.splitlines(True) if l.startswith(K)][0]
old=[l for l in t.splitlines(True) if l.startswith(K)][0]
s=s[:m.start()]+t.replace(old,line)+s[m.end():]
assert '<<<<<<<' not in s and '>>>>>>>' not in s
open(P,'w').write(s)
