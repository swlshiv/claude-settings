"""Resolves the two clashing case rows of .github/scripts/ci-scope.sh: main's row, plus each path that this branch added to it."""
import re

P = '.github/scripts/ci-scope.sh'
s = open(P, encoding='utf-8').read()
pattern = re.compile(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/main\n', re.S)


def parts(row):
    found = re.fullmatch(r'( +)(\S+)\) (on=.*;;)\n', row)
    assert found, row[:80]
    return found.group(1), found.group(2).split('|'), found.group(3)


def merged(match):
    indent, ours, tail = parts(match.group(1))
    _indent, theirs, tail2 = parts(match.group(2))
    assert tail == tail2
    extra = [p for p in ours if p not in theirs]
    print('only here:', extra)
    print('only on main:', [p for p in theirs if p not in ours])
    return indent + '|'.join(theirs + extra) + ') ' + tail + '\n'


s, count = pattern.subn(merged, s)
assert count == 2
open(P, 'w', encoding='utf-8').write(s)
