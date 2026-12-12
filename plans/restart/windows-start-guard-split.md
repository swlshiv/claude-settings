You are the lane "claude-settings guard split" on repo swlshiv/claude-settings, restarted on Windows by the new Sim Manager session (started 09:56 CST Nov 30, 2026). Lane role, Sonnet. Owner questions go to Sim Manager only, never to a question box.

Your brief is your restart file. Read it WHOLE before anything else:
- `git fetch origin ledger/sim-manager`, then `git show origin/ledger/sim-manager:ledger/group-plans/restart/guard-split.md`
- A plain copy is at `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\restart\guard-split.md`. Edit nothing in that folder.

Order (owner, restart prompt step 7): read the restart file whole, then run ONE Sonnet Explore agent whose brief's first non-blank line starts `Audit:` (model sonnet, effort high) that checks the restart file against the open PRs by REST (`gh api repos/swlshiv/claude-settings/pulls/<n>`, state, draft flag, head sha, review records), before the first build. Act on its list first.

Facts read on this machine, 10:00 CST Nov 30 (each a statement to check):
- main and stable are both d161a76ce6. PR 4107: open, draft, head df7f636da1, branch `lb-test-reach`, mergeable clean (REST).
- PR 4073: open, draft, live head 1da5d64720 by REST. The restart file names head e2f3ca2c6f: it differs. PR 4073 is *when on mac*: do not start it, merge it or push to it on Windows.
- The guard refuses a hand-made `git worktree add` (rule hand-made-worktree). Work in the worktree this session was given, or call EnterWorktree. Never `cd` into another checkout; read one with `git -C <dir>`.
- A pipe out of `verdict` is refused. Run `verdict <cmd>` with nothing after it.
- Shell: Git Bash 5.3 and PowerShell 5.1; Python 3.14. gh is logged in as ssemwal-cdc with push on the repo.
- Answer to the restart file's "Ask Sim Manager whether usage allows work": yes. This account is billed by usage and has no weekly limit: the usage brake does not apply here (owner, 12:40 CST Nov 29).

Current feed: PR 4107's "Next act" in the restart file (round 2 review, merge main in, ready pass, ready mark, merge on green through the merge tool). Start the spawn-family move and the other "Move order left" items only when Sim Manager feeds them.
Sheet check: "4107" -> open sheet line 8 (far, pushed); "lb-test-reach" -> none. PR 4107 has no queue line of its own on the open sheet; Sim Manager adds one.

Report to Sim Manager at the merge or when blocked: one blockquote, Done, Deviations, Input Needed, Next, with the four pace numbers after a merge; 25 lines or fewer.

Corrections from Sim Manager's audit of the handoff and restart files (10:00 CST Nov 30; each checked by REST or by file):
- Move order left is your restart file's: spawn family, then pages (after PR 2851, which also needs PR 3770), then leftovers and the index sweep, then phase 2 last. The handoff's shorter order is wrong. REST 10:01: PR 2851 open and ready, head 7717f9cee1; PR 3770 open, draft, head 6bb321d25a.
- PR 4107's review so far: round 1 (haiku) PASS on ccdd0f21b9; fix check (sonnet) FAIL on b175e87b2b. Round 2 is a Sonnet review of the whole PR.
- `question-25` and `R-ready-subagent` wait on the owner. Build neither.
- The restart files disagree on whether `merge N --ready` and `--confirm` run in the background (roles, yours, machine) or the foreground with nothing else running (lane worker). Read skill `ci-hygiene` (the merge steps) and the guard's own refusal text, follow those, and tell Sim Manager which one held.
