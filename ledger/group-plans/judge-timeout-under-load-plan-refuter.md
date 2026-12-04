# Refuter verdict on the judge-timeout plan (returned 18:36 CST, word for word)

**Verdict: revise.** Act 1 holds and should be built first. Act 2 rests on a premise that fails, and Q2 has a cheaper route.

**Extra parts in the input:** none. The input file holds the brief and the plan, each word for word. The plan's opening "Verdict: PARTIAL" paragraph is part of the plan.

**Premises** (read on main 7d220b957d; the plan read a5b24887b7)
- P1 holds. Hook 7 is the feedback guard (`feedback_guard.py`) with a 60 s limit (`settings.json:188-189`).
- P2 holds. Every ruling and task item, open or closed, goes through `Homes.problem`, then `_judge`, then `value_resolves` (`hooks/feedback_guard.py:1122-1124`, `:570`). Each call starts `_list_refs` and then one cat-file over every ref, with no memo (`hooks/ruling_home.py:374-428`).
- P3 holds, and my own read backs it up.
  - There are 3,745 refs now.
  - One cat-file over all refs took 3.5 s just now, while `git --version` took 0.18 s. So the per-ref lookups cost the time, not only the process starts.
  - The coordinator inbox has 21 `[ruling]` items, so 21 × about 3.5 s is past 60 s even with no load.
  - The 21 items name 12 unique homes, all under `docs/decisions`, and all 12 are blobs on `origin/main`. So Act 1's fast path covers this inbox in full.
- P4, P5 and P6 hold as the plan states them. The vetter call is at `lint/report_guard.py:3816`. A timeout leads to `cannot_run`, which gives the Unvetted refusal. `hooks/limits.json` has no row for any judge limit.
- P8 fails. The plan says today's counts refute note `fail-open-three-paths` (the note that calls a silent harness kill at 35 s or 70 s rare and harmless). They do not.
  - The 155 kills are feedback-guard kills during git reads.
  - The 3 and 4 Unvetted texts come from the internal 60 s timeout. That path already blocks.
  - No count of a silent app kill on the vetter or the call judge exists. The 140 s worst case is arithmetic, not an observed event.
  - The note also names `question_form`'s readline, which has no timeout, and Act 2 does not touch it.
  - So Act 2 fixes a case that happens at an unmeasured rate. That breaks the brief's ruling "measure before naming a cause".

**Simpler route**
- In place of Q2: `invoke_model` already gets `duration_ms` and `duration_api_ms` in the reply envelope and drops them (`hooks/decision_watch.py` around `:731`). Keep them on the line it already writes. The judges' own calls under real load then split start-up time from API time, at no spend and with no owner question.
  - It gives up the timed-out calls, which return no envelope. Q2's 5 extra calls would not capture those either.
- For Act 2: wait until a count shows silent kills, or until Q1 is answered. If Q1 (b) moves the judge hooks to 600 s, `min(60, kill − elapsed − tail)` is always 60, and the work is dead code.

**Gaps**
1. Act 1's fast refs are `refs/heads/main` and `refs/remotes/origin/main` only. Step files live on the record branch (`STEP_REF = "refs/remotes/origin/roadmap"`, `hooks/override.py:204`). So every `step:<slug>` task home and closed-note home misses the fast path and takes the slow all-refs path, about 3.5 s each.
   - Fix: add `STEP_REF` to the fast refs for step paths.
   - Test: add one control case, a step-homed item resolving with no all-refs batch.
   - This costs nothing today: the current inbox has no `[task]` item, and the one `step:` mention is not one.
2. Act 2's "measured tail" row has no measure behind it. Under decision `outsider-fixed-numbers` (each fixed number needs a source), a row of ours needs `owner_picked`, or `outside-measured` with `n = N` and a date. The hook kill it subtracts from (80 s or 70 s) is an unsourced number of ours too. Act 2 must also read the kill from `settings.json`, never copy it into code (rule `building-allow-list-is-the-constant`).
3. Q1 leaves out its governing ruling. `docs/decisions/outsider-fixed-numbers.md:111` parks hook timeouts other than the guard's on decision `hang-stop`, ruling R2: "no arbitrary time limits, only hangs" (owner, 2026-11-23 10:49 CST). Ruling 58b (the guard's 600 s) is the precedent. Q1 should cite both. As written, it reads as a fresh departure. R2 already leans toward (b), though the consultant's gloss scoped it to CI and lint, so it is not a settled answer.
4. Nothing extra in Act 1. The per-process memo alone cuts this inbox from 21 lookups to 12. The main-first check then cuts each lookup from 3,745 refs to 2. Batching the starts matters under load, since `git --version` took 3.47 s at 13:20.

**Revised acts:** Act 1 with the `STEP_REF` fix. Keep the envelope's two time fields in place of Q2's spend. Q1 cites `hang-stop` R2 and 58b. Act 2 waits for a count of silent kills, or for the answer to Q1.

Files:
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ruling_home.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\feedback_guard.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\override.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\decision_watch.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\report_guard.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\outsider-fixed-numbers.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\hang-stop.md`
