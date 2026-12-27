p = "lint/compliance_probes.py"
s = open(p, encoding="utf-8").read()
tail = (" Under `strict` alone, the files of the child's\n"
        "  `test-pick: shared` exception row go in as `--also`, and their `also` lines judge the row (class Exceptions).\n")
assert s.count(tail) == 1
s = s.replace(tail, "\n")
old = "  of that check, on the child and grades its report. It runs the child's own `select` command. Out: a\n"
new = ("  of that check, on the child and grades its report. It runs the child's own `select` command. Under `strict` alone,\n"
       "  the files of the child's `test-pick: shared` exception row go in as `--also`, and their `also` lines judge the row\n"
       "  (class Exceptions). Out: a\n")
assert s.count(old) == 1
open(p, "w", encoding="utf-8").write(s.replace(old, new))
