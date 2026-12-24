"""Resolve the Windows job split (pull request 5587) against the last split: main's side of both conflicts, then the review-rounds
step moves to checks-windows-merge-state, after the review state suite, with its row in FULL_OFF_READY_PR."""
import re

CI, PINS = ".github/workflows/checks.yml", "lint/test_windows_split.py"
RUN = "        run: python merge/test_merge_review_rounds.py\n"
CONFLICT = re.compile(r"^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n", re.S | re.M)

t = open(CI, encoding="utf-8").read()
ours = CONFLICT.search(t).group(1)
step = next(s + RUN for s in ours.split("\n\n") if s.endswith(RUN.rstrip("\n")) for s in [s[: -len(RUN) + 1]])
t = CONFLICT.sub(lambda m: m.group(2), t)
assert "python merge/test_merge_review_rounds.py" not in t, "the step stands elsewhere too"
anchor = "        run: python merge/test_merge_review_read.py\n"
assert t.count(anchor) == 1, t.count(anchor)
t = t.replace(anchor, anchor + "\n" + step.lstrip("\n"))
open(CI, "w", encoding="utf-8").write(t)

p = CONFLICT.sub(lambda m: m.group(2), open(PINS, encoding="utf-8").read())
old = '"python merge/test_merge_review_log.py", "python merge/test_merge_review_read.py"),\n'
assert p.count(old) == 1, p.count(old)
new = old.replace('review_read.py"),', 'review_read.py",') + " " * 52 + '"python merge/test_merge_review_rounds.py"),\n'
open(PINS, "w", encoding="utf-8").write(p.replace(old, new))
