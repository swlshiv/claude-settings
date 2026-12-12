# Judge timeouts under load: brief and plan (Plan opus, Dec 3, 2026)

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\judge-timeout-under-load-brief.md

## Plan, word for word

Verdict: PARTIAL. The biggest cost is not a model judge. Stop hook 7 is the feedback guard, which has a 60 s limit. It runs out of time on per-item git reads across all 3,744 branch refs. Fix that first. It changes no verdict, so it needs no question to you. I planned two slices: the hook 7 fix, then fitting the past-ruling call under its hook's limit. Two slices are proposed and wait on Q1 and Q2 below. Nothing to stop: my three background reads finished.

**Premises** (main a5b24887b7)
- P1 [notes] Hook 7 is `feedback_guard.py`. **Holds**: it is the 7th Stop entry, 60 s (`settings.json:188-189`).
- P2 [notes] Its time goes on a model call, git reads or an inbox scan. **Git reads**: every Stop checks every ruling and task item (`feedback_guard.py:1122-1128`). Each check runs `value_resolves`, which is one for-each-ref plus one cat-file over every ref (`ruling_home.py:374-428`), with no memo between items. The model call only happens when there are new items (`:1459-1463`).
- P3 [measured 18:2x today, n=1] One cat-file over 3,744 refs took 2.96 s, and the for-each-ref took 0.26 s. The coordinator inbox (fcd74fd0) has 21 ruling items, so about 68 s per Stop, past the 60 s kill. With no load: unmeasured.
- P4 [notes] The vetter is in `question_form.py`. **Fails**: the call is at `lint/report_guard.py:3817` (Sonnet, 60 s, `call_judge.py:153`). question_form only builds the candidates.
- P5 [notes] "The question went out unvetted." **Fails in part**: a 60 s timeout gives a Stop block with the Unvetted remedy (`report_guard.py:3786-3791,3820`). Only a kill by the app passes silently.
- P6 [notes] "limits.json holds the fixed numbers now." **Fails**: none of 120/60/45/40/30/25/20/8 has a row. They are guesses under decision `outsider-fixed-numbers`.
- P7 [read] The CPU queue (PR 4192) is on main. **Unknown**: nothing on main says `cpu-queue`. The compile queue costs up to 13+2R git starts per run, and its Windows queue is off (`docs/decisions/lease.md:15`).
- P8 [read] A stale debt: note `fail-open-three-paths` (`docs/debts/notes.md:1037`) says "a harness kill at 35 s or 70 s passes silently… rare and harmless" (Until 2026-11-25). Today's counts refute it. Per the stale-decision protocol: it guards against silent passes, and nothing guards that now. Act 2 is the fix.

**1–2. Each judge, what a timeout does, how often** (timeouts: internal limit / hook kill)
- Feedback guard (Stop, 45/60): the app kills it while it does git reads. Each Stop waits 61 s, and its inbox blocks never fire. 155 kills in 6 h, about 2.6 h of waiting (coordinator count).
- Reply judge (Stop, async, 20/25): fails open (`reply_judge.py:464`). 16 times in 6 h. No one waits, but the verdict is lost.
- 10 s and 20 s hooks: 10+4+2+3 kills, hooks not confirmed. `ruling_home` (20 s) also calls `value_resolves` (`ruling_home.py:454`), so Act 1 probably helps it.
- Past-ruling vetter (Stop, 60/80): Unvetted block, then the rewrite calls the judge again (`:3908-3914`). The worst case is the review check (70 s, `:3421`) + git (10 s) + 60 s = 140 s against an 80 s kill, which is a silent pass. 3 Unvetted timeout texts on this PC today, 4 on the Mac.
- Call judge (PreToolUse, 60/70): a timed-out question gets an Unvetted refusal. A timed-out spawn check fails open (`call_judge.py:500-504`). Git 10 s + 60 s ≥ 70, so the app can kill it first. Count: unmeasured.
- Prose judge (40/45), sendmessage (25+30/50), feedback repeat check: each fails open. The repeat check still marks its items as judged, so they are never re-checked (`feedback_guard.py:1457`). The plain override ask (20/30) grants nothing on a timeout, and the plain model ask ends a held model. Counts: unmeasured. Fail-open lines go only to stderr, and guard.log has no timeout rule.

