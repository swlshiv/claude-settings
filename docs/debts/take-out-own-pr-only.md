# A batch runner cannot take another session's pull request out of the merge queue

**What.** `merge <pr> --take-out` (commit 7ddc207faf, on main since 10:14 CST Dec 14, 2026, PR 4849) takes a pull request out of the queue once it sits past the queue's build window (`max_entries_to_build`, read from the base's merge queue rule). A session holding `lease/batch-runner` is refused a pull request it did not open (`take_out_refusal` in `merge/merge.py`; pinned by the case `test_a_batch_runners_lease_refuses_a_pull_request_it_did_not_open`), and a lane is refused one that is not its own. So a batch runner that folds other sessions' PRs has no checked way to take their queued PRs out first. Mistake: before the command landed on main, the lane that hand-built batches 4836 and 4842 called raw GraphQL `dequeuePullRequest` (PR 4836 took out #4786 at 23:09 CST Dec 13; PR 4842 took out #4771 at 00:40 CST Dec 14). That call sits outside every merge check, and a cloud session may not make it (rule `gh-write-cloud`). The owner's view (2026-12-16 20:09 CST): a PR past the window has started no run, so taking it out costs no CI work, only its place in line.

**Where.** `merge/merge.py` `take_out_refusal` (the own-pull-request test) and `take_out`.

**Decision.** `session-tiers` (the 20:46 CST Dec 13 window rulings: a job outside the window "is free game for a session to batch together"; batching across sessions comes later, under a batch runner).

**Retire.** `merge/test_merge.py::TakeOut.test_a_batch_runner_takes_out_a_pull_request_it_did_not_open` (red first; it replaces `test_a_batch_runners_lease_refuses_a_pull_request_it_did_not_open`, which pins the refusal): a session holding `lease/batch-runner` takes out a queued pull request it did not open, past the window, under the merge lock with one dequeue call. A pull request inside the window, and a lane that is not its own, still refuse. Not built: the case is not re-pointed, and the batch runner build that needs it is not built either.

Seen: 2026-12-16 x1
