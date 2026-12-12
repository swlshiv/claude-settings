# Task brief (Sim Manager feed, 09:39 CST Nov 29), word for word

Feed: checks split, your cut 1. Your measure is saved at /Users/shivinate/Developer/claude-settings-group-plans/checks-job-measure-nov29.md.
Outcome: a code PR waits about 15 min on `checks` instead of a median 43.9 min (n=10 code runs), with every step still run and every step still required.
Task: plan (Opus) and refuter (Opus) first, then build. Split the `checks` job into three parallel jobs of about equal summed step time, from your step timings. Measure after: the same numbers over the first 10 code-PR runs on the new layout, in the report or as a sheet line for later.
Must hold, or stop and report:
- Nothing loosens. The all-jobs-passed rollup and the merge tool must need all three jobs; a skipped or missing one of the three must read as not green. Red test first for that.
- bin/ci-job and lane lint still read and run every step (ci-hygiene lines 73-74). PR 3973 failed round 1 on exactly this (lane lint ran shard 1 of 4): read its review first.
- Docs-only scope skips keep working in each of the three.
- Fix the stale 75-min cap comment (checks.yml:208) from your measure.
Files: .github/workflows/checks.yml, the ci-job runner and its tests, merge/ where it reads job names, skill ci-hygiene, decision lanes-run-no-full-ci-job.
Sheet check: checks.yml, all-jobs-passed, shard, split -> line 39 "Split CI job checks-hooks into smaller checks, as the guard was split" (owner 16:24 Nov 26 in Roles chat: "could there be an argument to potentially have this split a..." read the whole line before the plan: it is his own ask and may overlap or name this), line 93 the collision order for checks.yml: PR 3987 (merged) -> PR 3968 and PR 3982 -> PR 3986 -> the checks-hooks split, line 77 PR 3986 draft, line 286 tool-pins wiring (PR 3968, PR 3982 held drafts), line 184 merge queue trial lane A1 (adds merge_group to checks.yml; not started), checks-job-slow (your read).
Prior work: drafts PR 3973, 3986, 3982, 3968 all edit checks.yml and are stale. Planner pick, one revert undoes it: this split goes first and those drafts re-port onto it after; close none. Say in the plan if one of them must land first instead.
Rulings as arguments, may be stale: the shared ruleset needs no status check (owner 2026-11-15, own-all-jobs-passed-removed), so the rollup is read by the merge tool, not by GitHub; a repo changes to fit a shared tool, never the tool to fit a repo: child repos' CI is not in this feed, and the plan says whether the job-name read is shared with them.
Other lanes: Roles has 22 concept page PRs ready in CI now and guard split has PR 4101 in flight. Merging a checks.yml change under them is fine, but say in the report what a PR opened on the old layout sees after this lands.
Proof: the rollup red test red on main, green on the branch; a green PR run showing three jobs; the before and after medians.

# Plan: see split-plan.md beside this file (Plan agent, Opus, 09:51 CST), word for word.
