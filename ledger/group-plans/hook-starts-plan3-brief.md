# Brief: plan 3 of step:warm-hook-process (cut hook process starts), 23:45 CST Dec 4, 2026

Source: Sim Manager feed 22:46 CST Dec 4 to the lane worker. Plan only; no build before the Sim Manager sees the plan and its refuter's verdict.

## Base

Main and stable at cdf51707ba (holds PR 4300, the fork-free python wrapper, and PR 4313, SubagentStart runs one hook).

## Read whole first

Under C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\: hook-starts-plan2.md, hook-starts-plan2-refuter.md, hook-starts-plan2-brief.md, warm-hook-process-plan.md, process-starts-windows-plan.md. Open-sheet line 157 of ..\claude-settings-open-work.md (the item, with the owner's words). The measures: C:\Users\ShivamSemwal\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_cb618494-6d72-432c-b078-37e33b67a146\warm-hook-plan3-measures.md.

## Measures (this PC, cdf51707ba, 3 runs each; Stop 9)

| Event | Starts measured (bash/python/git, other) | Hook wall time added, median |
|---|---|---|
| Bash `echo hi` | 5/2/0, total 7 | Pre 0.44 s, Post 0.90 s |
| Edit of .py | 2/2/0, total 4 | Pre 0.49 s |
| Read of non-.md | 0 | 0 |
| Agent spawn | 6/6/0 + 1 `claude.exe` (call_judge), total 13 | Pre 3.40 s, SubagentStart 0.29 s, SubagentStop 0.71 s |
| Stop | 8/8/0 + 1 `claude.exe` (reply_judge), total 17 | 0.69 s |

Counted from settings.json matched measured bash and python on every event. No hook started git in these runs (mocked API turns; conditional git paths may not have fired). sim_boot_record fires twice per Bash call on Windows (1 bash each, exits on `command -v xcrun`). Unmeasured: node starts (mods), forks inside wrappers, steady-state Bash. Two `git --exec-path` starts in the Bash window, source unknown; the session-board mod runs `git status` at turn end.

## The plan covers

What plan 2's refuter left for a third plan:
1. Route B: the combined Stop entry, with a watchdog thread that prints the merge of finished members a margin before the 600 s cut and exits.
2. Route C: the config_watch fold into the guard's spawn check, in the refuse form (refuse the spawn while a cap file holds an unexplained change; do not revert).
3. Route D: the guard's git reads from files, incl. each worktree's HEAD, the primary's `<common>/HEAD`, and a detached-HEAD fixture.
4. The full list of git starts (Stop, prompt, mods), and how a combined Stop entry could share one git result.
5. sim_boot_record on non-Mac platforms.
6. The owner's ask that all starts be recorded live in one place: extend the generated hook catalog (lint/hook_catalog.py) with starts per event and git call sites; no second page.
7. Whether the measures change plan 2's finding that a warm server does not pay now, with the numbers.

## Owner words the plan must serve (open-sheet line 157)

- 11:46 CST Dec 4, on sim_boot_record: "thers a sim boot recorder that's always  on ?? huh??"
- 11:46 CST Dec 4, on a per-platform route: allowed when forced, the shared route first ("ik we allow splits when we are forced to, it's just not preferred right").
- 11:46 CST Dec 4, on uncounted starts: "they shd frankly all be recorded live in one place kinda like how pages rae made automatically".
- 14:12 CST Dec 3, on a warm process; 14:46 CST Dec 3: "approved plan it".

## Limits

- Guard hooks fail closed (decision guard-hooks-fail-closed): a combined entry never turns a member's refusal into a pass; a member cut at the 600 s row prints before the cut.
- No new timer or long-lived process unless its record shows it costs less than it saves.
- A question to the owner only where the plan departs from main's behaviour or his words, in question form (Goal, Problem, Based on, Departs from, options with Gain and Lose).
- Each route names its files, its tests (red first), its saving per event from the measures above, and its rollout order.
