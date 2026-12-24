# A red queued pull request inside the build window cannot be taken out

**What.** `merge N --take-out` refuses any queued pull request in the first `max_entries_to_build` positions. It refuses on position alone, not on the state of the pull request's run. Checked by me: `merge/merge_queue.py`, `take_out`, the `position <= window` refusal at line 79. So a red pull request in that window cannot be taken out by its own session. The brief's session also saw these, unchecked by me: a red queued pull request could not be fixed in place. GitHub refused a push to a queued branch (GH006). A return to draft left the pull request in the queue. Only a hand removal worked (Dec 24 2026, 00:45 CST, PR 5601 and PR 5585). The GH006 and draft behaviour are GitHub's, and unchecked by me. The cost is a red pull request that stays in the queue until a person removes it by hand. Its own run cannot clear it.

**Where.** `merge/merge_queue.py`, `take_out`, the position check at line 79. `merge/merge.py`, the `--take-out` help text at line 275.

**Decision.** `session-tiers`, which sets take-out of a pull request past the queue window (see also `take-out-reads-local-line`, a different refusal in the same function).

**Retire.** Class `TakeOut` in merge/test_merge_queue.py (line 1225) covers two cases. An entry past the window is taken out with one dequeue (line 1262). An entry inside the window is refused, and no dequeue is sent (test_an_entry_inside_the_build_window_is_refused_and_no_dequeue_is_sent, line 1268). No test covers a red entry inside the window. The fix is not built: let `--take-out` remove a pull request whose run has already failed. Retire: a `TakeOut` test that shows that removal, passing.

Seen: 2026-12-24 x1
