# Refuter's verdict on plan 3 (hook process starts), 00:17 CST Dec 5, 2026

Word for word from the refuter (lane worker's spawn). Input: hook-starts-plan3-for-refuter.md.

**Verdict: revise**

The plan reaches the outcome, but it needs these changes. One Bash command from the plan's Route B order to its own catalog test and route D test. Six acts change, one brief limit clashes with the plan, and one simpler route exists. No extra parts are in the input: the file holds the brief and the plan, and nothing else.

## 1. Premises

- **P1 holds, on evidence.** No diff between cdf51707ba and origin/main in `settings.json`, `hooks/git_reads.py`, `hooks/config_watch.py`, `lint/hook_catalog.py` or `mods/`.
- **P3, P4, P7, P8, P13, P16 and P18 hold.**
  - P3: the agent-call reads need an `agent_id` (guard_checkout.py:240-249).
  - P4: settings.json:381-385 and :552-556 match `Bash`.
  - P7: config_watch.py:468-500. The Stop sweep reverts any change where `reading != was` and nothing explains it (:569).
  - P8: git_reads.py:191-213.
  - P18: the heredoc rule is in hook-if-filters, probe (c).
- **P19 holds, and it also catches the plan's own name.** "gate" is a "Not" name for guard and check (GLOSSARY.md, the guard and check rows). `lint/check_glossary.py` reads identifiers in added lines, and a plural matches (:9-12). So route 1's new `GATES` constant fails the glossary check, the same failure P19 found in plan 2.
- **P2, P5, P6, P9, P11, P12, P14, P15 and P17:** I did not re-check them, or they hold as the plan states them.
- **The P17 conclusion "the shared `if` route fails on numbers" is unknown, not failed.** Count 10 rows (the words in `BASH_GUARD`, sim_boot_record.py:43). That gives 2 × 10 × 317 = 6,340 starts against 6,048 today. That is break-even, and P17 itself says `<<` overcounts heredocs. Rows that match two words would also start the hook twice, so they need a per-row argument and a `declines`-style check, as config_watch's two Edit rows have. The best case saves about 1,000 starts, against 6,048 for option (a). Q-S still stands, but this route should appear in it as an option with these numbers, because it is the shared route the owner prefers and keeps ruling 1 as it is.

## 2. Simpler route

**Route D, split in two.** D1 reads only the common dir from files, through the existing file-only `_git_common_dir` (guard_checkout.py:456) and `_checkout_root_by_stat` (guard_core.py:2613).
- D1 keeps about 7,260 of the 7,935 counted git starts (2 × 3,631).
- D1 keeps the fix for the "unknown → allow" gap under load (guard_checkout.py:249-255).
- What it gives up: for now, about 670 starts from `clone_worktrees`. That is the risky part, with the HEAD reads, prunable worktrees and most of the fixture list. It can follow as D2.

## 3. Gaps

- **Route B's order breaks a brief limit (a clash for you to settle, not an owner question).** Four of the five members can block: reread_check:49, stall_watch:117, ruling_home:52, precompact_handoff:59. The plan runs stall_watch second, and stall_watch makes a `gh api` network call (:1863). A hang there drops the blocks of the three members after it. The brief's limit says a combined entry "never turns a member's refusal into a pass". The plan instead files this loss as a departure in Q-B.
  - Cheap act: run hang-prone members last, for example reread_check, config_watch, precompact_handoff, ruling_home, then stall_watch. This shrinks the loss but does not meet "never".
- **Route B's 600 s row is not needed under (a).** The members' old timeouts add up to 10 + 10 + 20 + 20 + 30 = 90 s. So the 598.8 s watchdog trigger can never fire. The 600 s row alone creates the departure from ruling 86e (600 s for model-judge hooks). A row timeout of about 90 s, the sum of the old rows, likely removes that departure. Whether any check ties hook timeouts to limits.json rows is unknown: my grep found none.
- **Route 1's catalog test conflicts with slice A.** The plan has route 1 land after slice A of generated-pages-off-pr-branches. Slice A makes `--check` compare no whole page, and it deletes `docs/catalog.md` from main and adds it to `.gitignore` (generated-pages-move-build-plan.md:58, :76, :102). After that:
  - The test "a stale page fails `--check`" is false.
  - The plan's merge-practice line "M7: generated tables are rebuilt" is stale.
  - The plan must name where the "one place" page lives after the move.
- **The rollout files are not disjoint.** Route 1 moves `handler_rows`, `if_matches`, `starts_for` and the other helpers out of test_settings_matcher.py (:398, :1170-1248). C2, route 4 and B2 edit that same file. So route 1 lands first, or those three rebase onto it. Also, B1's re-points (test_settings_matcher.py:630, test_wrappers.py:889) belong to B2, the settings switch. Route 4 also edits test_wrappers.py:82 (`MOVED`).
- **Route D extends the wrong test.** s03975:412 is `base_copies_read_cost_case`, which tests `dirty_paths_are_pushed_copies`, not an agent's call. Extending it does not meet P12 (extend before add). The agent-call cost case is new work, or it extends s04342.
- **C1's refusal needs a remedy that works within the turn.** Without one, every spawn is refused until Stop. A Bash call that matches the row's `if` runs the sweep, which reverts the change and clears the refusal. The refusal text should name that remedy without naming the forbidden target.
- **C2's planned test proves only a model of the harness.** It checks that `cap_change`-true fixtures contain the pattern text. It cannot see the harness stripping a leading `VAR=` or skipping text after `#`. Name the test as that kind of proof, not as proof of harness behaviour.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-starts-plan3-for-refuter.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\GLOSSARY.md
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\lint\check_glossary.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\hooks\config_watch.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\hooks\guard_checkout.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\hooks\sim_boot_record.py