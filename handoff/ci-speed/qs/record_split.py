def sub(p, a, b):
    s = open(p).read()
    assert s.count(a) == 1, (p, s.count(a), a[:80])
    open(p, 'w').write(s.replace(a, b))


sub('docs/decisions/strict-run.md', '''## Status
''', '''Owner, 2026-12-24 19:11 CST, typed in the CI speed lane's chat. The question: degen has four server files that each pick more than half of its tests. May it have an exception row, or does it split the shared test class first? On the split: "this shudda been the obvious answer". So a wide `shared` line is fixed by a split, and no exception row is asked for while a split is possible.

## Status
''')
sub('skills/ci-hygiene/SKILL.md', 'A file every test reads stays: record it. A strict compliance run counts it as a miss until the owner grants a row in the exceptions list (decision `strict-run`) |', 'Look first at a test helper file that many tests import: move its light helpers (constants, fixtures, fakes) to a file that imports no product code. A strict compliance run counts each `shared` line as a miss, and a split is the fix (decision `strict-run`). A file every test reads stays: record it |')
