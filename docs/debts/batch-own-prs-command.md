# No command batches only the pull requests one session opened

**What.** The owner ruled (2026-12-13 20:46 CST, relayed): "the first test covers only a session's own PRs. Batching across sessions comes later, under a batch runner." No command builds a batch from only the PRs one session opened. `combine_train.py --build` takes every session's lane-lint rows. `--build --queue FILE` builds from any PRs a hand-written file lists, and checks nothing about who opened them. So a session that wants a train of its own PRs writes the file by hand, and another session's PR can join it by mistake. The combine hint tells such a session it may do so, and that the tool does not build it yet. Seen (per the asking session's brief of 2026-12-16, not verified here): a lane hand-built batches 4836 and 4842 on Dec 13 and 14.

**Where.** `merge/combine_train.py` (the build and its set) and `combine_hint` in `merge/merge.py` (the line a non-runner session sees).

**Decision.** `session-tiers` (the 20:46 CST Dec 13 window rulings, and item 3 of the batch design).

**Plan.** Not built (2026-12-20). A `--own` list on `combine_train.py --build` takes the session's own pull requests. It takes only reviewed ones on a main base. It runs main's `ci-scope.sh` on each member's files (`SCOPE_FILES`) and leaves out one that turns every check on. It refuses a pull request whose body lacks this session's link. It builds a local branch and pushes nothing. A queued pull request past the window may join. A cloud session cannot build where main has a merge queue.

**Measured.** An agent's REST read on 2026-12-20, not checked again: three batches of Dec 13 and 14 took 161, 331 and 82 minutes from ready to merged, against 138, 120 and 55 for single pull requests readied in the same hour. Three batches are too few to settle it.

**Retire.** `merge/test_combine_train.py::BuildControls.test_a_session_builds_a_train_from_the_prs_it_names` (red first, the case does not exist yet): a session names its own ready PRs, and the build takes only those, leaving every other session's lane-lint rows out. A PR the session did not open is refused. Not built.

Seen: 2026-12-17 x1
