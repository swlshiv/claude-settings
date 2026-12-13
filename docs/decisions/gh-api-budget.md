---
id: pending
slug: gh-api-budget
---

# The GitHub API budget is read from each reply, and a bulk read stops below a tenth

## The ruling

Incident: at 12:05 CST on Nov 15, 2026 the REST core budget of the shared token read 15,000 of 15,000 spent. Every `gh` call of every session then failed until the hourly reset. No record named which tool spent it.

`merge/merge.py` is the one home of the repo's GitHub reads, through `Host.gh`, `Host.api` and `Host.pages`. It does six things there.

- **Measured limit.** The limit is set for each identity and read from `X-Ratelimit-Limit` in the replies. The tool never holds the number. The owner's login has a REST core limit of 5,000 an hour (`gh api rate_limit`, read 02:34 CST Dec 13, 2026: used=5000). On Dec 13, 2026 its 5,000 were all spent at about 00:23 CST, and again at about 01:16 CST. The Nov 15, 2026 incident read 15,000 on the shared token then; that number is not the owner's limit now. The App token reads a limit of 15,000 (probe, 12:58 CST Dec 13, 2026).
- **The App reads.** Owner ruling, 11:27 CST Dec 13, 2026: "agreed on fewer calls + a github app you can spawn a session to navigate me through that".
  - The GitHub App `shiv-merge-reader` is read-only, and its installation token has a budget of its own.
  - Only a `GET` through `Host.api` on these routes goes with it: the `pulls` list, `pulls/{n}/files`, `issues/comments`, `issues/{n}/events`, `commits/{sha}` and its `check-runs`, `status` and `pulls`, and `compare`.
  - Why these: they are the list reads and head reads that repeat with each pull request, so they spend most of the calls.
  - `pulls/{n}`, every other route, every write and GraphQL stay on the owner's login: the App can write nothing, and the read of the pull request that a merge acts on stays the owner's. So do a read with its own `token`, a read inside `shared_deadline`, and a repo that `app.json` does not list.
  - `main` alone turns App reads on, so a hook or script that loads the tool mints nothing.
  - The App folder is `CLAUDE_MERGE_APP_DIR`, else `~/.config/claude-merge-app`: `key.pem`, and `app.json` with `app_id`, `installation_id` and `repos`. With no App folder, every read is the owner's and no line prints.
  - `openssl` signs the sign-in token from the key's path, and `urllib` sends it, so no key and no token reaches argv, output or a log. The installation token is held in the process alone, and is made again when under 25 minutes of it remain.
  - The `openssl` call, and each socket wait of the POST, are cut at the `github-rest-timeout` row of `hooks/limits.json`, GitHub's own limit on a REST request. A cut is a failed mint.
  - A mint that fails prints one line and is not tried again in the run. A 401, 403 or 429 to an App read, a rate limit included, prints one line that names the route, and the read goes again as the owner with no wait. A 401 also drops the held token, so the next App read mints again. A 404 is not sent again.
  - Unmeasured: the `author_association` that an App read of `issues/comments` gives the owner in an org repo. A lower value than `MEMBER` would hide the owner's lane-lint PASS comment from the merge tool.
