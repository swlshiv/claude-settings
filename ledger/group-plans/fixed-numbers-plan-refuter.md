# Fixed-numbers plan: refuter verdict (opus, 10:49 CST Dec 2, 2026): HOLDS WITH CHANGES

The brief and plan are in fixed-numbers-plan.md.

Premises that fail:
- "GitHub's 6 h job limit is cited nowhere" and "The 360: UNKNOWN": merge/merge.py:3148 (_merge_config) says `# 360: GitHub's longest job run`. It is an outsider limit backed only by a comment.
- "Four other workflows 5": .github/workflows/lane-touched-tests.yml:119 has a 60 min job cap (decision ci-job-caps); checks.yml holds 59 timeout-minutes lines, not 57.
- "Prompt-hook 30 s: no source, no date": docs/plans/builtin-hook-survey.md:59 gives 30 s for prompt hooks and 60 s for agent hooks, with the hooks docs URL, read 2026-11-07. Only the default for command hooks is unknown.
- The handoff's 10,000 tokens: docs/decisions/precompact-handoff.md:83 shows the owner chose it (19:07 CST Nov 23), its first figure was 25,000, its basis a measured rewrite cost. Input Needed 4 needs a third option: keep it, marked owner-picked.
- "Safe now: the 7 step caps" departs from a recorded decision without saying so: docs/decisions/hang-stop.md:22 says these caps "stay in force", line 25 says a step's cap stays until the hang stop covers that step. Use the stale-decision protocol or ask the owner first.

Premises that hold: settings.json has 39 hook timeouts (the guard's 60 at line 288); the guard_merge.py, reread_check.py, question_form.py and _nowindow.py constants; ci_wait_cap.json's shape; guard-set.txt is the install list; test_settings_matcher.py:679 compares the hook timeout; hook_catalog.py --check guards docs/catalog.md.

Unknown: the plan's risk "a guard past its timeout lets the call through": no record shows it.

Changes:
- Do not build lint/check_fixed_limits.py: extend lint/find_time_pinned.py (it reads code through ast, has --check --base, sorts wait-cap loops from bare sleeps; it scans only test files today).
- Do not build docs/limits.md: make it a section lint/hook_catalog.py writes into docs/catalog.md.
- hooks/limits.json rows: add an act that refuses a row with no outsider, source and date, or limits.limit("<id>") becomes the easy way past the lint for our own numbers. Red case for an OURS row; the 600 s hang window is the one owner-named exception.
- hooks/limits.py raises on a missing row and hooks/guard.py fails open on a crash (lines 3673, 4129): a lost row would let calls through silently. Add the risk and a test that the guard readers fail closed.
- Job caps kept as a net: the owner's Nov 10 14:09 ruling (docs/concepts/ci.md:92) says a total-time limit that must stay "comes from measured green runs each time, never a number stored in code". Rows in limits.json go against that: an open question.
- .github/stamp.json deadlineMinutes 80: merge.py:3151 already raises it to the largest job cap plus 5 (clamped at 360); the stored 80 is a copy, safe to delete now.
- Gap: no home for shell constants (hooks/session_start.sh:622 AGENT_WORKTREE_LIMIT).
