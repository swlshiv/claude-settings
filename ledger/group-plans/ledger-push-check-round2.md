# PR 4251 round 2 review: FAIL (reviewer sonnet, head 2b66b9fca3). Spec for the fix: the test author and the builder both build to THIS text.

## Must fix

F7. docs/decisions/gripe-loop.md about :80, :82, :84: `python3 lint/check_cost_pins.py` fails on three Cost sentences ("count in a Cost sentence with no reader"). Fix: each counted sentence names the test file that pins it (lint/test_check_ledger.py), or says "not pinned". The counts for `bin/push-ledger` itself have no test: say "not pinned" there.

F8. lint/check_ledger.py about :535-541: the two L3 remedies loop. Ruling for the fix (the Sim Manager's pick): an open item's PR field may change from a not-open PR of this repo ONLY to (a) an OPEN PR of this repo (the PR that replaced it), and the item stays open; anything else (to `none`, to another not-open PR, or keeping the not-open PR) refuses. The one printed remedy: "move the item to the done sheet with a cite, or name the open PR that replaced it". Cases: closed -> open PR passes; closed -> none refuses; closed kept refuses; closed -> both closed and open listed refuses (the closed one must go); each printed L3 remedy, when followed, passes.

F9. `--prune` deletes at check time, before the `--push` test (check_ledger.py about :599-601, bin/push-ledger about :76-88). Fix: the check never deletes; `bin/push-ledger` deletes only after a successful push; a preview (`--prune` with no `--push`) prints "would delete <path>" per plan and deletes nothing; a push the remote refuses deletes nothing. CLI cases: preview with `--prune` leaves the files and prints the lines; a refused push leaves the files; a clean push removes them.

## Fix in the same pass (small)

N9. Strip a leading BOM in the head and base bytes of every sheet before any rule reads them. Case: a BOM on the done sheet gives no L6 problem; a BOM on the open sheet gives no SHAPE problem on line 1.
N10. A decisions rev that does not resolve (no tree at `rev:docs/decisions`) is UNKNOWN and refuses with that word, never "has no cite". Case for it.
N11. The L2 remedy names both flags: `--prune` for a plan not in the base tree, `--dropped <path>=<cite>` for one that is.
N12. `--dropped <id>=owner <h:mm>`: the time string must appear in the owner-decisions sheet at the head, or the entry refuses (CITE). Case: `owner 1:00` with no such time on the sheet refuses; a time that is on the sheet passes.
N13. One comment at `THIS_REPO` saying why `precompact_handoff.own_repo(cwd)` is not called (it reads GH_REPO first), or call it if that keeps the cost pin; builder's choice, say which.
N14. Record: the merge-tool read is "at most one", and it is `merge --reviewed`'s own gh calls; Unguarded adds: a heading used as free text, and a deleted duplicate done line.
N15. Test gaps: an UNKNOWN case each for the base-tree read, the handoff file and the transcript; an L1 case for a symlinked or junction folder (skip with a stated reason where the platform cannot make one); `test_absent_base_plan_dropped_without_cite_refused` asserts the rule code and the path; the stub `problems` accepts `transcript`; pin the L1 and L5 remedy texts.

## L6 scope (the Sim Manager's pick, answering the reviewer's question)

On the done sheet and the owner-decisions sheet, heading lines (a line that starts with `#`) are exempt from L6: a title or heading may be reworded. Every other base line may grow in place, and may not shrink, change or vanish. A status change on a non-heading line is made by growing the line. Cases: a reworded done-sheet title passes; a reworded owner-decisions heading passes; a changed non-heading line refuses.

## Not in this PR

The second PR (hooks/ruling_home.py and hooks/feedback_guard.py:187: a home on a ledger ref no longer counts) and bringing the real sheets to the item-line form.
