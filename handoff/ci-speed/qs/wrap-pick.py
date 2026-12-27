p = "skills/ci-hygiene/pick_check.py"
s = open(p, encoding="utf-8").read()
old = """for it or the picker answers `all:`, or `also: <path> gone` when HEAD does not hold it. A listed test that does not exist gives `missing-test`, as for
a changed path. It changes no other line. A failed select gives `select-failed` and no `also` line.
"""
new = """for it or the picker answers `all:`, or `also: <path> gone` when HEAD does not hold it. A listed test that does not
exist gives `missing-test`, as for a changed path. It changes no other line. A failed select gives `select-failed` and
no `also` line.
"""
assert s.count(old) == 1
open(p, "w", encoding="utf-8").write(s.replace(old, new))
