# Plan A. `waiter` (guard rule that refuses a pause or a polling loop)

**The refuter's changes win over the plan where they differ.**

## protects

PREMISES
- Fails on the evidence (mail claim): "agents wait for their own GitHub run". None of the 8 example lines waits on GitHub. In this cloud session's own transcripts, 38 calls were refused by the rule: 9 from the main session, 29 from agents. 25 of the 29 agent calls wait on the output file of a background command (`.../tasks/<id>.output`). 0 of the 29 wait on GitHub. The other calls behind the 602 count are unknown.
- Half holds (mail claim): "they need one allowed way to wait, named in the refusal". A way exists for a pid: `~/.claude/bin/wait-pid PID`. No way exists for an output file, a line in a log, or a GitHub run.
- Fails as worded (brief): "`sleep 20; grep ...` twice in one turn is refused". Two such calls pass. The two refused calls (03:07 and 03:17 CST Dec 25) were `sleep 20; for f in ...; do ...; done`. The loop word tripped the rule.
- Holds: Monitor is allowed. Agents used it once in these transcripts.

WHAT THE RULE PROTECTS (decision `agents-wait-with-monitor`)
- Harm: a session that waits by a loop of turns, each of which prints a word.
- Owner, 2026-10-11 and 2026-10-12: Monitor is allowed, and the rule refuses "only real waste": a loop that pauses, two or more pauses, one pause of 25 s or more, and foreground watchers. The record paraphrases him. It holds no verbatim words and no clock time.
- Owner, 2026-10-16 01:47 CDT, "Status read only", and 03:00 CDT, "Change them too" (decision `ci-wait-reads-run-status`): no program and no agent runs `gh run watch`. Each wait reads the run's status until the run ends or its deadline passes. Reason: one watch made 131 API calls in 60 s.

## cause

Read at origin/main 69a0eabe00.

1. The loop flag covers the whole command, not the loop. `waiter_verdict` in hooks/guard_stream.py:1650 sets `loop` when any segment starts with a loop word. Line 1676 then refuses any pause, also one before or after the loop. The record says "a loop that pauses", so this is a false alarm. The old notes file already names it: `waiter-loop-flag-spans-command`, "rare and harmless". It is not rare now: 6 of the 9 main-session refusals here, and example 2 of the mail (`sleep 8; ... for b in ...`).

2. No allowed form fits what an agent waits for. An agent starts a check in the background and gets an output path, not a pid. After the refusal, many agents here ran `pgrep`, then `ps`, then `wait-pid PID`: two to four extra calls. The harness writes `[exited with code N]` as the last line of that output file. `JOB_END_LINE` in hooks/stall_watch.py:1126 already reads that line.

3. The refusal names the wrong first remedy. `WAITER_REASON` (guard_stream.py:1684-1697) leads with `wait-until TIME`, which is itself refused in the foreground from 25 s (guard_stream.py:1608-1631). Mail examples 1 and 3 took that remedy and were refused again. The text also says to wait for the "CI-wake notice". That notice follows a PR call, so a run started with `gh workflow run` has none. One text serves the main session and an agent.

Each real line against the cause: mail 2 is cause 1. Mail 4, 5, 6 and 7 (loops that grep a log) and 8 (`sleep 240; cat ...output`) are cause 2. Mail 1 and 3 are cause 3.

## change

Order of acts. Each ships alone. Act 1 needs no new file.

ACT 1. Judge the pause that is inside the loop.
- In `waiter_verdict`, keep a loop depth. A loop word opens a loop, also after `do`, `then`, `else`, `{` or `(`. `done` closes one. A pause counts as looped only when the depth is over 0 at that pause.
- A PowerShell loop never meets `done`, so it stays judged as today.
- Keep the lines `if sleeps and loop:` and `return sleeps[0][0]` as they are. The mutant row "waiter: a loop around a short sleep is let through" in hooks/mutate_guard.py matches that text.
- I ran a prototype in memory on the 38 real calls. 6 pass, all from the main session, and the other 32 get the same verdict as today. The prototype also let a real loop through: `for i in 1 2; do for j in 1; do ls; done; sleep 1; done`. It missed the inner `for` after `do`. The words "also after `do`" above close that hole.
- Proof: the new cases red on 69a0eabe00, green after. The existing `waiter`, `ci-wait` and `wait-until` cases stay green.

ACT 2. Give the missing wait: `bin/wait-output FILE... [--match REGEX] [--timeout SECS]`.
- It ends when every FILE holds the harness end line, or a line that matches REGEX. It imports `JOB_END_LINE` from hooks/stall_watch.py and makes no copy.
- It uses `split_args` style parsing, heartbeat and poll loop from hooks/wait_common.py. FILE... and `--match` need a small extension there, because `split_args` takes one positional.
- Exit 0 done, 124 at the timeout, 2 at once for a missing file, a path that is no regular file, or a bad regex. Default timeout 540 s, as `wait-pid` has, under the Bash cap of 600 s.
- Cost per wait: 1 process, no file written, no process left. The guard needs no new allowance: a helper call has no `sleep` in its text, as with `wait-pid`.

