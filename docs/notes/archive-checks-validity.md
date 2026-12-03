# An archive kept as "real" without a validity check

Found 2026-12-02 by the Mac lane, during PR 4057's cleanup.

The lane archived three uncommitted merge-tool tests from a detached agent worktree as "real",
because main did not have them. One of them asserted behaviour the owner had overruled five minutes
after the ruling it cited (decision `merge-needs-current-base`, owner 15:31 and 15:36 CST Nov 23).
The other two were already covered on main. The owner had the archive branch deleted.

Proposed check: before uncommitted work is kept as "real", read each claim against the newest
ruling on the same question and against main's existing cases. Proposed as `step:archive-checks-validity`.
This stays a note until the mistake happens again (rule `roles-findings-are-debts-or-notes`).
