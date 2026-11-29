# TASK BRIEF (word for word)

Audit: the quality of the remaining test suites, repo /Users/shivinate/Developer/claude-settings (read origin/main with `git show origin/main:<path>`, `git ls-tree -r --name-only origin/main`, `git grep ... origin/main`; do not switch the shared checkout's branch; no session tools; no edits; at most 4 gh API reads). Never run hooks/test_guard.py or merge/test_merge.py. You may run up to 5 small suites through `verdict` to see their output shape and time.

Subject: every test file on origin/main that is NOT under hooks/ or lint/ and is not merge/test_merge.py: actions/*/test_* (ci-alarm, stable-mover, ci-done-comment and others), janitor tests, merge/test_*.py other than test_merge.py (test_lane_lint.py and others), shell tests (*.test.sh, *.bats, *.test.ps1), install tests, skills or page tests (JS/HTML tests, node), .github/scripts tests. First list them all from `git ls-tree`: finding a suite nobody knew of is a result. Never load a big file whole.

Answer with numbers and file:line; "unknown" where you could not read:
1. Inventory by folder: suites, case counts, language and framework, and for EACH whether a CI step runs it, on which systems and events. List every test file that NO CI step and no lane-lint entry runs.
2. Vacuous passes: sample 50 cases across at least 10 suites. Real behaviour, or a stand-in, an empty list, an unreached branch, an exit code never checked (shell tests: `set -e` missing, a failing assert that does not fail the script)? Count per kind; five worst examples.
3. Runner self-trust: hand runners and shell runners that pass with zero cases, or swallow a raise; pinned counts.
4. Skips per system (macOS-only, Windows-only, needs a tool not installed): counted and printed, or silent? Which suites never run on the system whose behaviour they test?
5. Stale fixtures: fixtures that copy product text (a constant, a workflow fragment) which has since changed on main.
6. Time: the five slowest; sleeps and elapsed-time asserts.
7. Isolation: the real ~/.claude, real sessions folder, real git config, network, real clock. One known case: merge tests popping CLAUDE_CONFIG_DIR read the real sessions folder.
8. Destructive risk: a test that removes or rewrites outside its own temp folder when a variable is unset.

Report in 40 lines or fewer: a verdict line first (trustworthy / trustworthy with named gaps / not trustworthy), the eight answers, then the five gaps most likely to let a break reach main, ranked, each with the smallest check that closes it.

# PLAN (word for word)

**Verdict: trustworthy with named gaps.** I found 84 test files in scope, and every one is run by a CI step. The logic under test is real in the sample. The gaps are about how a suite can lose cases without going red, and about which system proves what.

**1. Inventory.** Case counts come from `def test_` and `test(` greps. Shell and PowerShell counts are rough (grep markers), and the 84 files were never opened as one set. Source is `origin/main` (0dc26872).
- actions/: 18 files. Python unittest has 172 cases. Node `test_stamp.mjs` has 128. There are 8 shell suites, plus 3 hand-run Python suites (playwright-setup, ste-lint, readme-links).
- githooks/: 2 shell suites.
- install/tools: 5 PowerShell suites.
- janitor/: 5 files, 577 unittest cases (`test_sweep.py` alone has 495).
- merge/ (minus `test_merge.py`): 15 Python files with 903 cases (`test_lane_lint.py` has 532), plus `test_install_from_main.sh`.
- mods/: 5 hand-run Node files.
- skills/ and testing/: 33 files. Unittest cases are 191 project-ops, 525 roadmap, 638 waiting-page, and 10 ios-apps. Node cases are 292 map-skill, 51 roadmap page, about 690 waiting-page page, and 35 under testing/.

CI runs (`checks.yml` on origin/main):
- Linux: `checks` (lines 780-812), `checks-rest` and `checks-merge-install`. They run on non-draft PR, push and schedule.
- Windows: `pointer-windows` (1810) and `checks-windows*`. They run on PR and schedule, **not on push**.
- macOS: `shell-macos` (1863), `checks-macos` (1934) and `checks-macos-b` (2196). They run **on schedule and dispatch only**, never on a PR or push.
- Mods and map-skill tests run through `mod-tests.sh` at lines 1223, 2181 and 2383.
- Draft lane PRs also get touched-test runs on Windows and macOS (`lane-touched-tests.yml`).

**No test file lacks a CI step.** Not run as tests: the swift template (`skills/ios-apps/templates/.../GreetingTests.swift.tmpl`, unknown whether anything builds it) and the 133 `tests/guard/*` sections (run only through `hooks/test_guard.py`, out of scope).

**2. Vacuous passes.** I sampled 78 cases across 21 suites.
- 74 test real behaviour. Many use a fake GitHub or host as the edge, but the logic under test is real.
- 3 are weak:
  - `janitor/test_session_end_sweep.py:204` asserts exit 0 only.
  - `actions/ci-alarm/test_clear_rule.py:314` is a single `assertFalse` with no control case.
  - `merge/test_idle_prs.py:552` asserts only the initial state of a fresh object.
- 1 compares code to the test's own copy: `merge/test_review_policy.py:292`. The copy currently matches `docs/decisions/agent-model-cap.md:95-99`.
- I found no empty-list pass and no unreached branch.
- None of the 11 shell suites ends without a real exit on its failure counter. No `|| true` found.
- Worth fixing: setup git calls inside `if`-run functions are unchecked in `actions/stamp/test_action.sh:100-160`, because `set -e` is off there.
- `skills/waiting-page/tests/page.test.mjs` has 683 `if (!page) return;` lines (59 in the roadmap page test). They are safe only because `needEnv` fails when `CI` is set (`testing/skip-locally-fail-in-ci.mjs`).

**3. Runner self-trust.** No suite pins its case count.
- Only `merge/test_install_from_main.sh:2096` checks that each named case function exists.
- CI uses Python 3.11 (38 jobs). `unittest.main()` exits 0 on zero tests there. I recall exit 5 only from 3.12, and I did not verify it. A renamed class silently drops its cases.
- The 5 `mods/*.test.mjs` hand runners print `N pass` and exit 0 with 0 cases (for example `token-weather.test.mjs:107`).
- Hand runners do record a thrown error as FAIL and set `exitCode`, so they do not swallow it.
- Python 3 hand runners use `sys.exit(1 if failed else 0)`. The 4 PowerShell suites end in explicit exits.
- The 14-command step at `checks.yml:799-811` stops at the first red, so the later suites stay unseen.

**4. Skips.**
- Printed and counted: `test_install_from_main.sh:1` (`PASS/FAIL/SKIP` line). The node `needEnv` and `code-check` `NEEDS_*` skips fail under CI.
- PowerShell: `install-set`, `install-no-gap` and `install-bin-eol` print `SKIP` and exit 0 off Windows.
- Unittest: 51 skip decorators in `test_sweep.py`. They show only as `skipped=N` in the raw log. `verdict` prints just `PASS`, and no gate pins a skip budget.
- Never proven on Windows:
  - the unreadable-worktree refusal (`janitor/test_install_launchd.py:213`, `test_install_schtasks.py:210`)
  - 5 POSIX-signal cases in `merge/test_launch.py:341-416`
- macOS-specific behaviour (`launchd`, bash 3.2 `install_from_main`, janitor mac) is proven only by the nightly or a draft-lane touched-test run.

**5. Stale fixtures.** I proved none.
- Candidates by commit lag: `install.ps1` has 25 commits since `install.test.ps1` last changed, and `actions/push-skip/push-skip.py` has 6 since its test.
- Both are unverified.

**6. Time.** Step seconds come from schedule run 45260851902 (2026-11-23).
- `janitor/test_sweep.py`: 451 s on Windows (140 s macOS, 80 s Linux).
- The waiting-page node suite: 403 s.
- The "Janitor triggers fixture suite (SessionEnd hook)" step: 174 s on macOS. I assume it is `test_session_end_sweep.py`, which has real 3 s fuses.
- `skills/roadmap/test_build.py`: 167 s.
- `merge/test_install_from_main.sh`: 145 s on macOS.
- Local timings: `test_cmd` 0.9 s, `test_action_metadata` 0.1 s, `test_readme_links` 0.2 s, `test_repaired_merges` 2.4 s, `test_holds_head` 8.3 s (10 cases).
- Fixed sleeps: `test_install_from_main.sh:845` (`sleep 3` to order two processes) and `merge/test_merge_beat.py:83,111,125`.

**7. Isolation.** Network: none beyond a `.invalid` DNS lookup in readme-links.
- `merge/test_lane_lint.py:7961-7972` patches HOME and pops `CLAUDE_CONFIG_DIR`, so it is clean. `janitor/test_sweep.py:540` sets all of its fixture variables.
- `actions/ste-lint/test_action.py:1285` runs `bin/ste-changed` with `CLAUDE_CONFIG_DIR` stripped and HOME not replaced. It reads the real `~/.claude`. I do not know whether it writes there.
- Git config: only 8 suites pin `GIT_CONFIG_GLOBAL`. The rest get only a signing opt-out, so a developer's global git config still applies.
- `install.test.ps1:492` commits with no signing opt-out.

**8. Destructive risk.** I found no unset-variable path.
- Shell `rm -rf` targets sit under a guarded `$work` (`[ -n "$work" ]`) or a `mktemp -d`.
- PowerShell uses a throwaway registry key.
- The nearest real-removal path is a module-wide stub of the Windows `%LOCALAPPDATA%\Temp\claude` sweep (`test_sweep.py:524`).

**Five gaps, ranked**
1. Dropped cases pass. No count floor and Python 3.11. Check: fail when `Ran N` is below a pinned floor per suite (or run CI on 3.12+), and add `if (!results.length) process.exitCode = 1` to the 5 mod runners.
2. The nightly is the only proof for macOS and a push-time proof for Windows. The two newest scheduled runs ended `failure` (2026-11-24 19:42 and 2026-11-22). I did not read why (API reads used up). Check: read both reds, then make main refuse a merge while the newest scheduled run is red or unknown.
3. Skips hide where a refusal is unproven. Check: have `verdict` print the skip count, and add a per-OS skip budget file. Also write a Windows-native stand-in for the refusal case at `test_install_launchd.py:213`.
4. The action tests drive fake GitHub replies (`actions/push-skip/test_action.sh:73-110`, ci-alarm, stable-mover). Check: a scheduled probe that feeds one real jobs and check-runs reply through each parser.
5. Setup commands in `actions/stamp/test_action.sh` and the `ste-lint` pin case run unguarded. Check: run each case function in `( set -e; … )`, and pass a temp HOME at `test_action.py:1285`.