**3. Options, ranked by the counts**
1. **Build first: batch the home reads (Act 1).** Add one function in `ruling_home.py` that resolves all of a Stop's homes. It makes one cat-file against `refs/heads/main` and `refs/remotes/origin/main`, then one for-each-ref plus one all-refs cat-file for the misses only. `value_resolves` keeps its API and reads a per-process memo. Verdicts stay the same, because both refs are in the list it already searches. Git starts per Stop go from 2×items to at most 3. Risk: a repo whose default branch is not main takes the slow path, which is still correct. Proof: hook 7 kills per hour in the coordinator transcript go from about 26 to 0 at the same load, plus the cost tests below.
2. **Fit each judge under its own kill (Act 2).** The past-ruling and call-judge timeouts become `min(60, kill − elapsed − measured tail)`. A long review check then gives an Unvetted refusal instead of a silent pass. This makes no wait longer and reads no load, so it sits beside the Mac lane's brake without overlap.
3. **Move the judge kills to the app's 600 s** (the existing `command-hook-timeout` row), the way ruling 58b did for the guard. Start with the reply judge, which is async, so no one waits. Needs Q1.
4. **Lower effort or use a cheaper model** for the reply judge (xhigh by default, `decision_watch.py:676`) or the vetter. Quality impact unmeasured. Measure first (Q2).
- Rejected:
  - A retry: it was built and archived (`archive/judge-timeout-retries-once`, Nov 7) and replaced by PR 2352 (60 s). It also doubles the starts under load.
  - The compile queue: see P7.
  - `--bare`: it reads no OAuth, and the judges use `CLAUDE_CODE_OAUTH_TOKEN`.
  - Deferring the vetter: that loses its block.
- Cause of the model timeouts (start-up time against API time): unmeasured. `invoke_model` drops the envelope's `duration_ms` and `duration_api_ms` (`decision_watch.py:731-736`).

**4. Red-first tests and files.** Follow `test-practices` P2 (red run through `bin/red-run` on main), P3 (red for the named cause), P5 (count starts, no wall clock) and P9 (keep `case_batch_check_single_process_call`, which tests `_resolve_value` directly).
- Act 1, `hooks/test_ruling_home.py`:
  - `case_value_on_main_skips_the_all_refs_batch`: no for-each-ref, and one cat-file with 2 or fewer input lines. Red on main.
  - Controls, green on both: `case_value_only_on_side_branch_still_resolves`, `case_missing_value_still_false`.
- Act 1, `hooks/test_feedback_inbox.py` CostTests (`:5939`): `test_a_stop_with_many_ruling_homes_starts_git_a_fixed_number_of_times`. 30 items homed on main, 3 or fewer git starts beyond the root read. Red on main (about 60). It uses the existing `git_counter` and `stop` helpers.
- Act 1 files: `hooks/ruling_home.py` (`:374-428`); `hooks/feedback_guard.py` (`Homes` `:459-590`, prefetch once per Stop); the cost line in decision `owner-feedback-inbox`; `docs/map/hooks.md` if it states that cost. `guard_handoff.py:347` gains with no edit.
- Act 2, `lint/test_report_guard.py`: `test_the_past_ruling_call_gets_only_the_time_left_under_the_stop_kill` (stubbed clock, review check took 70 s). Red on main (60).
- Act 2, `hooks/test_call_judge.py`: the same test for the question call. Re-point `:1643`.
- Act 2 files: `lint/report_guard.py` (`:3816-3818`), `hooks/call_judge.py` (`:80-81,153,498`), one tail row in `hooks/limits.json`.

