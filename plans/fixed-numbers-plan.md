# One home for fixed numbers: brief and plan (Plan opus, 10:41 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first.

The owner's ruling, word for word (10:27 CST Dec 2, 2026), on my answer that the 60 s limit on a guard hook is a number we set in settings.json: "the only fixed nubmers i want anywhere like time/size/etc are for outsiders enforcement on us, for example the amount of tokens a sesison will read in a handoff, the duration a check needs to be to not time out on another platform, etc, i never wanna be the imposer of any of them, and i only want to oblige to the ones that need them and i want them clearly noted in one referenceable area so they can be changed in one spot and others just point to it yanno? (ig glossary?)". Earlier rulings in the same line: decision hang-stop ("no arbitrary time limits, only hangs", 10:49 CST Nov 23), decision ci-job-caps (his Nov 1 and Nov 10 stopgap caps), his 13:41 Dec 1 "i also didn't know we're adding time limits since i thought the hang test solves these?", his 09:17 Dec 2 "why are there still arbitrary time limits like this", and on a 50 s hook budget "why would this exist given all ive been asking you to on the held lane / load management side that id want a static 50s budget here".

Task:
1. Census. Find every fixed number of time or size that the repo enforces: hook timeouts in settings.json; READY_HOOK_BUDGET and the like in hooks/guard_merge.py; LINT_SECONDS, STALE_DAYS, job caps and any *_SECONDS, *_MINUTES, *_BYTES, *_LINES, *_TOKENS, MAX_*, *_CAP, timeout= constants in merge/merge.py, bin/ci-job, hooks/*.py, lint/*.py, .github/workflows/*.yml (timeout-minutes), .github/stamp.json; the handoff's 10000 token limit; report caps in lines; the 80,000-character judge limit; review round counts are NOT in scope (not time or size). For each: file:symbol, value, and who imposes it: OUTSIDER (name the outsider and the evidence: the Claude app's hook kill, GitHub's 6 h job limit, a model's context size, a platform's file limit) or OURS (we chose it). Count each class. Where the evidence for OUTSIDER is missing, say UNKNOWN.
2. Design the one referenceable place. Weigh: (a) GLOSSARY.md (he floated it; is a glossary of terms the right home for values a program reads?); (b) one data file that code reads (extend .github/stamp.json, which already holds merge settings, or a new limits file) plus a generated section in a doc for people; (c) a decision record that lists them with code constants pointing at it by id. The owner wants: changed in one spot, others point to it. Rule building-allow-list-is-the-constant says a list must point at the constant the code emits, never a copy; rule building-one-home-per-capability; rule verification-checked-reader-for-numbers. Pick one and say why the others lose. settings.json hook timeouts are read by the app, not by our code: say how they stay in step (a check that compares, not a copy by hand).
3. For each OURS number: what replaces it under hang-stop (a hang detector, a load reading, nothing) and which are safe to delete now against which need a build first. Order them by how often they bite (use docs/debts, docs/notes and the decisions for incidents; say unmeasured where there is no measure).
4. The check that keeps it true: a lint that fails on a new time or size literal in guarded files that is not read from the one place (false-alarm risk: test fixtures, sleep intervals, retry backoff; say how the scanner tells them apart; rule building-scanner-respects-strings).

Report at most 45 lines: the census as a table with counts, the pick, the delete order, the check with its red test, risks, and open questions for the owner as options with a recommendation.

## Plan, word for word

**Done** (read-only, origin/main `ec852c72db`). The guard's 60 s is ours, and about 30 inner budgets exist only to fit under hook timeouts we wrote ourselves. Counts are by name pattern, so approximate.

| Family | Where | Sites | Imposer |
|---|---|---|---|
| Hook timeouts | `settings.json`, 10 to 3600 s; guard 60 at line 288 | 39 | OURS. The app's default when the key is absent: UNKNOWN, no record cites it |
| Budgets under those | `guard_merge.py` READY_HOOK_BUDGET 50, READY_PAGE_TIMEOUT 40, MERGE_READ_TIMEOUT 25; `report_guard.py` REVIEW_CHECK_BUDGET 70; `agent_end_reap.py` HOOK_BUDGET 45; `session_end_sweep.py` ceiling 55 | about 30 | OURS, derived from ours |
| CI caps | `timeout-minutes`: `checks.yml` 57, four other workflows 5 | 62 | OURS. GitHub's 6 h job limit is cited nowhere |
| Hang window | `VERDICT_HANG_SECONDS` 600 x5 in `checks.yml`; `_nowindow.py` HANG_SECONDS_DEFAULT | 6 | OURS, measured (2 x 291 s) |
| Merge config | `.github/stamp.json` deadlineMinutes 80; range 1 to 360 at `merge.py:3149` | 1 | OURS. The 360: UNKNOWN |
| Other named time constants | `merge.py` LINT_SECONDS 3600, STALE_DAYS 14, LOCK_TTL_SECONDS 1200; model timeouts 20 to 300; janitor idle ages | about 140 | OURS |
| Named size and count constants | `reread_check.py` HANDOFF_MAX_TOKENS 10000; `question_form.py` CANDIDATES_CAP 80000; report cap 25 lines | about 140 | OURS, except the rows below |
| Inline `timeout=<number>` | non-test code; `janitor/sweep.py` holds 19 | 64 | OURS |
| Outsider, with source | `hooks/ci_wait_cap.json` 3600 s prompt cache (URL, read Nov 14); `precompact_handoff.py` 20,000 / 13,000 / 500,000 / 0.2 (Claude Code 2.1.316, `cc_compaction_baseline.json`) | 5 | OUTSIDER |
| Outsider by comment only | Read tool 25,000 tokens and 2000 lines; Bash 600 s (540 under it); Windows command line 32,767 (20,000 under it); ArtifactData "about 1 MB"; prompt-hook 30 s; git reflog 90 days; transcript cleanup 30 days; CLAUDE.md 200 lines | 9 | UNKNOWN: no source, no date |

- **Totals:** about 480 sites: OURS about 465, OUTSIDER 5, UNKNOWN 11. Tests hold 428 more `timeout=` literals, left to `lint/find_time_pinned.py`.
- **Handoff 10,000 tokens:** it is ours. The nearest outsider number is the Read tool's 25,000, and no record derives one from the other.
- **80,000-character judge limit:** it is ours. It exists to fit `call_judge.py`'s 60 s, which is also ours.
- **Earlier census:** note `fixed-limits-census-count` (Nov 12) found 63 by another unit. The owner's Nov 10 14:09 ruling already says a limit that must stay comes from measured green runs, "never a number stored in code".

**The pick: (b), a new `hooks/limits.json` with one reader, `hooks/limits.py`.**
- **Shape:** the same as `ci_wait_cap.json` and `ci_wait_cap.py`. Each row has id, value, unit, outsider, source, read date. A missing row raises; there is no silent default.
- **Install:** it is listed in `hooks/guard-set.txt`, so it installs beside its readers. `ci_wait_cap.json` folds into it.
- **For people:** a generated table in `docs/limits.md`, failed on drift like `docs/catalog.md`. GLOSSARY.md gets one row, "outsider limit", whose home is the file.
- **(a) GLOSSARY.md loses:** no program reads it, and `check_glossary.py` checks terms and homes, so a value there is a hand copy.
- **`.github/stamp.json` loses:** it is per-repo merge config read from the repo under merge. Hooks run from `~/.claude` in every repo, so each child repo would hold a copy.
- **(c) a decision record loses:** code cannot read prose, so every constant would be a copy with an id beside it.
- **`settings.json` and workflow YAML:** the app and GitHub read them, so they cannot point. The lint compares each remaining `timeout` to its row, as `lint/test_settings_matcher.py:679` already does for the judge hook. Most rows go away instead.

**Delete order, by how often each bites:**
1. **CI step and job caps** (8 notes; 4 jobs cut at a 30-minute step cap in 50 runs; the beat suite at 300 s). Replacement: the hang stop on every step.
   - Safe now: the 7 step-level caps inside a capped job.
   - Needs a build: the other 55. Only 5 steps are wrapped, mutation steps are excluded, and note `hang-stop-poll-loop` is open.
2. **Local lint bounds** (`merge.py` LINT_SECONDS, `check_debt_retire.py` 1800, `check_python_floor.py` 900, mutate 3600; PRs 2268, 2164, 2276, 2551, 3270). `bin/ci-job` already gives each step the hang stop, so these go once mutate steps have one.
3. **Hook timeouts and their inner budgets** (10 notes; the Dec 1 and Dec 2 rulings). Replacement: a hang-stopped child run in `hooks/_nowindow.py:run`, with a hung read refused as unknown. Needs that build, and a read of the app's default first.
4. **Model-call timeouts and the 80,000 cap** (4 notes; a 475,000-character call timed out). Replacement: a stream-silence stop. Needs a build.
5. **Ages** (STALE_DAYS, lock TTL, janitor idle): 1 or 2 notes, unmeasured. Replacement: holder liveness.
6. **Display cuts and line caps:** unmeasured.

**The check: `lint/check_fixed_limits.py`.**
- **Reads:** Python through `ast`, YAML through `lint/workflow_steps.py`, JSON through `json`. Strings and comments are never code.
- **Fails:** a line the change adds, in a guarded file, that binds a number to a time or size name or passes one as `timeout=`, unless the value comes from `limits.limit("<id>")`.
- **Passes:** test files; a sleep inside a loop that has a condition (the wait-cap test in `find_time_pinned.py`); a same-line `# fixed-limit-ok: <reason>`, which is counted.
- **Red test:** a fixture adds `PAGE_TIMEOUT = 40` to `hooks/guard_merge.py` and the check fails. Two more red cases: a `settings.json` timeout that differs from its row, and an outsider row with no source or date.
- **Green twins:** the same text in a string, in a comment, in `time.sleep(0.25)` in a polled loop, and in a test file.

**Risks:**
- A guard past its timeout lets the call through today, and with no timeout a hung guard freezes every tool call.
- A network read shows no CPU and no output, so a slow `gh` call looks the same as a hung one.
- Shell files (`session_start.sh` AGENT_WORKTREE_LIMIT) are a blind spot.
- The guard would read one more small file on each tool call; the cost is unmeasured.

**Input Needed** (recommendation first):
1. **The hang window, 600 s, is itself ours.** (a) Keep it as the one named exception in the file, marked measured. (b) Compute it from green runs each time, per the Nov 10 ruling. Recommend (a) now and (b) as a step.
2. **Ages that classify** (stale after 14 days, idle 2 h) **cut no run.** (a) Out of scope, listed in the file as owner-picked. (b) In scope. Recommend (a).
3. **Hook timeouts once the hang-stopped read exists.** (a) Delete the key and take the app's default. (b) Keep a row. Recommend (a), after the default is read from the app's docs.
4. **The handoff's 10,000 tokens.** (a) Derive it from the Read tool's 25,000, with a source row. (b) Drop it. Recommend (a).

**Next:** build `limits.json`, its reader and the lint first, then delete in the order above.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\settings.json
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\ci_wait_cap.py
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\find_time_pinned.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\_nowindow.py
