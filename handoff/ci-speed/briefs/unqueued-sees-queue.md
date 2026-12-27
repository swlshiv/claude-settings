# Lane `lane/unqueued-sees-queue`: the green, unqueued check sees a pull request that is in the queue

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: the head of lane/ci-wait-right-repo when that is not on main yet (it edits the same file), else today's origin/main.

**Two false asks of rule `green-unqueued`** (hooks/stall_watch.py, `Unqueued`, `unqueued_pr`; decision ci-wait-reads-run-status):
1. It does not see a `merge N --confirm` that ran in the background. It blocked banchi's cloud session on pull request 1360 and about seven times on 1387, each time with the pull request in the merge queue already (mail ab542e75eca5, 16:57 CST Dec 26, 2026; recorded with guard-outcome). In the cloud nearly every merge call runs in the background, since a long foreground call is refused while other work runs. Find why some background calls are seen and some not: this session's own background confirms of 5884 to 5927 were seen.
2. Debt `stop-asks-refused-in-hold`: while the compaction audit holds a session, the check asks for a merge that the guard refuses. Seen again 15:20 CST Dec 26, 2026: six Stop blocks in a row for pull request 5915, and one for the mail waiter.

**The harm to keep stopping:** a session that ends its turn with its own green pull request never queued.

**What the plan must settle:** where a background call's own output stands (the task's output file, the notice of its end) and what line proves the queue ("merge: enqueued, not merged"); what the check reads while the call still runs (a confirm that is running is not "not queued"); how it learns that a pull request left the queue again; how a Stop hook knows of the hold (the audit guard's own state, by its reader, never a copy).

**Files.** hooks/stall_watch.py and its suites, its planted faults. No new process, no new network read at a stop.

**Records.** decision ci-wait-reads-run-status, in place; the debt retired by its line.

**Done when:** red first: a confirm in the background that ended with the enqueued line, one that still runs, and an ask during the hold. Controls: a green pull request with no confirm at all; a background confirm that was refused or failed; a pull request that the queue dropped.
