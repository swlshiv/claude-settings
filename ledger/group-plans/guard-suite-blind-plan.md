# TASK BRIEF (word for word)

Task: an independent (blind) review of the guard test suite of repo /Users/shivinate/Developer/claude-settings, and a plan to make it better in every aspect: speed, real quality of its checks, and use of its items. Read-only. No session tools. No edits. Read origin/main (`git show origin/main:<path>`, `git grep ... origin/main`); do not switch the shared checkout's branch. Never run hooks/test_guard.py whole and never merge/test_merge.py; you may run ONE or TWO small families through `verdict` (`GUARD_FAMILY=<name> python3 hooks/test_guard.py`) and time them.

Owner's words (22:48 CST Nov 24 2026): the guard test suite is "extremely important to have audited"; after the audit, send it "to a blind opus agent to review, a refuter, and then land all the fixes that improve it in every aspect, speed, actual quality of checks, utiliziation of items, etc." You are that blind reviewer: you see the audit, not anyone's evaluation of it.

Subject: hooks/test_guard.py (the runner, about 953 lines), tests/guard/ (133 section files, about 58,000 lines, about 10,586 cases and 1,356 log checks in 85 families), lint/_guard_sections.py (the loader), hooks/mutate_guard.py and hooks/mutate_shared.py (mutants), the guard job steps and shards in .github/workflows/checks.yml, and how lane lint and the merge tool pick guard runs (bin/ci-job, merge/lane_lint or `merge.lintSuites`, .github/scripts/ci-scope.sh).
The audit to check, not to trust: /private/tmp/claude-501/-Users-shivinate--claude-spares-spare-LYASml/681fd89d-2bc4-49fb-93a9-b88225cd2354/scratchpad/suite-audits/guard-suite.md. Verify its three most important claims against the code before you lean on them, and say which you could not verify.

The repo's rules that bind the plan (root CLAUDE.md): trust a guard only once it goes red on the defect it guards; a check that goes red when nothing is wrong is spent; one home per capability; measuring must cost less than what it measures and runs on demand, never on every tool call; build a check only against a mistake Claude has made or is likely to make; a test is a claim, never weakened to reach green; tests first, shown red, then the build.

Deliver a plan, 80 lines or fewer:
1. Your own verdict on the suite in two lines, and where you disagree with the audit.
2. What the audit missed. Look hard at: where the wall time really goes (process start per case, registration at import, fixture builds, git calls, shard balance; measure what you can on one family and say what is measured and what is not); cases that can never fail; deny cases that pass for the wrong reason; duplicated cases that add time and no cover; whether a case's failure message names the rule and the input well enough to fix it; whether a new guard rule can land with no case; whether the runner can lose cases or shards without going red.
3. A ranked list of fix lanes. For each: the mistake or cost it removes, the files, the test that goes red first, the expected gain with its measure or "unmeasured", the risk, and what it must NOT change (no verdict of any existing case; no merge proof). Mark each lane quality, speed, or use.
4. Order and what can run in parallel; which lanes touch files that open PRs hold (.github/workflows/checks.yml, hooks/mutate_guard.py, merge/test_merge.py, lint/test_windows_split.py are held now).
5. The three things you are least sure of.

# PLAN (word for word)

**Plan: guard test suite review (blind), origin/main 13ec6732d5**

The point: all 10,586 cases drive the real guard.py, but they check less than they appear to. Each case starts one Python process, cases run one at a time, and each run builds fixtures it does not need. Six of the eight lanes below edit no held file.

