# TASK BRIEF (word for word)

Audit: the quality of the guard test suite, repo /Users/shivinate/Developer/claude-settings (read origin/main: `git show origin/main:<path>` or a detached worktree view; do not switch the shared checkout's branch; no session tools; no edits; at most 6 gh API reads). Never run hooks/test_guard.py whole; you may run ONE small family through `verdict` (`GUARD_FAMILY=<name> python3 hooks/test_guard.py`) to see the runner's output shape.

Subject: hooks/test_guard.py (the runner) and its case files under tests/guard/ (section files like s13406-merge.py), plus the mutation harness hooks/mutate_guard.py and hooks/mutate_shared.py. The same audit was done for merge/test_merge.py; the owner asks whether the guard suite ever got one. Never load a big file whole: sample.

Answer each with numbers and file:line, "unknown" where you could not read:
1. Size and shape: cases, section files, families, lines; how a case is declared; how the runner picks, shards (`GUARD_SHARD`), and counts them; what "log checks" are versus cases (a count of each).
2. Vacuous passes: a random sample of 40 cases across at least 8 families. For each: does it assert the guard's VERDICT on a real payload, or pass on a stand-in, an empty list, a skipped branch, or a helper that returns [] on failure? Give the count per kind and three worst examples.
3. Skips: how many cases skip on macOS, Linux, Windows, under root; is a skip counted and printed, or silent? Does the runner fail when zero cases match a filter?
4. Mutation cover: how many mutants exist for hooks/guard.py and its guard_*.py modules; which guard modules or refusal rules have NO mutant; does CI run the mutants, on what event.
5. Runner self-trust: can a case file that fails to import, or a section that raises at load, drop cases silently? Is the expected case count pinned anywhere? What does the final line say when a case errors rather than fails?
6. Time: per-shard and whole-run seconds from two recent CI runs (job names checks-guard-*, Windows guard shards), and the slowest thing you can name.
7. Interpreter ties: cases that lean on one Python version's behaviour (one known: `DEEP_DEPTH = 100000` in tests/guard/s13406-merge.py assumed json.loads fails; Python 3.15 parses it). Grep for recursion limits, sys.version checks, ordering of dicts or sets, locale or timezone.
8. Stand-in signatures: does lint/check_standin_signatures.py cover tests/guard? Its finding count there.

Report in 40 lines or fewer: a verdict line first (trustworthy / trustworthy with named gaps / not trustworthy), then the eight answers, then the five gaps most likely to let a broken guard reach main, ranked, each with the smallest check that would close it.

# PLAN (word for word)

**Verdict: trustworthy with named gaps.** Every sampled case drives the real guard.py with a real payload and compares its verdict. The weak spots are coverage and counting. There is no pinned case count, hand-written mutants miss 6 modules, and a few skips are silent. The comparison to merge/test_merge.py is not exact, since I did not read that audit. Source is origin/main at 0dc26872a1. I did not run the suite.

**1. Size and shape**
- The runner `hooks/test_guard.py` is 953 lines. There are 133 section files in `tests/guard/` (58,243 lines).
- Importing the runner registers 10,586 cases and 1,356 log checks, in 85 families (72 hold cases). The import took more than 2 minutes on this host.
- A case is one `sh()`, `add()` or `chained_ask()` call (`test_guard.py:515-602`). There are 4,203 such calls at column 0, and loops expand them to the 10,586 cases.
- A log check is a `(label, fn)` pair that returns `(ok, note)`. Its fixture is built inside the function, and 254 of them are the `load-brake` family.
- The runner filters by family (`GUARD_FAMILY`, `:210`) and by slice (`GUARD_TESTS`, `:839`). It shards with `shard_of` (`:276`) by taking every n-th item of cases plus log checks, so shards are disjoint and complete.
- Verdicts are 6,140 deny, 4,350 allow and 96 ask. Of the 6,140 denies, 6,099 assert a rule id.

**2. Vacuous passes, 40-case sample (5 each from push-delete, env, merge, stream, paths, shared-tree, frozen, kill; seed 20261124)**
- By assertion: 40 of 40 run the real guard.py as a subprocess on a JSON payload. 29 are deny with a rule id asserted, 11 are allow, and 0 pass on a stand-in verdict or an empty list. A nonzero guard exit scores "error" and fails (`s27664:136`).
- By evidence: only 3 of 40 are the named killer of any mutant. The other 37 have no recorded proof they can go red.
- Allows are the weak kind. Only 679 of the 4,350 allow cases are `silent=True`, so the rest pass on empty stdout.
- The allow I checked is sound. `s02747:502` runs in NOGIT, but its deny twins (stash) also run in NOGIT.
- 4,391 cases (41%) set no `rule`, so their reason text goes unchecked.
- Worst three:
  - `s13406:928` `body-deep`. On Python 3.15, `DEEP_DEPTH = 100000` parses, so the `RecursionError` arm (`guard.py:2987,3401`) is no longer exercised.
  - `s25798:142`. The page-item-design deny cases are not registered when node lacks Chromium. It prints one stderr line, with no SKIP row.
  - 42 of 72 families have no case named as a mutant's required killer. Examples: `diff`, `argv`, `red-run`, `browser-keychain`, `hook-bypass`. Log-check killers may cover a few of these.

**3. Skips**
- `skip_case` has 30 call sites, and 29 runtime `return SKIP` sites exist. Nearly all are Windows-only (no `ps`, no stand-in git, no symlink).
- Skips outside Windows:
  - `ORPHAN_CASES` (`s05163:196`), 4 cases, on any host without a PPID-1 orphan from `ps`.
  - `rm-parent` (`s08727:1821`), the one skip row on macOS.
  - RLIMIT_AS (`s35192:104`), when the `resource` module is missing.
- Linux and root: no skip by static read, and nothing checks root (`geteuid` has 0 hits). Whether any case fails under root is unknown.
- Skips are printed and counted: a `SKIP` line each and "N skipped" in the final line. The silent exceptions are conditional registration, such as the page-item-design block.
- A filter or shard that matches no case, or only skips, fails (`test_guard.py:932`). An unfiltered run that ran 0 cases would print PASS.

**4. Mutation cover**
- There are 928 hand-written mutants: 885 target guard, 6 audit, 5 simlease, 16 watch, 8 override, 4 calljudge, 2 decision and 2 ruling.
- Guard-family anchors by file: guard.py 465, push_delete 113, stream 69, shared_tree 44, merge 42, core 33, env 28, kill 26, pointer 17, frozen 8, branch_worktree 5. Others sit in `git_reads.py` and `shared_names.py`.
- No mutant for `guard_argv`, `_browser`, `_mask_script`, `_review_log`, `_rm_var` or `_wsl`.
- CI runs 3 mutant shards (`checks.yml:2396,2474,2537`) on pull_request, the daily schedule and dispatch, but not on push to main. A survivor or a wrong-cause kill fails the run.

**5. Runner self-trust**
- A section file that raises at load aborts with a traceback and drops nothing silently.
- The loader silently ignores a section that is not a `.py` file, or that registers zero cases (`lint/_guard_sections.py:17-23`).
- The case count is not pinned anywhere. `lint/test_windows_split.py` pins shard topology only.
- A case that errors prints `FAIL error (exit N: ...)` and the final line `test_guard FAIL: N of M cases wrong, K skipped`.
- An exception inside `decide` or a log check (for example `TimeoutExpired` with no limit) gives a traceback and no final line.

**6. Time (scheduled runs, CI)**
- Run 45260851902 (Nov 23), guard step per shard: Linux shard 1 1,551 s and shard 2 1,332 s. Windows shards ran 1,496 s, 2,058 s and 2,278 s. Mutant shards ran 906 s, 947 s and 1,016 s.
- Run 44142023544 (Nov 17): Linux shards 891 s and 834 s, Windows 1,773 to 1,949 s, mutants 556 to 959 s.
- The Windows guard shard at 2,278 s (38 min) is the slowest named thing. Those runs had 2 Linux and 3 Windows shards. The current split is 4 Linux and 5 Windows, and I did not measure it.
- The two most recent PR runs skipped every guard job, because the diff touched no file the guard reads.

**7. Interpreter ties**
- CI pins Python 3.11 and this host runs 3.15.2.
- Besides `DEEP_DEPTH`, I found `TZ` plus `time.tzset()` at `s30130:812-829`. It is POSIX-only and guarded by `hasattr`.
- No `sys.version`, `setrecursionlimit` or `PYTHONHASHSEED` use. The 5 set or dict iteration sites were not inspected.

**8. Stand-in signatures**
- `lint/check_standin_signatures.py` is not on origin/main. It exists only on branch `standin-signature-lint`, and its own text says it is not wired into CI.
- It pairs `test_X.py` with `X.py`. Run against origin/main, it gives 0 findings for `hooks/test_guard.py` and `tests/guard/`, which it does not read. Section files are not named `test_*.py`.
- It does report findings elsewhere, in `merge/test_merge.py` and `skills/roadmap/test_build.py`.

**Top 5 gaps, ranked, with the smallest closing check**
1. **No pinned case count.** Cases can vanish through a non-.py name, a zero-case section, a conditional `if` or an empty loop, and the run still passes. Check: a tracked per-family count file that an unfiltered run compares against.
2. **Mutation cover is hand-picked.** 6 guard modules and about 42 families have no mutant, and nothing runs mutants on push to main. Check: a lint that every `guard_*.py` has a mutant or a recorded exemption.
3. **Allows pass on empty stdout, and 41% of cases have no rule.** Check: one deny-all control mutant per family, so every allow case in it must go red.
4. **Silent conditional registration.** `s25798:142` registers no deny cases and prints no SKIP row. Check: turn it into `skip_case` rows so verdict counts them.
5. **Python 3.11-only CI.** The `body-deep` case (`s13406:928`) silently stops testing its arm on 3.15. Check: assert `json.loads` fails on the fixture, else SKIP with a note, and run one shard on the newest Python.