"""mksmall.py <slug> <prior> <files> <hunt>: a lane script with no plan stage: tests, build, review, fix, fix check."""
import re, sys
slug, prior, files, hunt = sys.argv[1:5]
B = '/tmp/claude-0/s/536499221305/scratchpad/qs/'
s = open(B + 'lane-early-red-all.js').read()
def sub(a, b):
    global s
    assert a in s, a
    s = s.replace(a, b)
assert '`' not in prior + files + hunt
sub('early-red-all', slug)
sub('archive/lane/early-red-proof (the proof, never merged) | decision run-cancel | decision ci-wait-reads-run-status | briefs/early-exit-plan.md, a refuted and changed plan', prior)
sub('decision run-cancel | decision ci-wait-reads-run-status | briefs/early-exit-plan.md', prior)
sub(' and the plan it names (acts 2, 3, 4 and 6; act 5 is not in this lane)', '')
s, n = re.subn(r'Files: actions/ci-done-comment/test_comment\.py[^\n]*', lambda m: 'Files: ' + files, s); assert n == 1, n
s, n = re.subn(r'Hunt first for a way that a green or innocent[^\n]*', lambda m: hunt, s); assert n == 1, n
open(B + 'lane-%s.js' % slug, 'w').write(s)