ACT 3. Give the GitHub wait: `bin/wait-run RUN_ID [-R OWNER/REPO] [--timeout SECS]`.
- It reads the run's status on the one schedule `pauses` in hooks/ci_wake.py:308, through `gh_json`, so reads use the App login. At most 18 reads in 540 s. It ends early on a failed job, prints the failed job names, and never says green on a failed read (exit 3, unknown).
- This is the form his 2026-10-16 words ask for.
- No sampled line needs it. Build it for the runs that agents start with `gh workflow run`, or drop it if the full log on the Mac shows none.

ACT 4. Name the fit way in the refusal, by caller. guard.py:1832-1836 already knows `agent`.
- Agent text, first line: "To wait for your background command, run `~/.claude/bin/wait-output FILE` with the Bash timeout at 600000. For a line in a log add `--match REGEX`. For a GitHub run use `~/.claude/bin/wait-run RUN`."
- Main session text, first line: "End the turn. The completion notice of the background command wakes this session."
- `wait-until` moves to the end, for a clock time only.
- `PATTERN_POLLER_REASON` (guard_stream.py:2501) also names `wait-output`.
- The remedy check in tests/guard/s06590-stream.py:1503 runs every form a remedy names. Add FILE, REGEX and RUN to `WAIT_SAMPLES`.

ACT 5. Rewrite the list in decision `agents-wait-with-monitor` in place: the loop bullet says the pause is inside the loop, and the helpers get their cost line. Delete the line `waiter-loop-flag-spans-command` from docs/debts/notes.md, which takes deletes only.

Test practices used: P2 (red on a named old commit), P3 (each refusal case names its rule), P5 (no fixed sleep, a synthetic clock), P9 (no case is dropped), P12 (add rows to the s06590 tables first). Merge practice used: M3 (own run green, clean merge).

Risks: a main session that calls `wait-output` in the foreground with a time limit over 60 s still meets rule `fg-bash-while-bg`. That is right, because its notice wakes it. `wait-output` on an idle file holds an agent up to 540 s, as `wait-pid` does today.

## red cases

- Allow, red today: `sleep 8; git fetch -q origin; for b in a b; do git log -1 $b; done; tail -3 f` (mail example 2, cut).
- Allow, red today: `for f in a b; do cat $f; done; sleep 5; ls`.
- Deny, green control: `for i in 1 2; do for j in 1; do ls; done; sleep 1; done` stays refused by `waiter`. My first prototype let it through.
- Deny, green controls: `while sleep 5; do ls; done`; `until ls; sleep 5; do ls; done`; the newline form of a loop; `while(1){Start-Sleep 1}`.
- Deny, green control: `for ...; done; sleep 5; sleep 5` stays refused, now by the two-pause arm.
- Agent call `sleep 240; cat x.output`: the deny names `wait-output`. Red today, because the text does not name it.
- Main-session call of the same command: the deny says to end the turn, and the agent text does not show.
- `wait-output`: a file that gains `[exited with code 1]` during the wait ends it with exit 0; the same text in the middle of the file does not. A missing file exits 2 at once. An unchanged file exits 124.
- `wait-output --match`: a matching line that is already there ends at once; a bad regex exits 2.
- `wait-run`: a fake gh that reports completed, a failed job, two failed reads in a row, and a rate limit. The failed reads give unknown, never green. Count the reads against the `pauses` schedule.
- Remedy check: every form in both new texts is allowed by the guard itself, in the foreground and in the background.

## bypass

The reviewer will try three things first.
1. Hide a looped pause behind a nested loop, or behind an early `done`, so that the depth falls to 0. The nested-loop case above covers the first form.
2. Use `wait-output` as a long pause on a file that never ends. A device such as /dev/null exits 2. A regular idle file still waits to the timeout. That is one bounded call and prints no loop of turns, so it is the same limit that `wait-pid` has.
3. Repeat single `sleep 24` calls, one per turn. This passes today and still passes. The rule reads one call, and this plan does not change that.

## files

