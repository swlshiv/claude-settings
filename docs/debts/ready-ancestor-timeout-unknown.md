# A transient exit 128 on the ancestry read reads as unknown, and nothing retries it

**What.** PR 4955 took the 10 s cap off the ancestry read and made `holds_base` name the true cause (a timeout, git could not start, git's own exit code with its `fatal:` line, or a shallow clone). It added no retry. Still open: `merge 4906 --ready` ended UNKNOWN twice (21:12 and 21:14 CST on 2026-12-16) and passed on run 3 with nothing changed, and no cause was ever captured. The read took 0.03 to 0.09 s even at load average 82 (measured 21:37 CST on 2026-12-16), so a timeout is unproven. A transient exit 128, when a concurrent fetch rewrites a ref during the read, fits the same symptom and is unmeasured. Harm: a ready PR reads UNKNOWN once and passes on a rerun, and the refusal is wrong until its text says "git exited 128".

**Where.** `hooks/git_reads.py`: `branch_ancestry`, which gives the cause, and `branch_is_ancestor`, which returns its None. `merge/merge.py`: `ancestry`. `merge/merge_heal.py`: `holds_base`, which prints the text.

**Decision.** `merge-needs-current-base` (the ready-time check that `holds_base` reads). The cap lift rests on `hang-stop` (no arbitrary time limits, only hangs; its row is in `time-limits-end-hangs-only`).

**Retire.** The owner rules that one retry on exit 128 is wanted, and `merge/test_merge.py::HoldsBaseCause` holds a case where git exits 128 once and then answers: the ready run reads the answer of the second read. Or the owner rules no retry is wanted, and this debt is deleted. A measured sighting of the text "git exited 128" in a real ready run decides which.

Seen: 2026-12-16 x1
