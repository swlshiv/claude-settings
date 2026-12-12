# Brief: PR C of step open-sheet-stays-current (step ledger-push-is-timely)

Repo swlshiv/claude-settings, branch `ledger-push-is-timely` from origin/main, draft PR. Owner order 18:12 CST Dec 3, 2026: the staleness check jumps the order. Read whole first: `ledger-check-second-pr-plan.md` (section "PR C") and its refuter verdict `ledger-check-second-pr-plan-refuter.md` (verdict revise; its PR C points are taken here), both in this folder.

What to build (plan PR C, revised by the refuter):
1. `bin/push-ledger`: after every push the remote accepts, with or without `--handoff`, write one machine-level marker under `~/.claude/state/` keyed on the ledger folder (not the session id): the folder path and the push time. Local only, never on the public branch. A refused push writes nothing. The push time comes from `local_time.clock` (`LOCAL_TIME_NOW`), so tests can freeze it.
2. `hooks/precompact_handoff.py` `run_nudge`, beside `_unflagged_missing`: only in a session whose handoff names a ledger folder, read the three sheets' file times. If the newest sheet is newer than the last accepted push for that folder (or no push is recorded), and older than the limit, name the push as owed: once per sheet time (key `ledger_mtime` in the existing `nudge.json`). The message names `bin/push-ledger`, the folder, and the branch `ledger/sim-manager`.
3. Until the first clean checked push for that folder is recorded, it is a notice, not a block (refuter: the session cannot obey while every checked push is refused). After it, a block.
4. Limit: 30 min after the newest sheet edit. This is the Sim Manager's pick (plan Q3 a), not an owner ruling; put it where the repo keeps fixed numbers (`hooks/limits.json`) with the kind the file accepts, and say the kind used.
5. Records: decisions `precompact-handoff` and `gripe-loop`, rewritten in place; state the cost (one file-exists check per Stop when no marker; one small JSON read and 3 file-time reads when one exists; one small write per accepted push; no process, timer or log).

Failure classes (outcomes-tests-are-statements): a case may be stale; re-point it red then green, or fix the defect it found.
Not this PR: the sheet cleanup, L4, deleting `push-ledger.py`.
