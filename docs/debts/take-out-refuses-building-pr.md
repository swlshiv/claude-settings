# A red queued pull request inside the build window cannot be taken out

**What.** `merge N --take-out` refuses any queued pull request in the first `max_entries_to_build` positions. It refuses on position alone, not on the state of the pull request's run. Checked by me: `merge/merge_queue.py`, `take_out`, the `position <= window` refusal at line 75. So a red pull request in that window cannot be taken out by its own session. The brief's session also saw these, unchecked by me: a red queued pull request could not be fixed in place. GitHub refused a push to a queued branch (GH006). A return to draft left the pull request in the queue. Only a hand removal worked (Dec 24 2026, 00:45 CST, PR 5601 and PR 5585). The GH006 and draft behaviour are GitHub's, and unchecked by me. The cost is a red pull request that stays in the queue until a person removes it by hand. Its own run cannot clear it.

**Where.** `merge/merge_queue.py`, `take_out`, the position check at line 75. `merge/merge.py`, the `--take-out` help text at line 2780.

**Decision.** `session-tiers`, which sets take-out of a pull request past the queue window (see also `take-out-reads-local-line`, a different refusal in the same function).

**Retire.** Fix idea: let `--take-out` remove a pull request whose run has already failed. A case in `merge/test_merge_queue.py`, class `TakeOut` (not written yet), would show it. No test file yet.

Seen: 2026-12-24 x1
