# Question 60 caveats, measured (audit) (returned 22:29 CST, word for word)

**Summary:** the number asked for in 1 is not logged. For 2, a generator change inside one pass-to-mark gap is 0.6% to 2.2% at 10 minutes (an upper bound). For 3, the live read has several waits outside the shared deadline, and no sweep timing is recorded. These point to 60a+ over 60c. All reads came from origin/main at 8235b24f9b, plus guard.log and the local transcripts. Nothing was edited.

**1. Ready marks with no readable transcript, Dec 1 and 2: not logged.**
- `guard.log` has only deny, noted, override, outcome and crash rows. An allowed mark writes nothing. Its rows give no cause text for "page read unknown", and none mention a transcript.
- The hook takes the path from the payload's `transcript_path`: `guard.py:4008` for the Bash form, `:3730` and `:3873` for MCP. It treats the transcript as unreadable and passes the mark in these cases:
  - Missing or empty field, no `where`, or not a merge-tool repo: `guard_merge.py:2825`.
  - `_ready_pass_shas` returns None because `read_transcript` raised, for example a missing file or invalid UTF-8: `:2777-2779`, then `:2835`.
- There is no size or time stop on the main transcript read (`lint/_transcript.py:26-39`, whole file). Only the agent-file scan is bounded (last 4 MB each, budget check `:2791`).
- An agent's call does carry the main session's path. This was measured on macOS on Oct 26 (`docs/decisions/a-kill-by-pid-needs-an-owned-pid.md:33`). A foreground agent's own pass sits in its own file, so that mark is refused as "no pass". It is not a no-transcript case. Windows and cloud are unmeasured.
- Recorded instances: 0 confirmed. One suspected, Nov 21 (`ready-mcp-mark-guard.md`, incident paragraph: "a transcript read gap is the suspect"). It is outside your window.
- I scanned the 1,635 transcript files on this machine touched since Dec 1: 0 contain invalid UTF-8.
- Candidate `gh pr ready` calls in tool_use blocks: Dec 1 about 124 (10 by agents), Dec 2 about 89 (UTC dates). This is an upper bound, because it includes commands that only quote the text. It says nothing about the hook's input.
- 60a+ against 60c: the no-transcript rate is unmeasurable today. Counting it needs a new noted row on that path, which is rare, so the row costs almost nothing.

**2. Generator change inside one pass-to-mark gap.**
- The page builder is `lint/hook_catalog.py --records-only` (`merge.py:314`, `run_records :2649`).
- Its imports are `lint/check_skill_model_rows.py`, `lint/ruled_store.py`, `lint/layout.py`, `lint/layout.json`, `hooks/limits.py` and `hooks/limits.json`. The plan and refuter name only the first file.
- No clock reads: the only date is a fixed constant (`ruled_store.py:83`). The page is therefore a function of the tree plus the installed generator.
- `git log origin/main --since=2026-11-01`, a 32-day window, all 7 files:
  - 104 commits on 21 days.
  - `hook_catalog.py` alone: 29 commits on 9 days.
  - How many of these change page output, and how soon the install picks them up: unmeasured.
- Arithmetic: rate = 104 / (32 × 1440 min) = 0.00226 per minute.
  - 10-minute gap: 2.2% for all 7 files, 0.6% for `hook_catalog.py` alone.
  - 60-minute gap: 12.7% and 3.7%.
  - Commits cluster (15 on Nov 15, 14 on Nov 29), so a random gap is somewhat less likely to hit one.
- The pass-to-mark gap itself is unmeasured.
- 60a+ against 60c: the loss is a stale page that the confirm heals. This is a small, bounded chance.

**3. What can still hang or run long on the live-read path under 60a+.** All of it runs outside `shared_deadline`.
- `add_worktree` runs `sweep_dead_trees`, which runs `sweep_dead_folders` (`merge.py:3441-3456`, `:3465`, `:3482`).
  - For each dead-pid folder it calls `held_by_live_process`, which calls `sweep.processes_in` (`janitor/sweep.py:2845`). On Windows that is ctypes per pid with no timeout.
  - It then runs `shutil.rmtree` with no timeout.
- `ancestor()` calls `git_reads.branch_is_announced`... correction: `git_reads.branch_is_ancestor`, which has its own `timeout=10` (`git_reads.py:30`).
- The merge-tool load (`guard_merge.py:549`) and the transcript read (`:2777`) sit before the budget clock. The clock starts at the first `ready_budget_left()` call (`:484-488`).
- The cleanup has its own fixed 10 s deadline (`merge.py:6320`) on top of the 50 s budget.
- Network retries and pauses are off inside the deadline (`Host.gh`, `merge.py:1349` ponytail note). So no rate-limit wait of up to 900 s can occur here.
- Records of a long sweep: none. `guard.log` has no timings. The side-session notes name `sweep_dead_folders` only in test and plan lines (`findings-filing-list.md:24`, `win-process-cwd-plan.md:40`).
- Measured now on this machine:
  - Listing TEMP (24,435 entries) took 0.06 s.
  - 0 folders match `RUN_FOLDER`, so no process-table read is made.
  - One `processes_in` call took 0.30 s (577 pids, 265 unreadable).
  - The cost grows with the number of dead folders. The rmtree time of a large dead folder is unmeasured.
- Under 60c, these marks pass that today are refused (`guard_merge.py:551`, `:555`, `:562`, `:563`):
  - Stale: `merge.py:6318`, default base only.
  - Merge tool not loadable.
  - Budget spent.
  - Read timeout.
  - Any Stop: failed fetch (`merge.py:3299`), unreadable ancestry (`:6315`), no gh, malformed JSON.
- What catches them later is the confirm's heal (`merge.py:5757-5765`, `heals_stale_page :6350`).
  - It works only on the default base with a green proven head.
  - With no green proof it refuses. The session must return the PR to draft, rerun the draft step and mark ready again.
- 60a+ against 60c: the hang tail on the fallback path is a bounded annoyance, and the kill lets the call through. 60c removes it. 60c also drops the only check on that path, since the mark rule already passes at `:2825`.

**Caveats neither the plan nor the refuter names**
- On the no-transcript path, 60c lets through a mark that has no pass check, no page check and no head read.
- The transcript read is unbounded and outside the 50 s clock. Route C moves it before the page read. The largest local file is 193 MB, parsed in 1.6 s warm. Cold time and memory are unmeasured.
- 8 of the 13 "page read unknown" denies came from one session (fcd74fd0), between 13:12 and 14:20 on Dec 1 (the session where the plan found a ~20 min Hook catalog ready check under load). The log does not separate the 39 s timeouts from other causes.
- The stale case is only one of three states. The live read refuses only "stale". "Skip" already passes today.

Files:
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\_transcript.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\janitor\sweep.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\git_reads.py`
- `C:\Users\ShivamSemwal\.claude\guard.log`