**5. Questions for you**
- **Q1. Should the judge hooks get the app's 600 s limit?** Your rule allows only outside numbers, and 20 to 80 s are ours. Departs from: `settings.json:179` (25 s, async) and `:143`/`:344`. (a) Reply judge only, since no one waits. (b) All judge hooks; a slow call can then hold a Stop for minutes. (c) Keep today's limits. Recommend (a), then (b) after Act 2. Meanwhile Acts 1 and 2 go ahead.
- **Q2. Can I spend about 5 Sonnet calls (cents) under today's load to split start-up time from API time?** (a) Yes. (b) No: plan from Act 1's result. Recommend (a). Meanwhile nothing waits on this.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ruling_home.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\feedback_guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\report_guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\call_judge.py`

## The brief file the prompt named, word for word

# Brief: the model judges in hooks time out under load (plan only, read only)

Task: plan the smallest change that stops the hooks' model judges (the `claude -p` subprocess calls) from timing out when the machine is loaded, or makes a timeout harmless. Read only; write no file.

The owner's words (18:03 CST Dec 3, 2026, in another repo's chat): "what's the status on these timeouts being resolved even my mac is seeing them time out under decent load". Earlier (14:12 CST Dec 3): "when our judges are timing out as they are now that can be a fucking headache, but not a reason to not use them its just being victim of a symtpom". So: keep the judges; fix the timeouts.

Evidence:
- Mac, Dec 3: the past-ruling vetter (hooks/question_form.py) printed "model subprocess timed out" at the Stop hook four times (about 17:34, 17:42, 17:51, 18:02 CST). Each time an owner question went out unvetted. Load average 59.6 on 15 CPUs at 17:47, 29% of memory free.
- Windows PC, Dec 3: 16.8 of 24 cores busy at 14:08; hooks and page reads time out; `git --version` took 3.47 s at 13:20.
- Limits as read Dec 1: guard.py kill 600 s (settings.json), call_judge 70, prose_judge 45, report_guard 80, feedback_guard 60 (hooks/limits.json holds the fixed numbers now).

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (main; read with `git fetch -q origin main` and `MSYS_NO_PATHCONV=1 git show origin/main:<path>` if the checkout is behind). Read first: docs/map/ for the hooks; hooks/question_form.py; the shared judge caller (search for `claude -p`, `call_judge`, "model subprocess timed out"); hooks/limits.json; settings.json hook entries and their timeouts; docs/decisions/guard-hooks-fail-closed.md; docs/decisions/outsider-fixed-numbers.md; the CPU queue the machine lane built (PR 4192 and its decision; search "compile queue", "cpu queue").

Governing rulings:
- A fixed number that is ours needs a source; the owner ruled against guessed limits (decision outsider-fixed-numbers).
- Measure before naming a cause. State what is unmeasured.
- Tracking or timers we build must cost less than they save; his 14:20 CST Dec 3 words call the "no new long-lived process" sentence "relatively stale", and a warm hook process is planned but not ruled.
- A guard stops Claude's mistakes; a judge that times out must say UNKNOWN, never pass as clear (rule verification-report-unknown-reads).
- The Mac lane is building a shared load brake with a CPU read (4 per CPU); do not plan that again, but say how this plan sits beside it.

Answer in the plan:
1. Where each judge call is made, its timeout, and what happens on timeout today (fails open, fails closed, or blocks), per hook.
2. What a timeout costs today, per hook, and how often it hit (from guard.log or the hooks' own logs if a count exists; else "unmeasured" and the one command that would measure it).
3. Options, cheapest first, each with its risk: for example a longer limit only while load is high, one retry, running judges one at a time through an existing queue, skipping duplicate judge calls in one Stop, a cheaper model for the vetter, or deferring a judge to the next turn. Name the one you would build first and the measure that proves it worked.
4. The tests that go red first, and the files a builder would touch.
5. Questions that need the owner, in his question form, only where the work departs from what main does.

Report: 60 lines or fewer, big rocks only.
Prior work: `warm-hook-process-plan.md`, `process-starts-windows-plan.md`, `hook-if-filters-plan.md`, `head-read-time-blind-plan.md`, `hook-output-cap-plan.md` in this folder (ledger/group-plans); read their summaries first.
