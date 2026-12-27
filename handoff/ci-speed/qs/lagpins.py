import sys, os
W = '/home/user/claude-settings/.claude/worktrees/wf_04cfc811-88a-2'
sys.path.insert(0, W + '/lint')
import compliance_probes as c
fn = [n for n in dir(c) if n.startswith('lag_') and 'pin' in n] or [n for n in dir(c) if n.startswith('lag_')]
print(fn)
src = open(W + '/lint/compliance_probes.py').read()
i = src.index('found.append((rel, at + 1, bool(LAG_WHY')
name = src[:i].rsplit('\ndef ', 1)[1].split('(')[0]
print('reader', name)
import re
real = c.LAG_WHY
class Spy:
    def search(self, text):
        hit = real.search(text)
        print('   ', 'ok ' if hit else 'NO ', text[:330])
        return hit
c.LAG_WHY = Spy()
for d in ('swlshiv/banchi', 'swlshiv/mailaudit', 'home', 'ios-adblock', 'degen', 'q_max'):
    print('==', d)
    try:
        for row in getattr(c, name)('/home/user/' + d, __import__('subprocess').run(['git','-C','/home/user/'+d,'ls-files'],capture_output=True,text=True).stdout.split('\n')):
            print('  ', row)
    except Exception as e:
        print('  err', type(e).__name__, e)