**Premises** (source in brackets; holds / fails / unknown)
- 133 section files, 10,586 cases, 1,356 log checks, 72 families with cases [audit]: holds. 11,942 units in all; in memory, 2026-11-24.
- Registration "took more than 2 minutes" [audit]: fails. It took 2.3 s; a 14-case family ran in 4.6 s.
- No pinned case count [audit]: holds. 0 hits for the counts; `lint/_guard_sections.py` counts nothing. An unfiltered run that ran 0 cases prints PASS (`test_guard.py:932-941`).
- No hand mutant for guard_argv, _browser, _mask_script, _review_log, _rm_var, _wsl [audit]: holds. The 885 guard anchors resolve to 16 other files. The only cover is the `--changed` report, which never fails (`checks.yml:2600-2608`).
- Mutants skip push to main [audit]: holds (`checks.yml:2399`).
- "Allows pass on empty stdout; 41% set no rule" [audit]: partly fails. `read_decision` (`s27664:160-172`) maps any non-empty stdout to deny, ask or "unparsable", so every allow is already silent. The 41% are the 4,350 allows. Only 41 deny or ask cases lack a rule.
- `body-deep` is vacuous on 3.15 [audit]: holds. `json.loads` parses depth 100000 here.
- Conditional registration at `s25798:142` [audit]: holds. Today all 4 Linux shards install Playwright (`checks.yml:1517,1572,1630,1684`), so their case lists match.
- Held files: checks.yml, hooks/mutate_guard.py, merge/test_merge.py, lint/test_windows_split.py [brief]: no lane below edits them.
- CI times [audit]: unknown. I made no gh read.

**1. Verdict.** The suite is sound on verdicts, weak on reasons, and slow by design. I disagree with the audit on import time, on the 41%, and on its gap 3: a deny-all control mutant turns every allow red by construction, so it proves nothing per case.

**2. What the audit missed**
- **Rule check is a substring test** (`test_guard.py:888`, `rule in reason`). 34 `records-page` cases pass on `records-page-ready`. 99 `agent-role-model` cases pass on `-unread`. Any rule passes when its id appears anywhere in the remedy. The guard prints `rule: text` (guard_core.py:2393; block form guard.py:3949), so an exact match is cheap.
- **Allows pass when the guard crashes.** On a crash, `main()` exits 0 with empty stdout after a `crash` line in guard.log (guard.py:8956-8966). The runner never reads that log. The env family logged 0 crashes in 894 cases; the rest is unmeasured.
- **Checks that can never fail.** `silent=True` on 679 cases and `lacks` on 53 allows test an empty reason (`:885`, `:895`).
- **Repeats.** 6 duplicate case names: a twin can satisfy a mutant's `required` name or `MUTATE_ONLY` filter (`:877`). 46 exact duplicates and 123 same-payload repeats cost about 12 s.
- **Where the time goes** (all measured here):
  - One trivial guard call takes 97-104 ms. Of that, 37 ms compiles the 8,972-line script, which never gets a cached .pyc.
  - Cases run serially (`:876`), and this host has 15 cores.
  - One env log check that is not fixture-free (`s33355:35`) makes `materialize_all` (`:909`) build every lazy fixture: 62.1 s, about 36% of the env run's 161 s. 614 of 1,356 log checks are not fixture-free.
- **Shards.** `shard_of` (`:279`) takes every n-th case. A host that registers fewer cases shifts every later index, so cases run twice or nowhere and every shard stays green.
- **CI scope gap.** `actions/ci-alarm/clear_rule.py` and `events.json` are files the guard reads (mutate_guard GUARD_READ_FILES). In ci-scope.sh they fall to the `actions/*` arm (line 126), which runs no guard suite. Whether any case reaches `load_clear_rule` is unknown.
- **Failure lines** name the case only, not its file:line or its input (test-practices P4).
- **New rule with no case.** All 114 literal rule ids have a test somewhere. Nothing forces it; that is likely to happen, but there is no incident.

