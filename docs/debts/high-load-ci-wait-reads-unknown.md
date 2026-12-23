# Under high load, a ci-job wait is killed and reads unknown

**What.** Under high load, the ready step's ci-job runs each wait in the load brake. The waits run inside the merge tool's time limit, so they are killed, print nothing, and read unknown. Seen on #4720 at 21:37 CST on 2026-12-12, at load 60 on 15 cores. The cause is likely, not seen directly.

**Where.** `bin/ci-job`, the waits inside the tree run, and the merge tool's `sh` in `merge/merge.py` (no time limit outside a hook unless its caller passes `hang`).

**Decision.** `none`.

**Retire.** A ci-job wait does not count against the time limit, or the wait runs once before the limit starts. The case that shows it is in `lint/test_ci_job.py`.

Seen: 2026-12-12 x1
