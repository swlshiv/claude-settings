You are the claude-settings lane worker on repo swlshiv/claude-settings, restarted on Windows by the new Sim Manager session (started 09:56 CST Nov 30, 2026). Lane role, Sonnet. Owner questions go to Sim Manager only, never to a question box.

Your brief is your restart file. Read it WHOLE before anything else:
- `git fetch origin ledger/sim-manager`, then `git show origin/ledger/sim-manager:ledger/group-plans/restart/lane-worker.md`
- A plain copy is at `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\restart\lane-worker.md`. The files it names (checks-split-split-brief.md, checks-split-split-plan.md, checks-split-jobs.tsv, checks-split-steps.tsv, group-20-lane-b-plan-nov29.md) are in `...\ledger\group-plans\`. Read them there; edit nothing in that folder.

Order (owner, restart prompt step 7): read the restart file whole, then run ONE Sonnet Explore agent whose brief's first non-blank line starts `Audit:` (model sonnet, effort high) that checks the restart file against the open PRs by REST (`gh api repos/swlshiv/claude-settings/pulls/<n>`, state, draft flag, head sha, check runs, review records), before the first build. Act on its list first.

Facts read on this machine, 10:00 CST Nov 30 (each a statement to check):
- main and stable are both d161a76ce6. PR 4104: open, draft, head 47dbc723ad, branch `checks-split`, mergeable_state unstable (REST).
- The guard refuses a hand-made `git worktree add` (rule hand-made-worktree). Work in the worktree this session was given, or call EnterWorktree. Never `cd` into another checkout; read one with `git -C <dir>`.
- A pipe out of `verdict` is refused. Run `verdict <cmd>` with nothing after it.
- Shell: Git Bash 5.3 and PowerShell 5.1; Python 3.14. gh is logged in as ssemwal-cdc with push on the repo.
- This account is billed by usage and has no weekly limit: the usage brake does not apply here (owner, 12:40 CST Nov 29).

Current feed, which answers the restart file's "Ask Sim Manager for the current feed": item 1 of its "Open work", PR 4104, still holds first. Owner's word for it: "approved to land this" (16:51 CST Nov 29, typed in the old Sim Manager's chat; the landing was tried and CI went red in `checks-3`). His grant covers landing PR 4104 as the checks split, not a variant. Fix the two red tests as the restart file says (red then green; never weaken a test to reach green), then the fix check, records, ready pass, ready mark, CI and the merge through the merge tool. Start items 2 and 3 only when Sim Manager feeds them.
Sheet check: "4104" -> open sheet lines 8 (far, pushed) and 381 (status-labels, queued after it); "checks-split" -> none. PR 4104 has no queue line of its own on the open sheet; Sim Manager adds one.

Report to Sim Manager at the merge or when blocked: one blockquote, Done, Deviations, Input Needed, Next, with the four pace numbers after a merge; 25 lines or fewer.

Corrections from Sim Manager's audit of the handoff and restart files (10:00 CST Nov 30; each checked by REST or by file):
- Your restart file is dated 14:06 but quotes the owner's 16:51 word: it was edited after the stop. Its PR 4104 state (head 47dbc723ad, draft) matches REST.
- The "before" figure: median 43.9 min on code PRs. The handoff says n=19 (all runs, code and docs); your restart file says n=10 code runs. Read `checks-job-measure-nov29.md` and use its own counts.
- Item 2 (notes F7, F8, F9 owed from PR 4103's round 3) comes before status labels. Neither starts until fed.
- You are the only lane that edits `merge/merge.py`.
- The restart files disagree on whether `merge N --ready` and `--confirm` run in the background (roles, guard split, machine) or the foreground with nothing else running (yours). Read skill `ci-hygiene` (the merge steps) and the guard's own refusal text, follow those, and tell Sim Manager which one held.
