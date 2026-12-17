# A failed ancestor read reads as unknown, and nothing retries it

**What.** `hooks/git_reads.py` `_git` runs each git read with a 10 s timeout, and returns None on any exception, a timeout included. `branch_is_ancestor` returns None when `_git` returns None, and on any git exit other than 0 or 1; None means unknown. `merge/merge.py` `holds_base` then prints "cannot read whether ... (an unreadable revision, or a shallow clone: run `git fetch --unshallow`)". No read is retried. Two causes give that same text:

- A timeout, the first hypothesis. Reported, not measured here: pull request 4906 (`merge 4906 --ready`) ended UNKNOWN twice, at 21:12 and 21:14 CST on 2026-12-16, and passed on run 3 with nothing changed. Measured at 21:37 CST on 2026-12-16, in the session with id local_cbd47aee-10e8-4063-97a6-f4c0c797432d: the ancestor read took 0.03 to 0.09 s, even at load average 82. It could not reproduce a 10 s timeout.
- A transient exit 128, when a concurrent fetch rewrites a ref during the read. Unmeasured.

Whether the shallow remedy fits either cause is unmeasured. Read on origin/main at commit f0dee96f34. Harm: a ready PR reads UNKNOWN, and the refusal names a cause that may not be the true one.

**Where.** `hooks/git_reads.py`: `_git`, and `branch_is_ancestor`, which returns its None. `merge/merge.py`: `ancestor`, which wraps `branch_is_ancestor`, and `holds_base`, which prints the message.

**Decision.** `merge-needs-current-base` (the ready-time check that `holds_base` reads).

**Retire.** Red cases in `merge/test_merge.py`: an ancestor read that times out, and one that exits 128, each make one retry. A read that fails again reads UNKNOWN, and its refusal names the cause the read saw (a timeout, or git exit 128). Written at close, the cases fail on the current code, which has no retry and gives one refusal text for both causes.

Seen: 2026-12-16 x1
