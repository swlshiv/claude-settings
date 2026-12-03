# Time for the head read: blind plan (question 65; owner: why not increase budget?)

## Brief, word for word

Plan only, no edits. You are a blind planner: nobody's preferred answer is given to you on purpose. Think from the code.

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (GitHub swlshiv/claude-settings). Do not switch branches. `git fetch -q origin main ready-one-head-read ready-budget-derived-2`, then read with `MSYS_NO_PATHCONV=1 git show origin/<branch>:<path>`. Read docs/map/ first.

The situation. A guard hook judges the "mark this pull request ready" tool call. Inside one hook call it (1) scans for running agents and (2) must read the pull request's head commit from GitHub once, AFTER that scan (the owner ruled this: "one head read, taken after the agent scan", approved 09:47 CST Dec 3, 2026). The hook has a time budget; when the hook process is killed by the app's hook timeout, the app lets the tool call through unjudged, so the hook must always finish by itself before the kill.
- On main the budget is a fixed 50 s (hooks/guard_merge.py, READY_HOOK_BUDGET) and the hook kill in settings.json is 600 s.
- Branch ready-one-head-read (PR 4180) builds the one head read after the scan and reserves time for it: row `ready-mark-head-read` in hooks/limits.json (2.868 s, the max of 40 samples; a later re-measure gave max 1.808 s, median 0.805 s). The scan stops that much before the budget's end.
- Branch ready-budget-derived-2 (PR 4210, stacked on it) derives the budget from the 600 s kill minus a measured cleanup tail (row `ready-hook-cleanup`, 1.215 s), so about 589 s.
- The owner earlier approved the sentence "the agent scan stops at the budget's end" (called 61a). Reserving time for the head read changes that sentence.
- Rule in force (decision outsider-fixed-numbers on main): no number of ours without a measure; a number set by an outsider (the app, GitHub) is taken as given.

The owner's question, word for word: "why not increase budget?"

Your task: answer him properly. Work out every real way the head read can get its time, and say for each what it costs and what breaks. At least weigh: raising the budget; raising or changing the hook kill itself (is 600 s truly an outside limit or a setting of ours? read settings.json and the decision records guard-hooks-fail-closed and ready-mcp-mark-guard, and say what the evidence for "the app's own limit is 600 s" is); starting the head read in parallel with the scan and using its answer only if it finished after the scan ended; doing the head read in a different hook or a different step; shrinking the scan; making a late or failed head read refuse the mark instead of needing reserved time at all; anything better you see. For each: does a commit pushed during the scan still get refused, can the hook ever be killed mid-work, how many reviewed lines reopen on the two branches.

Report, at most 35 lines: a direct answer to "why not increase budget?" in two sentences a non-programmer can follow; then the ways as a short table (way, works?, cost, risk); then the one you would build and why; then what you could not verify, marked unknown. Cite file:line for each code claim.

## Plan, word for word

**The answer.** We are already raising it. PR 4210 (the derived budget) lifts the check's time from 50 s to about 10 minutes. A bigger limit does not take away the need for a stopping point, though. The search through the helper agents' logs could still run to the very end, and the final GitHub lookup must come after it, so the search has to stop a few seconds early at any limit. Those 3 seconds are now half a percent of the limit and in practice never get used.

**Premises**
- The budget on main is a fixed 50 s: holds (main `hooks/guard_merge.py:480`).
- The hook kill is 600 s: holds, but it is our setting (`settings.json:288`, on both branches).
- "600 s is the app's own limit": fails as stated. The only evidence is the source text of the `hooks/limits.json:22-28` row, which quotes the docs: "Defaults: 600 for command". That is a default, not a ceiling. The docs page I read names no general maximum.
- "A killed hook lets the call through": holds only because of our setting. The docs offer `onFailure: "block"`, which refuses the call on a timeout. We leave it unset, and `hooks/test_wrappers.py:128` pins that.
- "4210 gives about 589 s": partly holds. The whole call gets 600 − 1.215 = 598.785 s (branch-2 `guard_merge.py:489-500`). 588.8 s is only the page read's share, after the 10 s hold-back (`:481`).
- "The head read needs reserved time to be safe": fails. With under 1 s left, the head read already refuses as unknown (`:2930-2932`), and it runs only inside the time left (`:2934`). The reserve stops false refusals and absorbs the overrun of the last agent file read. It does not decide whether a push gets through.

| Way | Works? | Cost | Risk / lines reopened |
|---|---|---|---|
| Raise the budget (what PR 4210 does) | Yes, up to the kill less cleanup | A hung GitHub read now holds the session up to about 599 s before it refuses. Main capped that read at 20 s (main `:2844`). | A stop point is still needed. 0 lines. |
| Raise the kill above 600 s | Unknown: any app maximum is unread | It is our number, so it needs a measure (decision `outsider-fixed-numbers`). Hangs get longer. Old sessions keep their start-up kill. | Debt `guard-hook-600s-recheck` (the 600 s re-check) is unfilled. 3 files. |
| Drop the reserve; a late read refuses (61a word for word) | Safe: a push is still refused | A false refusal only after a scan of about 599 s | The stop is checked between files only (`:2856`), so one large 4 MB file read just before the end could run into the 1.215 s cleanup tail and past the kill. About 50 lines in 4 files on PR 4180, 2 lines on PR 4210 (rough count). |
| Head read in parallel with the scan | No | Saves about 0.8 s (median) | Fails ruling 63b (one head read, after the agent scan). GitHub can answer before the scan ends even when the reply lands after it, so a push made during the scan goes unseen. Reopens most of `ready_mark_hit`. |
| A different hook or step | No | n/a | Hooks on one event run in parallel (docs), so a second entry cannot run "after the scan". PostToolUse cannot refuse. The merge tool's own ready mark sends nothing (main `merge/merge.py:2321-2325`). |
| Shrink the scan | Partly | The stop bites less often | It does not remove the stop. Agent file counts are unmeasured. Reopens the scan code. |
| `onFailure: "block"` on the guard hook | Yes, and it closes every let-through | One crash or kill refuses every call: block refused every call on a slow python alias in the 2026-10-12 incident. | A guard-wide change that needs an owner ruling. Reopens `test_wrappers.py` and decision `guard-hooks-fail-closed`. |

**What I would build.** Keep PRs 4180 and 4210 as they are. They reopen 0 lines. A push during the scan is refused (branch-2 `:2930-2940`, after `:2854`). The hook does not get killed mid-work, because the head read runs only inside the time left and the reserve absorbs the last file's overrun. The one thing to ask the owner is to confirm 65a (the 2.868 s reserve) as the wording that replaces 61a. Raise two items as separate questions, not inside these PRs:
- The hung-read wait of up to 10 minutes. Debt `guard-hook-600s-recheck` measures it.
- `onFailure: "block"`, which removes the let-through risk at its source.

**Unknown**
- Whether the app accepts a `timeout` above 600 s. I read only the first third of the docs page (100,000 of 300,000 characters).
- How long one 4 MB agent-tail read takes.
- How many agent files a session holds when it marks a PR ready.
- How long the head read takes on Mac and in the cloud.
- How long the hung-read wait is in practice. Both readings of `guard-hook-600s-recheck` are unfilled.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`, `settings.json`, `hooks\limits.json`, `docs\decisions\ready-mcp-mark-guard.md`, `docs\decisions\guard-hooks-fail-closed.md` (read on `origin/ready-budget-derived-2` unless main is named).