**3. Fix lanes, ranked** (each keeps every existing case's expected verdict and moves no merge proof)
- **L1 quality, exact rule.** Compare the case's rule against the text before the first `": "`, and refuse a deny or ask with no rule at registration.
  - Files: test_guard.py `add`, `:888`; the runner's self-test (hooks/test_guard_beat.py is the nearest home).
  - Red first (P2, P3): a stand-in guard via GUARD_UNDER_TEST prints `records-page-ready: x`; a case that wants `records-page` passes on old code.
  - Gain: wrong-rule passes closed on 6,236 deny and ask cases. How many flip is unmeasured; commit one counts them, report only. Each flip gets its rule re-pointed with a cause, or a guard fix, never a looser check (P11).
- **L2 quality, crash scan.** A new `crash` line in the case's config guard.log fails the case. Only a case that declares `crash=True` may log one (fail-closed and reload-stamp declare per case).
  - Files: s27664 `decide`, test_guard.py `add`.
  - Red first: a stand-in guard that logs a crash and prints nothing; an allow case passes on old code.
  - Gain: closes the vacuous pass on 4,350 allows. Cost: one stat per case.
- **L3 quality and use, no silent loss.**
  - (a) An unfiltered run with 0 cases fails (`:932`).
  - (b) Turn `s25798:142` into skip rows.
  - (c) body-deep asserts its premise, else a SKIP row (`s13406:804`).
  - (d) Shard by a stable hash of the case name, so a missing case drops only itself.
  - (e) `GUARD_LIST=1` prints the names, ready for a later merge-base count check.
  - Red first: a section folder that registers conditionally passes today.
  - Risk: (d) moves cases between shards; check what test_windows_split pins before landing.
- **L4 speed, lean log-check fixtures.** Build only the fixtures each log check names.
  - Files: s00442 `materialize_all`, s33355.
  - Red first: `GUARD_FAMILY=env GUARD_TIMING=1` prints a `_build_push` row.
  - Gain: about 60 s per family run and per mutant that reaches a log check (measured on one family; the mutant count is unmeasured).
  - Risk: a check that reads an unbuilt fixture could pass wrongly. Proof: every log check gives the same (ok, note) in both modes.
- **L5 speed, cached-module start.** Replace the script start with a `-c` loader that drops `sys.path[0]` and calls `runpy.run_module("guard", run_name="__main__")` (`s27664:131`).
  - Measured 97 to 62 ms per call, about 6 CPU-min per full run here (estimate).
  - Script mode stays for the 33 cases that use a guard copy and for the fail-closed and reload-stamp families, where a .pyc can go stale (guard.py:873 branches on `__name__`).
  - Departs from: "drives the guard as Claude Code drives it" (`test_guard.py:31`).
- **L6 speed, run cases in parallel.**
  - Step 1: `GUARD_ORDER=shuffle:<seed>`, green on several seeds (P6).
  - Step 2: a subprocess pool (`GUARD_JOBS`). Fixtures build in the main thread, lines print in registration order, and the pool is off when GUARD_UNDER_TEST or MUTATE_ONLY is set (mutants already run in parallel).
  - Hazards: the shared config guard.log, override takes, OWNED's 300 s life (`s05163:42`; its 4 cases sit at index 693-717).
  - Gain: unmeasured, but bounded by core count. The largest local win is lane lint, which runs the shard steps one after another (bin/ci-job:9-14).
- **L7 use, registration hygiene.** Refuse duplicate names, exact duplicates and `lacks` on an allow. Delete the dead branch at `:885`, with P9 proof.
  - Add `at <file>:<line>, input: <first 160 chars>` inside the FAIL line's trailing `(note)`, so merge.py:7437's case text stays byte-identical. Verify against merge's existing parser, since test_merge.py is held.
- **L8 use, ci-scope.** A test in lint/test_ci_scope.py: every GUARD_READ_FILES path sets the guard flag, read from the constant.
  - Red first on the two ci-alarm files; confirm the reach before you pick which side to fix.
- **Queued, held:** hand mutants for the 6 modules (mutate_guard.py); a merge-base per-family count check, one guard shard on the newest Python, and a per-shard list digest (checks.yml).
- **Rejected:**
  - Family-scoped lane lint: it moves merge proof (merge-practices M3).
  - A tracked count file: 570 suite commits in 14 days means constant conflicts (M7).
  - The deny-all control mutant: it can never fail per case.

**4. Order and parallel work.** Build L1, L2, L3 and L7 in parallel. All four edit `add` and `run_cases`, so merge them in a fixed order: L3, L1, L2, L7. L4, L5 and L8 are independent of each other and can start now. L5 and L2 both touch s27664 `decide`, so L5 rebases after L2. L6 starts after L2 and L4. No lane touches a held file.

**5. Least sure**
- How many deny passes L1 flips: from 0 to hundreds of triage items.
- Whether the cases are order-independent, and how many vCPUs the CI runner has (public 4 or private 2: unknown).
- Whether the L5 loader behaves the same as the script in every family: sys.path, argv[0], and the import-failure path at guard.py:873.

Deviations: I wrote four small temp files to the scratchpad, and both family logs went there through `VERDICT_LOG`. Both family runs passed: sendmessage-session-id (14 of 14) and env (894 of 894, run in memory so I could read guard.log). I started no Monitor or background task, and each in-memory import killed its own sleep and removed its fixture folder.