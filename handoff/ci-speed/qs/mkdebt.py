"""mkdebt.py <slug> <prior> <files> <hunt>: a lane script with a plan and a refuter, from lane-verified-needs-run.js."""
import re, sys
slug, prior, files, hunt = sys.argv[1:5]
B = '/tmp/claude-0/s/536499221305/scratchpad/qs/'
s = open(B + 'lane-verified-needs-run.js').read()
def sub(a, b):
    global s
    assert a in s, a
    s = s.replace(a, b)
assert '`' not in prior + files + hunt
sub('verified-needs-run', slug)
sub('debt act-beside-its-refused-check | decision claims-carry-backing | decision mutants-one-file-per-rule', prior)
sub('Files: the guard suite (tests/guard/), GUARD_MODULE_FAMILIES in hooks/mutate_guard.py, and a new file under hooks/mutants/ once the code exists', 'Files: ' + files)
s, n = re.subn(r'Hunt first for a false refusal: [^\n]*', lambda m: hunt, s)
assert n == 1, n
open(B + 'lane-%s.js' % slug, 'w').write(s)
