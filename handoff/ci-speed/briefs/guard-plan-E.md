# Plan E. fg-bash-while-bg: a foreground call is refused while only `mail wait` runs, or because a heredoc's text names a test

**The refuter's changes win over the plan where they differ.**

## protects

Read at origin/main 69a0eabe00. Decision fg-bash-while-bg (a long foreground command waits in the background while the session's agents and background commands run).

Mistake: a long foreground call held the session still, so no notice from its agents or background commands could be read until it ended.

Owner rulings:
- 2026-11-16 13:47 CST: "refuse only commands that can run long, such as tests, lint, merges, builds and installs, or anything asking a time limit over 60 s. Quick reads stay in the foreground."
- 2026-11-25 18:33 CST, on exempting merge: "approved kind of, shouldn't it automatically go to the background in 2 minutes? ORR we spawn a session with the objective of just merging and then ending that session?"
- 2026-12-02 09:17 CST, on the tree-switch reason: "resolve". This plan does not touch that reason.
- On the waiter, 2026-11-12 14:17 CST: "I'm okay with A for Q1" (decision session-messages).

PREMISES. I replayed the 27 foreground-reason refusals found in this session's own transcript against the guard code of this worktree.
- "`mail wait` counts as background work": HOLDS, and it is the main cause. In 19 of 27 it was the ONLY open background job. In 7 other work was open beside it. In 1 it was not running.
- "`git diff --stat` refused because the line held the path mailbox-tests.py": FAILS as told. The call began with `python3 .../mailbox-tests.py`, a script run, and the guard named that. `git diff --stat /a/mailbox-tests.py` alone passes. The file is named like a test, so it reads as one.
- "A heredoc with the text `python3 hooks/test_mail.py` was refused as a long call": HOLDS.
- "It passed when timeout was 59000": only partly the reason. A timeout over 60000 is refused as long by itself, but a call with 59000 was still refused at 09:10 UTC because it ran a test.
- Prior work, step too-complex-refusal-study: a different refusal, from the Claude Code program, not ours. machine-load-brake: not touched; its CPU read shares fg_long_segment, so that function must not change.

## cause

1. What counts as background work. hooks/guard_stream.py:2303, background_work_running, returns bool(jobs) from scan_jobs in hooks/stall_watch.py, which lists every open job and reads no command. A cloud session is told to keep `mail wait` running (mail_line in hooks/session_start.sh), and the Stop check blocks a stop without it. So background work is nearly always true there. The waiter exists to wake an IDLE session, and a session in the middle of a call is not idle. The same file already leaves `mail wait` out of the tree-switch reason (_tree_job_hit, line 2442). Decision session-messages records this cost as "the price"; a session wrote that, not the owner.

2. Text read as commands. hooks/guard.py:1849 judges split_segments(stripped). `stripped` is strip_heredoc_bodies(raw) at line 1553 with no per-body reading, so one interpreter or runner in the call keeps every heredoc body in view (hooks/guard_core.py:1208). Prose and Python source are then read as shell segments. The matches included "make" from a commit message and "test_sim_test.sh, which takes no argument". This is the fg-bash-while-bg form in debt heredoc-written-run-false-alarm.

## change

Two small changes. The long-command list stays as the owner ruled it.

1. hooks/guard_stream.py: give background_work_running a keyword such as `skip_mail_wait=False`. When true, it calls scan_jobs with `extra` and drops a shell job only when its WHOLE command is one `mail wait` call:
   - one segment, whose command word is `mail` (bare, or ending in bin/mail) and whose first argument is `wait`;
   - no substitution, pipe, chain or second command.
   A job with no readable command, and every agent, still counts. hooks/guard.py:1850 passes true. hooks/swlshiv_precompaction.py:2203 keeps the default, so its reminder and its pull request reads do not change. All 38 waiter starts in this session's transcript were exactly `~/.claude/bin/mail wait`.

2. hooks/guard.py:1849: judge fg_long_hit on split_segments(strip_heredoc_bodies(raw, shells_only=True, per_body=True)). That reader exists and is already used at guard.py:2114, guard_readonly.py and guard_frozen.py. A body that a shell runs stays in view.

Replay result:
- Change 1 alone passes 19 of 27. Both together pass 21.
- The 6 still refused all have other background work open. They run a verdict, a lint, a test, a `merge --role` call or a 300000 ms timeout.
- Change 2 alone clears 5 heredoc calls. The 21:41 UTC one still reads as long, through an xargs line in a script body; change 1 lets it through.

3. Records, same pull request:
   - fg-bash-while-bg: define background work as leaving out a lone `mail wait`, and why.
   - session-messages, "Wakes with no mail": replace the price sentence and the cite of step fg-bash-reason-counts-mail-wait.
   - debt heredoc-written-run-false-alarm: drop only the fg-bash-while-bg form. The other forms stay.

Cost: no process and no file. `extra` adds one timestamp search per transcript line, only on a call that can run long (unmeasured).

Honest price: a message that arrives during a long foreground call is read when that call ends. The harness moves a call to the background at 120 s by default. A call may set up to 600000 ms, so the worst wait is 10 minutes.

Done when the new cases are red on the old commit through bin/red-run and green after (test-practices P2, P3, P11), and the load-brake and tree-switch cases stay green.

Left out on purpose:
- A quoted substitution such as `sed -n "$(grep -n x hooks/test_a.py)"` is misread as a test run (1 of 27). Its fix sits in code shared with the CPU brake and the compile queue. File it as a note.
- `merge --role` and `merge --review-record` stay outside the merge exemption. Adding them would widen what the owner approved.

## red cases

- tests/guard/s43502-fg-bash-while-bg.py, new transcript state in FG_LINES whose only open job is `~/.claude/bin/mail wait`: foreground `pytest ...`, `verdict python3 lint/check_record_slugs.py` and a `git status` with timeout 110000 pass. Red today.
- Same file, still refused: `mail wait` plus a second open command; `mail wait` plus an open agent.
- Same file, still refused: background jobs `mail wait; pytest`, `mail wait && npm test`, `mail wait | sh`, `bash -c "mail wait; pytest"`, `mail wait --also $(pytest)`, `mail read`, `echo mail wait`.
- Same file, with `sleep 600` open: a `python3 - <<'E'` whose body quotes `ci-job` or a test file name, then `git diff --stat`, passes. So does `python3 - <<'E' ... E` followed by a `cat > note.txt <<'E'` whose body has a line starting with `merge`. Red today.
- Controls, still refused with `sleep 600` open: `bash <<'E'` with pytest in the body; a heredoc written to r.sh, then `bash r.sh` or `./r.sh`; a heredoc followed by a real `npm test` (this row already exists).
- Precompaction control: goal_order_line still says nothing while `mail wait` runs, so the default of the shared reader did not move.

## bypass

First try: hide long work in the waiter's own job, `mail wait; pytest` in the background. The whole-command test refuses it: anything beyond one plain `mail wait` counts as background work. Second try: write a test run into a heredoc and run it in the same call. `bash <<E`, `bash r.sh` and `./r.sh` were probed with the proposed reader and stay refused. Known miss: `python3 - <<E` whose code starts pytest through subprocess passes. In the list form that I probed, today's guard does not see it either. Do not close that with a word match: that is the false alarm being removed.

## files

- hooks/guard_stream.py (background_work_running and its comment block above line 1847)
- hooks/guard.py (lines 1849-1850, and the rule header near line 129)
- tests/guard/s43502-fg-bash-while-bg.py
- hooks/mutate_guard.py (one mutant for each change)
- docs/decisions/fg-bash-while-bg.md
- docs/decisions/session-messages.md
- docs/debts/heredoc-written-run-false-alarm.md
- Overlap: no edit to guard_core.py, guard_frozen.py, guard_readonly.py or guard_paths.py. Change 2 calls strip_heredoc_bodies in guard_core.py, which the other session edits: do not change it there, and rerun family fg-bash-while-bg after that branch lands. Item A (waiter) also edits near guard.py:1832, so build A and E in one lane or in turn.

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. Both causes hold. background_work_running (hooks/guard_stream.py:2303) returns bool(jobs) and reads no command. hooks/guard.py:1849 judges `stripped`, which keeps every heredoc body in view once an interpreter is in the call.
- No owner ruling is crossed. His words of 2026-11-16 13:47 CST define the long commands, not what counts as background work. The "price" sentence in decision session-messages carries no owner quote. The recorded mistake is an unread notice from the session's own work, and the waiter is not that work. So there is no owner question.
- Change 2 probed with the worktree's guard code. guard_core.py and guard_stream.py there equal origin/main. Refused before and after: `bash <<E`, `zsh -s <<E`, `cat <<E | bash`, `bash r.sh`, `./r.sh`, `. ./r.sh`, `bash < r.sh`, a copy then run, a changed folder, and a `$D/r.sh` path.
- GAP, a common false alarm stays. `python3 a.py; git commit -F - <<'E'` with a body line that starts with `make` is still refused under the proposed reader. So are `gh pr edit --body-file - <<E` and `mail send --body-file - <<E` beside an interpreter call. The cause: _feeds_data (hooks/guard_core.py) counts only cat, tee and script interpreters as data sinks. The plan tests only the `cat > note.txt` form.
- So the plan may not drop the whole fg-bash-while-bg form from debt heredoc-written-run-false-alarm. Narrow that text to the commit and body-file forms that remain, or fix them.
- BYPASS, one new small miss. `node - <<'E'` with a template literal whose own line is `npm test`, passed to execSync, is refused today and passes under change 2. The plan says only that today's guard misses the python list form. Lines in `python -c` and `node -e` code are still judged through judge_inline_lines (guard.py:1487). Accept the miss, but name it in the record.
- GAP, a file is missing. skills/waiting-page/reference/routing-and-sessions.md:77 says "While it runs, a long command goes to the background too (rule `fg-bash-while-bg`)". Change 1 makes that false. Add the file.
- GAP, a missing green case. The page writer's waiter is `mail wait --also repo/<owner>-<repo>` (decision session-messages; the waiting-page skill). The plan's match allows it, but its cases test only the hostile `--also $(pytest)` form. Add the plain `--also` form as a pass.
- WEAK POINT, the keyword. goal_order_line (hooks/swlshiv_precompaction.py:2203) prints nothing while any background work runs. A cloud session must keep `mail wait` running, so that reminder is silent there nearly always, for the same wrong reason. The planned precompaction control case would pin that defect as wanted.
- Cost, which the plan left unmeasured: scan_jobs on this session's 52 MB transcript took 1.68 s without `extra` and 1.66 s with it, one run each. The added cost is not visible.
- Unknown: the Mac's 27 lines, and the home of step fg-bash-reason-counts-mail-wait. My search of the other branches did not finish. I did not replay the 27 refusals, so 19 of 27 and 21 of 27 are the plan's own counts.

## simpler route

Leave a lone `mail wait` out inside background_work_running for both callers, with no keyword and no precompaction control case. That is one definition of background work instead of two, and it also ends the silent goal reminder in cloud sessions. It gives up an unchanged reminder: a cloud Stop with an open goal PR would then print its line and make its cached REST reads, so item 18 of decision precompact-handoff needs one sentence. If that is out of scope, keep the keyword, drop the control case, and file the silent reminder as a note.
