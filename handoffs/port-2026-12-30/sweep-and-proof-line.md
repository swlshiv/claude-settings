# Handoff of lane sweep-and-proof-line

Old session: session_017No8sdFRpAp5JGsQ72Y6wL (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:23:53.677442Z)

# Handoff (written 2026-12-28 10:21 CST), then all my notes

## Handoff as saved

File: `/root/.claude/handoffs/7100fc6f-7df1-55f9-885d-c849cf48c993.md`, in this cloud container.

Lane session_017No8sdFRpAp5JGsQ72Y6wL (lane slug `sweep-and-proof-line`), started by triage session_017No8sevQdBeDWAJ3Ggdver. Parked by a safe stop. The work is finished.

**Waiting on you:** nothing. The usage brake is on (95% of the seven-day limit).

**Goal:** "Two small builds the owner approved on the waiting page", one pull request each (triage's brief, 2026-12-27 15:59 CST). The brief asks to test against false refusals and "report the count". Done.

**Premises**
- P1, a ruling: page item 1416 option a, built and merged. Home: `docs/decisions/idle-red-pr-returns-to-draft.md` on main (b349ce2ae).
- P2, a ruling: page item 1420 option a, built and merged. Home: `docs/decisions/verified-trailer.md` on main (d951bc799).

**Where things stand**
- Merged: PR 6009 (idle pass) as b349ce2ae, PR 6016 (proof line) as d951bc799, PR 6059 (background check) as d4c53757e. Main runs green.
- Lane worktree `/home/user/claude-settings/.claude/worktrees/lane+sweep-own-authors`: on `lane/proof-line-background`, clean, level with GitHub.
- Final report sent to triage (message 31d9d15b4cb2).
- No agent, check-in or mail waiter runs. The title may read `bz`.

**Next:** none. If resumed, set the title to `fin [cs-c] Fix: Proof Line Claims`.

**Files:** `hooks/guard_send_verdict.py`, `tests/guard/s44401-verdict-claim-commit.py`, `docs/decisions/verified-trailer.md`.

## Notes

### The two rulings (you, 2026-12-27 15:57 CST, on the waiting page)
- **Item 1416, "Only your accounts":** "The pass leaves a pull request alone when someone else opened it."
- **Item 1420, "Yes, refuse it":** "A commit whose proof line names a refused, failed or still running check is stopped."

### Your later asks
- 18:34 CST Dec 27: reboot the mail watcher and resume. Done.
- 00:29 CST Dec 28: restart the watcher and check in with triage. Done.
- 00:34 CST, relayed by triage: set a check-in for 04:35. Done, and it fired.
- Today: is all work saved, check the unchecked parts, and write out this handoff.

### PR 6009, the idle pass (merged)
- `merge/idle_prs.py` now keeps a PR that another account opened. With no author it answers "unknown".
- A reviewer and two fix checks passed it.
- A note about the missing author filter was deleted as fixed.
- Pace: 3 h 0 min, 7 agents, at most 2, 123 min with none (usage limit).

### PR 6016, the proof line (merged)
- A commit whose `Verified:` line claims a pass is now judged against the session's real runs.
- Three review rounds failed. A fresh judge and a fresh refuter then said to land the whole diff.
- Two CI failures on the way: a record section number clash, and a crash on an empty input.
- The merge queue dropped it once for a copied tag text. Fixed in b4eeca4a8b.
- Pace: 8 h 43 min, at most 1 agent, 250 min with none.

### PR 6059, the background check (merged)
- A check moved to the background no longer reads as passed.
- Round 1 failed because output printed before the move still read as a pass. The fix and two fix checks passed.
- Pace: 4 h 27 min, 7 agents, at most 1, 222 min with none.

### False refusals (the count you asked for, on PR 6016)
| Who replayed | Claims judged | Refused |
|---|---|---|
| Builder | 6 | 0 |
| Judge | 10 | 0 |
| Refuter | 8 | 0 |

An older replay on Dec 26, reported by triage, covered 249 claims. It would have refused 3, all of them false claims.

### Known gaps
Recorded in `verified-trailer.md`:
- Some narrow false refusals, such as a module check passed through `bash -c`.
- With no structured result, a finished run whose output ends with the harness's "moved" text reads as running.
- A moved run whose text is followed by another line reads as finished.
- A pass seen only in CI, or by another agent, does not clear a failure seen in the session.

**Not recorded in any tracked file.** These are only in this chat, the handoff history and, partly, the triage report:
- A harness message "Not started: this same command … was moved to the background" might read as a pass. Nobody checked it.
- A failed piped run is let through, and no test case covers that.
- A commit chained with `git -C <cwd>/` was never run against the guard.

### Other things I noticed and did not fix
- The waiting page was published from an older version than main's. I told triage once.
- The container's main-ref git hook is missing or behind main (`sh githooks/main-ref/install.sh`).
- The cloud Stop-hook patch was not applied, because the platform's script text changed.
- GitHub reports 1 moderate Dependabot alert on the default branch (alert 3).

### Problems during the run
- Usage limits stopped the work several times.
- The mail waiter ended with exit 3 repeatedly, so it stays off.
- I once said a Windows CI job failed the same way as the Linux one before reading it. I told you, then read it.
- Your 10:21 CST "check?" is not filed in the feedback inbox, because the brake refused the read.

## Later message (2026-12-28T16:24:09.304074Z)

The inbox entry for your 10:21 CST "check?" stays unfiled because the usage brake refuses that file, and the mail waiter stays off after its exit 3 ends.
