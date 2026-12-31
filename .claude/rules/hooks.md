---
paths:
  - "hooks/**"
  - "janitor/**"
---

# Hooks and janitor

Rule `outcomes-mechanize-rules` (root CLAUDE.md) lets tracking, logging, monitoring or measuring that we build read on demand, inside a process already running. It never allows a read on every tool call. A timer that we build is allowed only when its record shows it costs less than it saves. An allowed timer starts no new long-lived process. The limits on tracking, logging, monitoring, measuring and timers cover what we build. They do not bar a tool the owner chooses to run. Watching must cost less than what it watches.

Owner ruling `stall-watch-exceptions-180a` (page item 180, Cockpit item 180, pick a, 2026-11-06 12:19 CST) names three exceptions to that rule: the stall watcher, CI wake and the daily job. Each has a stated cost in its decision record and a cost test. Root CLAUDE.md does not name them yet (step `claude-md-timer-exceptions`, pending the owner's exact text).

Each exception has one status:

- **Ruled:** named by ruling `stall-watch-exceptions-180a`, with a stated cost and a cost test.
- **Unmeasured:** the cost is stated, but no test or measure shows it, or the saving is not measured.

- **Stall watcher.** One watcher process per background shell call, except a worktree agent's call, which gets the marker prefix only (decision `stall-watch`, the stall watch; section "Worktree agents get the marker only"). Status: ruled. The watcher lives as long as its job. On Windows a call outside an agent worktree gets one shell-job keeper process instead, with no watcher and no stall report, and a worktree agent's call gets nothing (decision `windows-shell-job-keeper`, a lane pick and not part of ruling `stall-watch-exceptions-180a`). The keeper lives as long as the call's shell.
- **CI wake.** One `hooks/ci_wake.py` watch per `gh pr ready`, one per draft PR head after a push or a draft create (owner's ask, 19:17 CST Dec 13, 2026), and one per `merge N --confirm` that watches the push run of its merge commit (decision `ci-wait-reads-run-status`, CI waits read the run status). Status: ruled. The merge watch is under the same exception, by ruling `own-1016-a-merge-watch-same-exception` (owner, 12:42 CST Dec 6, 2026, page item 1016, option a). The watch lives up to its 3300 s budget.
- **Daily job.** One scheduled sweep a day (decision `janitor-one-machine-wide-sweep`, the janitor). Status: ruled. Its saving is unmeasured, so the rule's timer condition is not shown.

A fourth exception is one read at an edit, and a take of a step lease by code at a session's first edit, agent spawn or git commit, which reads and pushes (owner, 2026-12-27 21:04 CST, card 1414, pick g, for this only). In a claude-settings checkout, the first edit of a file on a branch records it on the session's step lease and reads the other step leases, inside the guard hook already running. Its cost and cost test are in decision `lease`, "Edited files" (`hooks/guard_edit_lease.py`).

The load brake is not one of the three. Locally, an agent's own write may read the machine load once, and again at each poll of a pause at CPU Full, inside the guard hook already running for it. So, on a Mac, may the own write of a session with a desktop id, to hold a session that another session started. On the Mac, a heavy shell command also reads the CPU load before it runs, in every session, except a build or a test, which is refused without a read unless it runs through `compile-queue run`. On a cloud session, each Agent, Task or Workflow start, and each background lint start, reads the disk and Linux memory once and refuses when the disk is full or memory is over 90%. A background Agent or Task start, every Workflow start and a heavy shell command there are also judged on the CPU, by the `cloud` row of `hooks/limits.json` (`load-per-cpu-cloud`, 4.0 load per CPU). A background lint start is not refused on CPU or at critical memory pressure (decision `machine-load-brake`, the machine-load brake). On a Mac, a memory wait (for a build, a test, a lint, a compile-queue slot or a simulator start) reads macOS's pressure level, and below critical the compressor's share of memory, at each poll, inside the process that already waits. Its cost is in that record's Cost bullet. Status: unmeasured. No cost test is confirmed: the record names family `load-brake` in `hooks/test_guard.py` for its counts, and that family's pinning of the reads is not verified.

The doorbell (`mail wait`) is a waiting process beside these three, not one of them. Its record is the doorbell section of decision `session-messages` (ruling 3.15, owner 2026-11-11 13:22 CST). That section names cost test `test_the_decision_states_the_measured_doorbell_cost` in `hooks/test_mail_wait.py`. A session's mail is watched on the git-mail mod's beat too, with no waiting process (same section, "Local: the mod"). `/intercom` does not use the doorbell or the mailbox: it sends through the session-board store, to local sessions only (decision `intercom`, an exception to `session-messages` "One route").

A model-call hook is not an exception. Each one is a child inside its own hook budget, and each call reads a stored key or token file with no extra process, and a key that fails with a login, billing or limit error starts one more child for the next key inside the same budget (decision `haiku-prompt-hooks`).

## Adding a guard rule

Decision `guard-split-by-family` (one module per guard rule family) is the standing rule.

- A new rule goes in its family's module, `hooks/guard_<family>.py`, never in `hooks/guard.py`. `hooks/guard.py` is the dispatcher only.
- The rule runs from the module's `hit(call)` (every judged call) or `shell_hit(call)` (once for every shell call). It refuses with `guard_core.refuse` and a literal rule id, or returns. The dispatcher calls both, so the rule edits no line of `hooks/guard.py`.
- List the new rule id in the module's `Rule index:` header section: two spaces, the id, then what it refuses. `lint/rule_audit.py --base` fails a new literal id with no line, or one that another family's section lists. If the module has no section, make it, and replace a sentence that says the rule index stays in `guard.py`'s header. A moved rule carries its line.
- A rule with no family gets a new `hooks/guard_<family>.py`, a `FAMILIES` row in `hooks/test_guard.py` and a `GUARD_MODULE_FAMILIES` row in `hooks/mutate_guard.py`.
- Before you add a rule, search the guard modules for one that already refuses the act. Remold that rule; do not add a second.