- **Budget from each reply.** `Host.api` passes `-i` on every call, and `Host.pages` already did. `Host.gh` keeps `X-Ratelimit-Remaining`, `-Limit` and `-Reset` from each reply that carries a header block (`Host.budget`). A reply with headers and no ratelimit headers resets all three to unknown, and an unknown budget never refuses. A reply with no header block (a transport error) leaves the last budget in place. No call is made to read the budget. The owner's budget and the App's (`Host.app_budget`) are kept apart, and a bulk read is judged by the budget of the identity that sends it.
- **Read kinds.** A bulk read is a list read of the whole repo: `merge --reviewed`'s open pull request list and repo-wide comment read, `merge --audit-prs`, and any caller that passes `bulk=True` or runs inside `bulk_reads`. It is refused, with no call, when remaining is under a tenth of the limit. The refusal names remaining, limit and the reset time in Central time. A missing or unreadable header never refuses. A merge-path read (the pull request, its head's checks, the protection, the claim, the merge) and every write are never refused: a merge that is under way must finish.
- **The memo and its bypass.** A GET is kept for the run, keyed on its route and query. A repeat is no call. Any write through `Host.api` clears the memo. A bulk read is always sent and is never kept, so it reads fresh. A read that waits for something to change passes `memo=False`: `read_pr` (the poll of `wait_pushed_head`, which waits for the head to move after a push) and the two pull request reads around the merge call. A poll that read the memo would see the old head until its deadline. `protection_names` holds its answer in the same memo, a 404 included, so a run reads the ruleset and the branch protection once. `Host.runs` holds each head's `gh run list` in the same memo, so `superseded`, `head_state` and `run_state` read a head's run list once. A failed run list read is not kept. A merge under the lock (`confirm`) turns the memo off (`Host.use_memo`): it reads each state fresh, because a rate wait or a rival run can change it between two reads.
- **Attribution.** `Host` counts each `gh` call by method and route template (`pulls/{n}/files`), retries included. A merge run that makes a `gh` call ends with one stderr line, `merge: gh calls N: <method> <route>: <count>, ...`, the biggest route first, summed over the run's hosts (`route_cost_line`, printed by `main`). A run that makes no `gh` call prints no such line. `merge --audit-prs` prints no such line either: it ends with its own `gh calls by route:` list.
- **The queue hint's cost** (the owner's login spent its 5,000-call hour at about 00:23 CST Dec 13, 2026; the audit read about 45 merge runs in that hour. owner, 2026-12-13 00:28 CST: asked for this spend to be fixed). `queue_hint` runs on `merge N --confirm` only, not on `--ready` or `--review-record`. Its ready-list read (`reviewed_read`) starts its repo-wide comment read at the newer of the oldest open pull request's creation and `QUEUE_COMMENT_DAYS` (7) days back (`comment_floor` reads the `hint_days` window that `hint_read` sets on the host, merge/merge.py:661, inside `combine_hint`), so one old open pull request no longer makes it page through every comment since it opened. The hint's read also reads no CI column and no label events, which its unprinted lines and its age-free rows never use. A pull request whose record is older than the window reads `no record` in the hint only; `merge --reviewed` and the batch build keep the full read. Measured at 00:41 CST Dec 13 on the live repo (142 open pull requests, oldest opened Nov 12), the queue hint on one `--confirm` with the queue non-empty made 164 calls before (67 `issues/comments` pages, 33 `commits/{sha}`, 21 `check-runs`, 12 each of `status`, `run list` and `compare`, 3 label `events`) and 69 after (9 `issues/comments` pages). `--ready` made the same 164 before and now makes none. The measure is the hint alone; the rest of a `--confirm` was not run, because it would merge. Effect on the hint: it listed 21 ready pull requests before and none after, so none of the 21 has a record inside the window.
- **Output stream.** A `gh` call that exits 0 gives its caller stdout alone (`stdout_only` in `sh()`, used by `Host.gh`, the lock call, `host_default_branch` and `run_gh` in `skills/project-ops/scripts/protect.py`). A failed call keeps both streams, so the tool's own refusal text still reaches the caller. gh 2.105.0 prints a stderr hint with exit 0 on some reads in an agent session (`AI_AGENT` and `CLAUDECODE` set), and a joined read parsed that hint as JSON. Mistake, Nov 24, 2026: every merge-tool PR read read unknown, and the `records-page-ready` guard refused every ready mark. The reads followed an ordinary Homebrew upgrade of gh by the owner at 15:32 CST. Tests: `GhStderrHint`, `GhStderrHintLock`.

`merge --reviewed` reads each head's check runs, statuses and workflow run list once: the lint step's `rollup_green` and the CI state (`head_state`) take the same reads through the memo. A head whose check rows link two runs reads its run list once too.

## Reader

`merge --audit-prs`: one bulk list of the open pull requests and one repo-wide `issues/comments` read. It prints one line for each pull request: number, branch, head, draft or ready, mergeable state, the newest review record's last round and verdict, and the lane-lint state. A record with a fix check and no round line shows the fix check's verdict, and one with neither shows `no round`. `-C <checkout>` names the checkout to audit; any other flag or a pull request number is refused. The pull request list does not carry the mergeable state, so it prints UNKNOWN. This is accepted: a read for each pull request is the cost the audit avoids. The last lines, headed `gh calls by route:`, give the calls for each route. It writes no file.

## Cost

A run with no App folder: no new process, no file and no temp file, and no extra call: the budget comes from the reply of a call already made, and the memo removes calls.

A run that reads through the App starts at most one `openssl` and sends at most one POST for each token, and mints again only when under 25 minutes of it remain or after a 401. Each host that names no repo starts at most one `git remote get-url origin`. Each `GET` of an App route costs at most two file checks and at most one read of `app.json` (unpinned: no case counts them). Each refused App read costs at most one more call. No file is written.

`--audit-prs` costs a call for each page of the open pull request list and a call for each page of comments.

## Not built

- A hook that counts every `gh` call of every session (the loop hook). It would run on every tool call (rule `outcomes-mechanize-rules`). It waits for an incident that this tool's counts cannot answer.
- GraphQL. A cloud session refuses it (HTTP 403), and this tool sends none.
- A change to `hooks/ci_wake.py`. Its back-off is the owner's ruling (`ci-wait-reads-run-status`).

Tests: classes `AppTokenReads`, `GhApiBudget`, `AuditPrs`, `ConfirmBatchHint`, `QueueHintReads`, `ReviewedList`, `RepoDirFlag`, `RouteCostLine`, `GhStderrHint` and `GhStderrHintLock` in `merge/test_merge.py`.

Kind: process
Home: merge/merge.py
