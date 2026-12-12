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
