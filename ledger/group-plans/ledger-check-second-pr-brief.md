# Brief: second PR of step open-sheet-stays-current

Repo swlshiv/claude-settings. The first PR merged as PR 4251 (faf855d15, 00:32 CST Dec 4, 2026): `lint/check_ledger.py` (rules L1 to L6, SHAPE, CITE, HANDOFF, UNKNOWN), `bin/push-ledger`, `lint/test_check_ledger.py`, decision `gripe-loop`. Earlier plans, in this folder: `keep-current-route-plan.md`, `ledger-push-rules-holes-plan.md`, `ledger-push-check-round1.md`, `ledger-push-check-round2.md`. Read each whole before you plan.

## The owner's words (all by Mac mail, CST)

- 18:12 Dec 3, 2026: the staleness check "jumps the whole order to merge first since the leader staying lucid is most important".
- 18:21 Dec 3: 42a "approved"; 42d "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"; "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently".
- 17:59 Dec 3: "it promised me both a one time cleanup of the open work list + a mechanized way to stop letting go stale".
- 23:41 Dec 3: "ask where it's open work file lives too so you can surface it here on the mac i want to check it myself" (the pushed copy was 6 h stale).
- 23:47 Dec 3: "literally just look at this file holy fuck it's so long".
- 23:50 Dec 3: "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main".

Build nothing beyond these words and the list below without a question first.

## What this PR holds (the plan settles order and split)

1. Done lines need proof (his 23:50 word). A new line on the done sheet must name a merged or closed pull request of this repo, read by REST, or an owner time found on the owner-decisions sheet. The check already makes both reads (rule L3 reads PR states; the owner-time read exists for N12). A new done line with neither refuses. An item that leaves the open sheet (rule L5) must land on the done sheet with that proof, or be named in `--dropped id=reason`.
2. A home on a ledger ref no longer counts. `hooks/ruling_home.py` and `hooks/feedback_guard.py` (about line 187 before PR 4252; find it now) accept a ruling's home on the ledger branch. Under 42d the sheet is a working copy, not a home: a ruling's home is a record on main, a rule, or the repo's todo or debt store. Find every reader that accepts a ledger ref as a home, and what would start to refuse (count the inbox items of the Sim Manager's inbox that rest on such a home; the file is `~/.claude/handoffs/fcd74fd0-e16f-4087-8b1b-a1b41ce392eb.inbox.md`, read only).
3. The push happens on time (`step:ledger-push-is-timely`). The pushed copy went 6 h stale while the owner wanted to read it. Rule `outcomes-mechanize-rules` bars a timer or watcher that costs more than it saves and any read on every tool call. Plan the cheapest form that fits it: for example the Stop-time handoff check, which already runs, reads the sheet's file time against the last push recorded by `bin/push-ledger` and names the push as owed when the sheet changed and no push followed within a limit. State its cost.
4. The three sheets pass the check. The open sheet was rewritten on Dec 3 (one section per lane; item lines `- <id> <what> | <lane> | <state> | <PR>`); the done sheet and the owner-decisions sheet were not. Run `bin/push-ledger` in its preview form on the real folder `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work` (read only: no `--push`, no `--prune`) and report the problem counts by rule. Plan how each class is cleared: by a sheet edit (the Sim Manager does those), or by a change to the check where the check is wrong. No check may be loosened to make the sheets pass.
5. The old tool goes: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\push-ledger.py` is outside the repo; the Sim Manager deletes it after the first push by `bin/push-ledger` succeeds. Nothing to build; name it in the done condition.
6. Review nits left from PR 4251, to fix here: F10 (no test that a pruned plan is absent from the pushed tree), F11 (the owner-time remedy text), F12 (`startswith(b"#")` against the heading regex), N11 (untested).

## Limits

- No check accepts more than today.
- No new long-lived process; no read on every tool call; a log needs a named reader.
- The ledger branch is public: no secrets or personal data.

## Wanted back

A plan of 60 lines or fewer: the acts in order, files and symbols, the split into PRs if one is too big, the risks, questions for the owner (each with options), and the check that proves each act. Each claim about the code carries its file and symbol.
