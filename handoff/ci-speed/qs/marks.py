"""marks.py <file>: in each conflict keep main's side, with the `reads:` markers of our side; prove nothing else differs from main."""
import re, subprocess, sys
p = sys.argv[1]
s = open(p).read()
pat = re.compile(r'<!-- hand:([a-z0-9-]+)[^>]*-->')
n = 0
while '<<<<<<< ' in s:
    a = s.index('<<<<<<< '); a2 = s.index('\n', a) + 1
    m = s.index('=======\n', a2); b = s.index('>>>>>>> ', m); b2 = s.index('\n', b) + 1
    ours, theirs = s[a2:m], s[m + 8:b]
    marks = {x.group(1): x.group(0) for x in pat.finditer(ours)}
    n += 1
    s = s[:a] + pat.sub(lambda x: marks.get(x.group(1), x.group(0)), theirs) + s[b2:]
open(p, 'w').write(s)
main = subprocess.run(['git', 'show', 'origin/main:' + p], capture_output=True, text=True).stdout
strip = lambda t: pat.sub(lambda x: '<!-- hand:%s -->' % x.group(1), t).splitlines()
print('conflicts:', n, '| rows:', len(pat.findall(s)), '| with reads:', len(re.findall(r'<!-- hand:[^>]*reads:', s)))
gone = [x for x in strip(main) if x not in set(strip(s))]
new = [x for x in strip(s) if x not in set(strip(main))]
print('main lines missing:', len(gone), '| lines not on main:', len(new))
for x in gone + new: print('  ', x[:220])
