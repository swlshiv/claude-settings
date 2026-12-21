# An MCP close of a draft PR does not end its CI wait

**What.** The Stop-time CI wait closes on a `gh pr close N` in Bash, and on an MCP `merge_pull_request`. It does not close on an MCP close of a draft. Closing a draft through the GitHub MCP (`update_pull_request` with state `closed`, the MCP's own parameter, not read in this repo) gives the event parser no event. With no check-in set, Stop reads no PR state, and its block prints. With a check-in set, Stop reads the PR state (case CI140) and prints nothing. The wait can still end when the watcher prints `CI cancelled on <sha>` after `cancel-on-close` cancels the runs, if those runs still run. Mistake: no record or test case names the MCP close. Harm: Stop blocks on a closed draft.

**Where.** `hooks/stall_watch.py` `ci_events`, the `update_pull_request` branches (draft false opens a wait, draft true closes it) and the `merge_pull_request` branch, the only MCP closer. The closer rules are in the file's docstring, lines 102 to 114. The cancel path is `.github/workflows/cancel-on-close.yml`.

**Decision.** `ci-wait-reads-run-status` (the CI wait and its Stop rules).

**Retire.** Red cases in `hooks/test_stall_watch_stop.py`, beside the gh-close and return-to-draft cases CI50, CI141 and CI159. An MCP `update_pull_request` with state `closed` on the waited PR closes the wait, and Stop prints nothing. A control: the same call on another PR's number still blocks.

Seen: 2026-12-16 x1
