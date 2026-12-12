# Refuter's verdict on plan 2 (hook process starts), 11:36 CST Dec 4, 2026

Verdict: REVISE (opus). The plan can reach its goal; four gaps change what it builds. Kept here in the Sim Manager's words from the refuter's report; re-check each claim before a build rests on it. Main was bac74e8788 when it read; no commit since the plan's base touches settings.json, git_reads.py or config_watch.py.

## Premises

- P1, P3, P4, P5, P6, P8, P10 to P14 hold. P2 (4 starts per wrapper on this PC) and P15 were not checked.
- P9 is short by one reader: lint/test_start_check_wiring.py:64 checks for the literal text `for p in python3 python`. Route A must keep that text in its outer loop or re-point the test.
- The 600 s row `command-hook-timeout` is already on main (hooks/limits.json:24). Ruling 86e gives 600 s only to hooks that make a model-judge call; Q-A (a) would give it to non-judge Stop members too, so its Departs-from line must say so.
- "The field caps apply to the joined text" fails in effect: `hook_text.fit` cuts only on a limits row marked enforced and verified (hook_text.py:5), and the Stop rows near limits.json:129 are neither.

## Simpler routes

- Route E: no combined entry. `agent_brief.py` prints the `local_time --agent` line itself (or imports it). Same 2 starts saved per spawn, no merge code.
- Route C: have the guard REFUSE a spawn while a cap file holds a change nothing explains, in place of reverting at PreToolUse and allowing. The app reloads settings 1.8 to 8.1 s after a write (P13), so a revert milliseconds before the spawn may lose that race (an inference, not probed). The planned test checks the file, not which model the app spawns with.

## Gaps

- Route B, time limit: the entry prints one merged answer at the end, so a harness cut loses the blocks of members that already finished. Per-member deadlines (Q-A b) cannot work on Windows (no `signal.alarm`; a thread cannot be stopped from outside). Fix to plan: a watchdog thread that, a margin before the cut, prints the merge of the finished members and calls `os._exit(0)`. Rebuild Q-A on that.
- Git count (the owner's 09:26 ask): the plan counts only the guard's git. Not listed: Stop: ruling_home.py:415, :432 and feedback_guard.py:477, :696, :775, :1301, :1683 (conditional; count per Stop unknown); prompt: stale_install.py:149; mods at each turn end: mods/desktop-statusline/hooks/register.tsx:123-124 (2 git) and mods/session-board/hooks/register.mjs:339 (1 git). A combined Stop entry could share one git result between members.
- Route D: reading files in place of git also needs each worktree's HEAD and the primary's `<common>/HEAD`, not only the gitdir files. Add a detached-HEAD fixture.
- Rollout step 2 works only if an install runs on every machine between the two merges (unknown). Cheap fix: the combined row's missing-script branch prints a stderr line, as call_judge does at settings.json:345.
- Route F: call_judge matches `Agent|AskUserQuestion|ArtifactData`, blind_brief `Agent|Task`; combining for Agent alone leaves three rows; the merge rules for PreToolUse deny and ask are not designed.
- Small: the entry must set UTF-8 on the real stdout itself; joining report_guard and stall_watch reasons repeats the correction tail (report_guard.py:345-348).

## What the Sim Manager does with it (11:36 CST)

- Feeds now, no owner word needed: Route A (the fork-free python wrapper, the largest cut) and Route E in the refuter's simpler form.
- Holds for a third plan after Route A is measured: Route B (combined Stop entry, with the watchdog), Route C (the refuse form), Route D (with HEAD reads), the full git-start list. Their questions go to the owner then.
- The warm server and its Q1 to Q3 stay parked: the plan and this verdict agree it does not pay now.
