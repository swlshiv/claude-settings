"""Throwaway probe: run the guard suite through the debt check's own scratch() and run_span(), and print the whole output."""
import re
import sys

checker, repo, head = sys.argv[1:4]
sys.path.insert(0, checker + "/lint")
import check_debt_retire as cdr

kept = []
read_log = cdr.read_log


def keep(log):
    text = read_log(log)
    kept.append(text)
    return text


cdr.read_log = keep
with cdr.scratch(repo, head) as tree:
    if not tree:
        sys.exit("no scratch worktree")
    got = cdr.run_span(tree, "hooks/" + "test_guard.py")
text = kept[0] if kept else ""
print("::group::whole output")
print(text)
print("::endgroup::")
lines = text.splitlines()
print("PROBE verdict:", got)
for i, line in enumerate(lines):
    if re.match(r"\s*(FAIL|ERROR|Traceback)\b", line):
        print("PROBE %d: %s" % (i, "\n".join(lines[i:i + 4])[:1500]))
sys.exit(1 if got else 0)
