# The git stand-in's log stays empty on Windows

- **What.** On a Windows PC, `lint/test_item_search.py` cases that read git call counts from the stand-in's log (`test_prior_work_saves_an_index_and_a_run_with_nothing_new_reads_refs_only`, `test_prior_work_reads_only_the_commits_since_the_index`) fail on unmodified main: zero calls logged where `for-each-ref` is expected. Measured 13:17 CST Dec 18, 2026, on main at 23160f692d and on the branch. A test that reads call counts from that log proves nothing there. Linux CI is not affected.
- **Where.** `GIT_SHIM` and `stub_env` in `lint/test_item_search.py`; the git start in `hooks/git_reads.py` is likely resolved by full path, past the stand-in.
- **Decision.** `shared-savings-every-surface` (the saved prior-work index, whose cases these are).
- **Retire.** The two cases pass on a Windows PC, because the stand-in logs the git calls the tool starts, or because the cases fake the start as `test_prior_work_reads_commits_with_the_tips_on_input_not_as_arguments` does. The suite passes there.

Seen: 2026-12-18 x1; 2026-12-25 x1 (merge queue run 51748697339, job "Windows: CI wake and lease suites": case "merge 4399 --confirm in two folders" in `hooks/test_ci_wake.py` failed. The call log held calls for one of two folders: `judged` held one commit, 12 calls logged. The same case passed in the queue runs of pull requests 5840, 5842 and 5843 the same hour. Partial log, not empty; same cause unverified.)
