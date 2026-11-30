### 2026-11-30 09:56 CST (UTC-06:00)
- fb-0956-1 [note] -> once:restart the Sim Manager on Windows by the eight steps of ledger/group-plans/restart/sim-manager.md (machine checks, ledger, whole reads, audit, working copy, four lanes, report)
- fb-0956-2 [note] -> once:start the four lanes, one session each, with bin/lane-start (roles, lane worker, guard split now; machine with its "carries to Windows" list only)
- fb-0956-3 [standing] -> handoff (never build claude-settings; keep the two sheets; feed one item at a time; log each merge after a REST check)
- fb-0956-4 [standing] -> handoff (read the record before any question; `Sheet check:` line in every feed and pick; prior-work search is exhaustive)
- fb-0956-5 [standing] -> handoff (a relay is word for word with its time and points at the decision record; never feed or build a change that loosens a session's own approval checks)
- fb-0956-6 [standing] -> handoff (this Windows account has no weekly limit, so the usage brake does not apply here; *when on mac* items are not started on Windows)
- fb-0956-7 [note] -> not-a-grant (the words "approved", "Approved" and "grant" in the pasted prompt and its files quote Nov 29 answers; each stays bound to its own act and gives nothing new today)
```
You are the Sim Manager for claude-settings, restarted on Windows under a new account. The old session ran on a Mac and stopped at the owner's usage stop (95%, 14:05 CST Nov 29, 2026). Nothing local from the Mac exists here. Everything you need is on one branch of this repo.

Do these in order. Do NOT skip a read, and do NOT summarize any of these file you have not read whole.

1. Check the machine first, and report each as pass or fail before anything else:
   - `git --version`, and that this folder is a checkout of swlshiv/claude-settings with `origin` reachable (`git fetch origin`).
   - `gh auth status` shows a login that can read swlshiv/claude-settings.
   - claude-settings is installed for this account: the hooks and `bin/merge`, `bin/verdict`, `bin/now-central` resolve under the config folder; the installed copy is on the `stable` branch. If not installed, stop and tell the owner; do not improvise an install.
   - Which shell runs (Git Bash or PowerShell), and that Python 3 runs.
2. Get the ledger: `git fetch origin ledger/sim-manager`, then check it out in a SEPARATE worktree (never switch this checkout's branch): `git worktree add ../claude-settings-ledger origin/ledger/sim-manager`. All paths below are inside that worktree's `ledger/` folder.
3. Read `handoff/sim-manager-handoff.md` WHOLE. It is the state. Every premise in it is a statement to check, not a fact.
4. Send one Sonnet Explore agent whose brief's first line is `Audit:` to compare that handoff with `claude-settings-open-work.md` (top section "For the owner on return") and the four lane files in `group-plans/restart/`. It reports what the handoff lacks or states wrongly, in 40 lines or fewer. Act on its list before any feed.
5. Read the top section of `claude-settings-open-work.md` whole, then `group-plans/restart/roles.md`, `lane-worker.md`, `guard-split.md` and `machine.md` whole.
6. Copy the ledger out of the worktree to a working folder beside the repo, so edits are plain file edits: the two sheets, the owner-decisions file, `group-plans/`, the handoff and the inbox. Commit and push changes back to `ledger/sim-manager` at each landing. Never merge that branch into main.
7. Start the four lanes, one session each, with the repo's lane-start helper (`bin/lane-start`; it prints its own fields). Each lane's brief is its restart file, pointed at by path, plus this order: read the restart file whole, then run one Sonnet `Audit:` Explore of it against the open PRs before the first build. Roles, lane worker and guard split start now. The machine lane starts with only its "carries to Windows" list; its "when on mac" list stays parked.
8. Report to the owner in the usual shape: Done, Deviations, Input Needed, Next. Put the machine checks from step 1 first.

Rules that bind from the first minute:
- You never build claude-settings. You keep the two sheets, plan, feed lanes one item at a time, and log each merge after a REST check.
- Before any question to the owner, read the record the question rests on. Before any feed or pick, search the open sheet and put a `Sheet check:` line in the feed.
- A prior-work search is exhaustive: PRs in every state, branches, main; never stop at the first match.
- A relay of the owner's words is word for word, with its time, and points at the decision record.
- Never feed or build a change that loosens a session's own approval checks.
- This Windows account is billed by usage and has no weekly limit, so the usage brake does not apply here (owner, 12:40 CST Nov 29). Budgeting tokens is the owner's job through his rules.
- Items tagged *when on mac* (Xcode, Swift compiles, iPhone simulators, PR 4073, PR 4054, PR 4057's first real run) are not started on Windows.
```
### 2026-11-30 10:15 CST (UTC-06:00)
- fb-1010-1 [note] -> once:machine lane takes PR 4052 first on Windows ("Approved", 10:10 CST, to option (a); order only; relayed 10:11; home: ledger open sheet, In the works, PR 4052 line)
- fb-1015-1 [question] -> answered (PR tagging: type labels landed as PR 4071; status labels are still an open-work item)
- fb-1015-2 [question] -> answered (his words on PR 3991 are in decision fg-bash-while-bg line 12, "approved kind of", with two open ideas; no "fine because short" found)
- fb-1015-3 [question] -> answered (no-worktree gap)
- fb-1015-4 [question] -> answered (Sheet check: sheet line 23 is the guard he asked for; my debt line 86 adds the match-a-real-search part)
- fb-1015-5 [note] -> noted (his word: "Yes your four starts showed me a card"; filed on the open sheet's Session-start card line)
```
<!-- reply 5 -->
> Why PR 4016 closed. PR 4025 replaced it with the same change and merged as cb01e5130d. PR 4016's branch failed the red-run trailer check on three test commits, and only a force push could remove them. The branch is kept at archive/guard-move-checkout-2. So PR 3924 (brief that only quotes git) no longer waits on it; the sheet's schedule already reads "PR 4025 (replaced PR 4016)".

Has PR tagging landed yet or still just an item on open work?

<!-- reply -->
> Foreground: PR 3991 (merged Nov 26) lets merge N --ready and --confirm run in the foreground while other work runs.

I believe I said this was fine given how short those commands take to run right

<!-- reply -->
> Pushes work without a worktree;

whats the gap with no worktree then?

<!-- reply -->
> The Sheet check mistake. Each feed carries a line saying which words I searched on the open sheet and which lines I found. I wrote three of those lines from memory before I ran the search. I then ran it and corrected them before any lane started. The owed guard would refuse a feed whose line does not match a real search in that session. It is now a debt line on the sheet, not yet filed in the repo.

I believe this was already a line in open work?

<!-- reply -->
> The allow card on session starts. It is on the sheet as "Session-start card is back" (your 16:05 and 16:14 Nov 28 words, line 72). The suspect is the guard's catch-all pattern for MCP tools, added Nov 25, and that is unproven. It needs your Bypass test with the catch-all removed. I added your sighting from today to that line. Whether my four starts showed you a card is unknown to me.

Is this the same as #5, or this is separate? Yes your four starts showed me a card.



```
