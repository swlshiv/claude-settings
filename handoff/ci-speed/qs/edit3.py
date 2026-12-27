p = 'docs/decisions/sim-test-is-the-one-boot-path.md'
o = "Only the tool's own process runs the cleanup: a forked child that a signal ends before it resets the traps releases nothing, unless its read of its own pid gives nothing."
n = "Only the tool's own process runs the cleanup (read `cleanup` in `bin/sim-test`): a forked child that a signal ends before it resets the traps releases nothing, unless its read of its own pid gives nothing."
s = open(p, encoding='utf-8').read()
assert s.count(o) == 1
open(p, 'w', encoding='utf-8').write(s.replace(o, n))
print('edited')
