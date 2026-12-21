# A ready mark the guard cannot judge skips the ready checks

**What.** A ready mark by MCP `update_pull_request` with draft false, or by `gh pr ready`, skips `merge.readyChecks` when the guard cannot judge it. The guard judges a mark when the session's transcript is readable and the merge tool loads. It refuses a judged mark unless a `merge <pr> --ready` or `--confirm` run in the session passed its ready checks on the pull request's current head (rule `ready-mcp-mark-guard`). The guard cannot judge a mark with no transcript, an unreadable transcript, a merge tool that will not load, or an MCP selector that is no number. Such a mark goes to rule `records-page-ready`, which reads only the records page.

Still open: `READY_ROUTES` names the MCP and `gh pr ready` routes and names no ready pass first. A session that follows it without a ready pass meets a refusal, then reruns.

**Where.** `hooks/guard_merge.py`: `ready_mark_hit`, and the records-page-ready section. `merge/merge.py`: `READY_ROUTES`. `merge/merge_ready_pass.py`: `draft_step`, whose Record-claim remedy names `READY_ROUTES` after it runs the ready checks. `.github/stamp.json` `merge.readyChecks` in the repo that declares it.

**Decision.** `lanes-run-no-full-ci-job` (a lane runs no full CI job; the ready checks), and `ready-mcp-mark-guard` (a ready mark needs a ready pass on the head, for the calls the guard judges).

**Retire.** Closed when a case in `merge/test_merge.py` shows that `READY_ROUTES` names a ready pass before the MCP and `gh pr ready` routes, and a case in the guard family `ready-mcp-mark-guard` shows that a mark the guard cannot judge is refused when no ready pass stands. The guard family already refuses a judged mark with no pass.
