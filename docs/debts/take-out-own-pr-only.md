# The merge tool takes only a session's own pull request out of the merge queue

**What.** `merge <pr> --take-out` (built Dec 13-14, 2026, commit 7ddc207faf; on main by 06:12 CST Dec 14) takes a session's own pull request out of the queue, once the PR sits past the queue's build window (`max_entries_to_build`, 4 now). Its refusal `take_out_refusal` rejects a pull request the session did not open, so a batch runner cannot take out another session's queued PR. Mistake: before the command landed on main, the lane that hand-built batches 4836 and 4842 called raw GraphQL `dequeuePullRequest` (PR 4836 took out #4786 at 23:09 CST Dec 13; PR 4842 took out #4771 at 00:40 CST Dec 14). That call sits outside every merge check and a cloud session may not make it (rule `gh-write-cloud`). Harm: a batch that folds other sessions' PRs, which the owner ruled comes later under a batch runner, has no checked way to take their queued PRs out first. The owner's view (2026-12-16 20:09 CST): a PR past the window has started no run, so taking it out costs no CI work, only its place in line.

**Where.** `merge/merge.py` `take_out_refusal` (the own-pull-request test) and `take_out`.

**Decision.** `session-tiers` (the 20:46 CST Dec 13 window rulings: a job outside the window "is free game for a session to batch together"; batching across sessions comes later, under a batch runner).

**Retire.** One red case in `merge/test_merge.py::TakeOut`: a batch runner (a session holding `lease/batch-runner`) takes out a queued pull request it did not open, past the window, with the lock held and one dequeue call; a pull request inside the window, and a session with no hat, still refuse. Not built: the case is not written, and the batch runner build that would call it is not built either.

Seen: 2026-12-16 x1
