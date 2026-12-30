# Handoff of lane lane-brings-main-in-when-behind

Old session: session_017No8scZWiuMC217EXD3QP7 (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:24:19.178278Z)

# Handoff, 2026-12-28 10:23 CST

The work is finished and merged. The seven-day usage limit (95%) now refuses every call except saving work, so two small things are left undone. To lift one refusal, type `override usage-brake`.

## Waiting on you
Nothing.

## Goal
"Ok let's definitely execute so not B, kinda A, but Have the plan run through 2-3 refuters first and then we go from there" (you, Dec 27 15:57 CST, page card 1108, the behind-main warning).

You then picked option F, "Tell it after 20 merged pull requests" (Dec 27 21:05 CST).

## Where things stand
- **Merged:** #6052, the behind-main warning, as merge commit 567c11b02. Main's run after it was green, and the after-merge steps ran.
- **What it does:** at any prompt, agent notices included, a lane with its own work is told once when main has 20 or more merged pull requests it lacks. It moves nothing and uses no network.
- **Branch:** `lane/lane-brings-main-in-when-behind` at 567c11b02e, in worktree `.claude/worktrees/behind-main`. It was clean at my last check (06:26 CST).
- **Running:** no agents, check-ins, servers or mail wait.
- **Code:** `behind_line` in `hooks/clean_forward.py` and `behind_main_line` in `hooks/local_time.py`. The tests are `case_behind_line_*` in `hooks/test_local_time.py`, and the record is `docs/decisions/fast-forward-clean-start.md`.

## Still open
- **Half the step is unbuilt.** Step `lane-brings-main-in-when-behind` also asks that a lane bring main in by itself. Only the warning is built. Triage was told.
- **Unchecked on your computer:** whether the prompt hook fires on agent notices in a local session. It does in the cloud.
- **Waiting page:** it is behind main's `page.html`. I have not been able to tell triage this time.
- **Session title:** stuck showing `bz`; it should read `fin`.
- **Stall-watch note:** `docs/notes/stall-watch-literal-in-queue.md` records a stall-watch test that failed once in the merge queue. Nobody has found the cause.
- **Prose check:** the merge tool marked four lines of the new record and note as unbacked, none as stale.
- **Archiving:** a lane never archives itself (decision `session-tiers`), so triage archives this one. I told triage.

## Notes: how it went (Central time)
| When | What |
|---|---|
| Dec 27 15:59 | Brief from triage |
| about 16:00 | Plan drafted; two refuters both said revise |
| 16:03 | Plan and a 1-day or 2-day pick mailed to triage (mail `8a6629c3b383`, the plan) |
| 18:35 | I took 1 day after a third refuter (mail `2732efc20ffa`, the pick) |
| evening | You asked about counting pull requests; 40 and 20 were added to the card |
| 21:05 | You picked 20 |
| Dec 28 00:28 | Build started |
| 00:40 | Review round 1 failed; the fix check passed |
| 01:47 | Merge queue dropped it over extra git calls; fixed |
| 02:16 | Usage limit stopped work |
| 05:18 | Merged |

## Notes: what the refuters changed
- Measuring "days behind" from the branch point counted quiet time on main as lag.
- A stored day count went silent after a lane took main in.
- "Once per new main head" would have printed at nearly every prompt.
- Your pick of a count replaced the age measure.

## Notes: what review and CI caught
- **Review:** no tests for the cost or the silent cases, a wrong cost statement, and a second branch in one checkout that was never told.
- **CI:** the record named a code file without naming its test.
- **Merge queue:** the warning ran git for lanes that lacked nothing, which broke the waiting page's git-call limit.
- **My note:** its sighting count must sit on the same line.

## Notes: guard refusals worth knowing next time
- Switch to the lane branch in its own call before recording the lane role.
- Mark ready with `--role lane --step <slug> --ready` in one call; confirm with `--confirm --head <full sha>` alone.
- A push that adds tests needs a `Red-run:` line, and a `Case:` line when it says `none`.
- A ready pull request takes no push; return it to draft first.
- A shallow cloud clone needs `git fetch --unshallow` before the merge tool will run.
- A worktree comes from `EnterWorktree`, never `git worktree add`.

## Deviations
- I wrote the tests and code myself, with no separate test writer.

## Later message (2026-12-28T16:24:40.524188Z)

> **Done**
> - RECORDED: handoff rewritten at `/root/.claude/handoffs/176cc7e8-92ab-5aba-803a-ffe49fe14c11.md`; the behind-main warning is already merged (#6052, merge commit 567c11b02).
>
> **Deviations**
> - The seven-day usage limit refuses calls, so the session title still shows `bz` instead of `fin`.
> - Triage has not been told that the waiting page is behind main.
>
> **Next**
> - Branch `lane/lane-brings-main-in-when-behind` (merged, in its worktree); uncommitted files none at 06:26 CST; unpushed commits none; running agents none.
> - Triage archives this lane.
> - Unstarted: none.
