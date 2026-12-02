# Dashboard plan: refuter verdict (opus, 11:31 CST Dec 2, 2026): HOLDS WITH CHANGES

The brief and plan are in dashboard-plan.md. Option (a), one page per repo that reads every store, extends the Oct 27 ruling (roadmap step c136). Three premises fail.

Holds: both refs; G14, R11, R34 and the c136 quote with PR 810; step owner-health-tab still "doing" on origin/roadmap; the gripe-loop quote, and `.claude/layout-extras.json` has "page-writer": "none" (line 41); the lease page button "Not built" (docs/decisions/lease.md:11); build.py without --block writes a read-only page nothing publishes (skills/roadmap/SKILL.md:25-26).

Changes:
1. "The test map has no home today" FAILS. The path-to-suite table lives in .github/scripts/ci-scope.sh (its SCOPE_FILES input, line 31, runs any list of paths through it); the per-file suite selector is hooks/mutate_guard.py --lint-suites ("the one selector", bin/ci-job header). The block must call those and reuse lint/test_windows_split.py's checks.yml parse for shards, not parse workflows a second time.
2. Red test (skills/roadmap/test_build.py): the block's rows match what ci-scope.sh outputs for the same paths.
3. Suite durations: the live-file schema (skills/roadmap/SKILL.md lines 78-125) has no durations key, so "from the live file" reads unknown forever. Add a publisher act that fills durations from GitHub job timings, or drop durations.
4. More constants: skills/roadmap/build.py lines 182-187 also set NOTE_WORDS = 250, STALE_DAYS = 5, STALE_DRAFT_HOURS = 12; note fixed-limits-census-count counts 63 fixed limits.
5. EARLIER OWNER WORDS ON FIXED NUMBERS: R37, the no-fixed-numbers ruling of Nov 11, is in docs/plans/restart-plan.md:804-818; its scope is a number that "refuses or fails". On Nov 12 at 12:54 CST the owner said "you're taking my ruling no hard fixed numbers too broadly" (docs/concepts/guard-overrides.md:56). A number that only turns a row to "unknown" (STALE_LIVE_MINUTES) may be outside the ruling. This bears on question 45a's scope too.
6. "Grant an item works by the same route" FAILS: step `grants` are Opus-spawn grants under decision agent-model-cap (skills/roadmap/SKILL.md:52-57). Granting an item goes through a page save that skills/waiting-page/page_grant.py counts; with no page writer and a record branch 6 days old, no session reads that save today: "built, no reader now".
7. Wrong cite: the triage-by-tag proof lives in hooks/guard_merge.py _own_proved_tags (line 2943) and record_writer_hit (line 3098).
8. Order step 1 ("ship the local file now") waits on the answer about the Nov 22 "no claude-settings page" ruling; its roadmap block would show a 6-day-old branch as the plan (print the branch's commit date as the stamp, or ship after the triage writer items); the old read-only page holds no waiting items, so it is not the merged dashboard.
9. Unknown: the open items N14, N8, N9, N28 are ids from the Sim Manager's sheet, not in the repo.
