# A timed-out ancestor read says the clone is shallow, and nothing retries it

**What.** `hooks/git_reads.py` `_git` runs each git read with a 10 s timeout, and returns None on any exception, a timeout included. `branch_is_ancestor` passes that None on as unknown. `merge/merge.py` `holds_base` then prints "cannot read whether ... (an unreadable revision, or a shallow clone: run `git fetch --unshallow`)". A timed-out read therefore reads as a shallow clone, and no read is retried. Reported, not measured here: `merge 4906 --ready` ended UNKNOWN twice, at 21:12 and 21:14 CST on 2026-12-16, and passed on run 3 with nothing changed. A timeout is the hypothesis, unmeasured. Read on origin/main f0dee96f34. Harm: a ready PR reads UNKNOWN with a remedy that does not apply.

**Where.** `hooks/git_reads.py`: `_git`, and `branch_is_ancestor`, which returns its None. `merge/merge.py`: `ancestor`, which wraps `branch_is_ancestor`, and `holds_base`, which prints the message.

**Decision.** `merge-needs-current-base` (the ready-time check that `holds_base` reads).

**Retire.** A red case in `merge/test_merge.py`: a timed-out ancestor read prints "timed out" and makes one retry before it reads UNKNOWN. Written at close, the case fails on the current code, which has no retry and no timeout wording on this path.

Seen: 2026-12-16 x1