- hooks/guard_stream.py
- hooks/guard.py
- hooks/wait_common.py
- bin/wait-output (new)
- bin/wait-run (new, act 3)
- tests/guard/s06590-stream.py
- hooks/mutate_guard.py (one new mutant row for the loop depth; or a file in hooks/mutants/)
- lint/test_wait_output.py (new)
- lint/test_wait_run.py (new, act 3)
- lint/test_ci_scope.py (only if the CI scope must pair the new helpers with their tests)
- docs/decisions/agents-wait-with-monitor.md
- docs/debts/notes.md (one line deleted)
- Overlap: none with guard_core.py, guard_frozen.py, guard_readonly.py or guard_paths.py. Item E changes hooks/guard_stream.py too, and item H changes hooks/mutate_guard.py, so land those in turn.

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. Main fault: premise "Holds: Monitor is allowed. Agents used it once" FAILS. That one call was refused by this same rule. At 02:50:56Z Dec 25, 2026, agent-a4c993e3d474e6156 called Monitor with `until grep -qE ... tasks/b1b62ih3e.output; do sleep 5; done; grep ...`. The answer was "PreToolUse:Monitor hook error: waiter: ...". Decision `agents-wait-with-monitor` says the owner allowed Monitor (2026-10-11 and 2026-10-12), so the guard breaks his ruling today. The plan has no act and no red case for it.
- How that happens: the settings matcher names no Monitor, and guard_core.py:52 has SHELL_TOOLS = Bash and PowerShell only. The harness appears to send a Monitor call through the Bash hook. The guard then reads it as a foreground Bash loop. The exact payload is unknown. The lane must measure it first, because the fix needs a field that tells Monitor from Bash.
- Second Monitor gap: commit f58db013f2 (allow Monitor) put Monitor first in the remedy, and commit 2b96e1c7ca still named it. WAITER_REASON (guard_stream.py:1684-1697) no longer does. The record still says that the remedy names Monitor. Act 4 rewrites this text and does not put Monitor back.
- Act 1, cause HOLDS: guard_stream.py:1650 sets the loop flag for the whole command, and 1676 refuses any pause. `for f in a b; do cat $f; done; sleep 5; ls` is refused today.
- Act 1 as worded is not safe to build. LOOP_WORDS (line 1438) holds `do` as well as `for` and `while`. If each loop word opens a level, `for ...; do` opens two and `done` closes one. The plan's own case `for ...; done; sleep 5; ls` then stays refused (I ran it).
- If `do` is left out of the count, real loops pass that are refused today. I ran these: `time for i in 1 2; do ls; sleep 5; done`; `! while true; do ls; sleep 5; done`; `while true; do (for j in 1; do ls; done); sleep 5; done`; the same with `$(for ...; done)`, with `x=$(for ...)`, and with a `for` inside a `case` arm. In the last four, the inner loop's `done` drops the depth to 0. The plan names only the nested `for` right after `do`.
- Bypass that act 1 opens and the plan does not name: a pause in a function that a loop calls. `f(){ ls; sleep 10; }; while ! f; do :; done` and `f() { sleep 10; ls; }; for i in $(seq 50); do f; done` are refused today. Both pass under every depth count I tried. Keep today's whole-command flag when the command defines a function, and add both as deny controls.
- Safer count: `do` opens and `done` closes, since `do` always stands first in its segment. Add the test part of a `while` or `until`, up to its `do`. Keep today's verdict for a PowerShell loop.
- Cause 3 FAILS in part. Mail example 3 waits 22 s, which is under the 25 s limit. It was refused because its TIME is `$(date ...)`, not a literal (`wait_until_far`, guard_stream.py:1626-1627). Example 1 also has a `$(date ...)` time. The refusal text never says this. I ran example 3's wait with `--timeout 24` added, and it is allowed. Act 4 only moves `wait-until` to the end. It must also say: for a short pause use `sleep N` under 25, or give a literal time or a `--timeout` under 25.
- Act 2 premise HOLDS: the end line is real. stall_watch.py:1124-1126 records it on 1,486 of 1,488 jobs. Reuse JOB_END_TAIL_BYTES too, or the tail read that `job_running` (line 1130) already does, so there is no second reader.
- Act 2 gap: the helper ends when EVERY file is done. Mail example 5 stops when ANY of two files answers. Examples 4 and 7 wait on logs that never get the harness end line, so a build that dies before its match holds the agent for 540 s. Allow a match in one file OR the end of the job's output file.
- The plan's unknown "is a workflow agent woken by its own background command" is partly answered here. 76 completion notices reached workflow agents in these transcripts. Each came after a tool result, inside a running turn. None came after an agent had ended its turn. So a notice does not show that an agent can stop and wait. This supports a blocking helper for agents, but not for the main session.
- Act 3 (`bin/wait-run`): drop it. The plan says that no sampled line needs it. In my count, 1 of 31 refused agent calls here names gh, and it may not be a wait. The capability also has a home already: `watch_run` in hooks/ci_wake.py:319 reads one run on the `pauses` schedule, ends early on a failed job, retries once and raises Unknown. The plan reuses only `pauses` and `gh_json`, so it would write that loop a second time.
- Act 4 gap: REMEDY_CONSTANTS in tests/guard/s06590-stream.py:1509 lists the texts that the remedy check reads. A second text for agents must be added there. The plan names only WAIT_SAMPLES.
- Rulings: no act goes against one. The full mix of the 602 Mac refusals stays unknown.

## simpler route

Three acts, with no new helper at first. (1) Let a Monitor call through the loop arm, as the owner ruled, and name Monitor in the refusal again. (2) Fix the loop count with `do` and `done`, and keep the whole-command flag when a function is defined. (3) Correct the text about a `wait-until` time that is not a literal. Then make one probe: does Monitor hold a workflow agent until its condition is true? Build `wait-output` only if it does not. Drop `wait-run`. This gives up a blocking wait for agents until the probe is done.
