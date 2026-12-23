import sys
p = "hooks/test_guard.py"
t = open(p, encoding="utf-8").read()
cond = '        if "guard_merge" in sys.modules:'
assert t.count(cond) == 1
if sys.argv[1] == "old":
    lines = t.split("\n")
    at = next(k for k, x in enumerate(lines) if x.startswith(cond))
    assert "HOOK_START" in lines[at + 1]
    del lines[at:at + 2]
    t = "\n".join(lines)
elif sys.argv[1] == "once":
    t = t.replace(cond, '        if "guard_merge" in sys.modules and label == logs[0][0]:')
open(p, "w", encoding="utf-8").write(t)
