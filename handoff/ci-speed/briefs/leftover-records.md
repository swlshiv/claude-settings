# Lane `lane/leftover-records`: findings that live only in a scratchpad get their records

Source text, by line: /tmp/claude-0/s/536499221305/scratchpad/qs/leftovers.md. Form: docs/debts/README.md and docs/notes/README.md on origin/main. Read both first. Words only: no code, no test, no decision edit.

For each item: read the code that it names on origin/main, and give file and function under Where. Say "reported by <who>, cause not proven" when the code does not show the cause. Do not guess one. Before each file, search docs/debts, docs/notes and docs/debts/notes.md for the same finding. When one holds it, raise its Seen count instead of adding a file.

Debts (seen in real work, each `Seen: 2026-12-26 x1` unless a date stands here):
1. `ready-count-reads-wrong`: `merge N --ready` printed "2466 skipped" for a test step whose log says 5772 passed, 6 skipped, 0 failed (q_max pull request 41).
2. `ready-also-fails-false`: `merge N --ready` said that q_max's invariant check "also fails on 4cd6df850". It passes there in a clean checkout.
3. `clash-hides-ready-checks`: an open-PR clash stops every ready check after it, so each clash costs one more round (seen by q_max, and by this session on pull request 5882 at 13:29 CST Dec 26: "not run debt retire: the open-PR clash read failed first"). Count x2.
4. `hand-reading-goes-stale`: a hand reading in a child repo's scorecard turns stale when the text of its row changes in claude-settings, though the thing it judged did not: 5 of q_max's 39 rows in about a day.
5. `cancel-job-red-on-reopen`: job `cancel` of cancel-on-close stays red when a pull request is closed and reopened at once (banchi 1361, run 51784101828). Fix to try, from the report: hand over `github.event.action`, and cancel nothing for a `closed` event of a pull request that is open again. `Seen: 2026-12-25 x1`.
6. `confirm-skips-draft-inside`: a pull request that merges inside another one stays a draft on GitHub, and `merge N --confirm` then takes the draft step and exits 0, so its after-merge steps never run (banchi 1354 inside 1357, 1348 inside 1350). The report names merge/merge_confirm.py, `confirm`: `info["draft"]` is read before `_m.queue_merged`. Check that order on origin/main and say what you read. `Seen: 2026-12-25 x2`.

Each debt's Retire names one runnable test file and the case that would show it closed, as the README asks.

Also:
7. Notes, one file each: `waiter-quoted-done` (leftovers, "From the review of PR 5881", both lines); `compile-queue-no-mac-job` (a change to hooks/compile_queue.py or hooks/compile-shims starts no Mac job before the merge; only the daily run shows it: 5832); `windows-leg-one-file` (the 32 minute Windows leg of merge/test_merge_main_run.py).

Do not write about the early-exit trial, the push-only reads of pull request 5882, or the CI watcher: other lanes hold them.
