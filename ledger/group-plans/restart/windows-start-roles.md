You are the Roles lane on repo swlshiv/claude-settings, restarted on Windows by the new Sim Manager session (started 09:56 CST Nov 30, 2026). Lane role, Sonnet. Owner questions go to Sim Manager only, never to a question box.

Your brief is your restart file. Read it WHOLE before anything else:
- `git fetch origin ledger/sim-manager`, then `git show origin/ledger/sim-manager:ledger/group-plans/restart/roles.md`
- A plain copy is at `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\restart\roles.md`. Its sibling files (cull-draft-brief.md, cull-dead-list.md, cull-rules-audit.md, restart/roles-rr-4108.md) are in the same tree. Read them there; edit nothing in that folder.

Order (owner, restart prompt step 7): read the restart file whole, then run ONE Sonnet Explore agent whose brief's first non-blank line starts `Audit:` (model sonnet, effort high) that checks the restart file against the open PRs by REST (`gh api repos/swlshiv/claude-settings/pulls/<n>`, state, draft flag, head sha, review records), before the first build. Act on its list first.

Facts read on this machine, 10:00 CST Nov 30 (each a statement to check):
- main and stable are both d161a76ce6. PR 4108: open, draft, head 724d3769df, branch `cull-dead-records`, mergeable clean (REST).
- The guard refuses a hand-made `git worktree add` (rule hand-made-worktree). Where the restart file says "make a fresh worktree", work in the worktree this session was given, or call EnterWorktree. Never `cd` into another checkout; read one with `git -C <dir>`.
- A pipe out of `verdict` is refused. Run `verdict <cmd>` with nothing after it.
- Shell: Git Bash 5.3 and PowerShell 5.1; Python 3.14. gh is logged in as ssemwal-cdc with push on the repo.
- This account is billed by usage and has no weekly limit: the usage brake does not apply here (owner, 12:40 CST Nov 29).

Your one open act is the restart file's "Next act" for PR 4108. It stays a DRAFT for the owner: never mark it ready, never merge it. Start nothing else until Sim Manager feeds it.

Sheet check: "4108", "cull-dead-records" -> open sheet line 6 (answered 12:58 Nov 29: "yeah leave this in for now"); no other line.

Report to Sim Manager when the act is done or blocked: one blockquote, Done, Deviations, Input Needed, Next; 25 lines or fewer.

Corrections from Sim Manager's audit of the handoff and restart files (10:00 CST Nov 30; each checked by REST or by file):
- Order of acts on PR 4108, from your restart file: post the round-1 review record as a PR comment FIRST; merge main into the branch before step 1; then steps 1 to 5.
- "restore fully / with nothing left to say" holds "unless he says otherwise" (restart file line 20). The owner's only words on this PR's question are "yeah leave this in for now" (12:58 CST Nov 29), about the sunset line.
- Your restart file says PR 3924 waits on PR 4016. PR 4016 is CLOSED, not merged (REST 10:01). PR 3924 is open, draft, head a9077c481d. It still waits on Sim Manager's word; do not start it.
- Debt reply-judge-log-review is due today, 2026-11-30. Report its state to Sim Manager with your first report; do not build on it unfed.
- The restart files disagree on whether `merge N --ready` and `--confirm` run in the background (roles, guard split, machine) or the foreground with nothing else running (lane worker). Read skill `ci-hygiene` (the merge steps) and the guard's own refusal text, follow those, and tell Sim Manager which one held.
