"""Joins both sides of the two conflicts in pick_check.py on lane/shared-row-by-path."""
import re

p = "skills/ci-hygiene/pick_check.py"
s = open(p, encoding="utf-8").read()
blocks = re.findall(r"<<<<<<< HEAD\n.*?>>>>>>> origin/main\n", s, re.S)
assert len(blocks) == 2
first = '''    said = set()  # (path, `all:` line) of each path that the picker gave every test
    held = set(mutate_shared._git(args.root, "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\\0"))
    also = sorted(set(args.also))
    defects, no_defects = planted_defects(args.root)
    asked, unread = defect_plan(defects, held, every)
    # All asks start before the first answer is read, so they run side by side. `selects` runs each path once.
    for path in ([path for change in history for path in change] + [path for path in also if path in held]
                 + [path for _, path, _ in asked]):
'''
second = '''    misses, broke, lost = defect_misses(args.root, parts, asked, is_test, every, selects, said)
    # A file that the history or --also holds too has its failed and missing lines already.
    broke = [line for line in dict.fromkeys(broke) if line not in failed + also_failed]
    out += failed + also_failed + broke + sorted(missing | lost)
    if failed:
        out.append("ERROR %d select run(s) failed, so there is no skip-any score" % len(failed))
    replayed, code, _ = replay(args.root, name, parts, is_test, every, selects, said)
    out += misses + unread + ([no_defects] if no_defects else [])
    out += ["note: %s %s" % item for item in sorted(said)]
    if failed or also_failed or broke or missing or lost or misses:
        code = 1
    elif not code and (unread or (no_defects or "").startswith("ERROR ")):
        code = 2
    return out + replayed, code
'''
s = s.replace(blocks[0], first).replace(blocks[1], second)
old = "when the path runs every test because no part names a test\nfor it,"
assert s.count(old) == 1
s = s.replace(old, "when the path runs every test because no part names a test\nfor it or the picker answers `all:`,")
open(p, "w", encoding="utf-8").write(s)
