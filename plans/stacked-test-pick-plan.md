# Stacked-branch test pick (OFCI gripe): brief and plan (saved 20:41 CST Dec 2, 2026)

## Brief, word for word (Sim Manager to the guard split lane)

Feed, one item, read and plan only (no build yet): the stacked-branch test pick, a gripe from the OFCI session (filed on my open sheet, NIGHT RUN block, "GRIPE FROM OFCI, NEW").
The gripe: the local lint that agent roles run before a push picks changed tests by a diff against main. On a stacked branch (a lane cut from another unmerged lane) that diff is the whole stack, so a one-file or Markdown commit re-ran about 2,700 tests in ofci_capitalization. Measure (OFCI build session, Dec 2): four agents, 30 to 45 minutes each before a push; one was a record writer proving a Markdown commit.
Task: (1) find on main which check picks the base and where (file and symbol): cheap-lints, the lane lint, the touched-tests pick, a role's own pre-push step; say which one the OFCI agents hit, or unknown. (2) Read the records it rests on (the test-map and touched-tests decisions, draft-until-reviewed) and quote any owner sentence that already rules on the base or on a role that writes no code. (3) Plan the smallest fix among: diff against the branch's parent (merge-base with its upstream or a named base); test only the pushed commits; a role that writes no code skips the test step. For each: files, the red test, how it fails, and whether it loosens what a merge check proves (a pick that tests less before a merge is a safety question; say so plainly). Prior-work search: PRs in every state, branches, main.
Report to me in at most 30 lines with a pick; I send it to a refuter before any build. Add nothing beyond this.
Sheet check: stacked -> 2 hits in the open sheet (PR 3270's stacked draft at lines 87 and 611); neither is this gripe.

## Plan, word for word (guard split lane; read by an Explore agent, sonnet)

Stacked-branch test pick: read and plan done. Pick (a): test against the PR's own base. No tool code changes in claude-settings; the real fix is in ofci, another repo, and needs your word. Read by an Explore agent (sonnet) on origin/main 38a2326bf2 and the local ofci clone at a19639b (not fetched).
1. Who picks the base:
- claude-settings tools already take a base. bin/cheap-lints:49,80 (default `main`) → merge.py:5978 `ci-job --base origin/<base>` → bin/ci-job:280 select_suites → mutate_guard.py:5333 lint_suites_main (diffs BASE...HEAD).
- The stack-wide pick comes from text: agents/builder.md:66 and agents/test-author.md:24 hard-code `cheap-lints main`. agents/record-writer.md:24-26 has no test step.
- In ofci, checks.yml:23 runs `run_tests.py --changed origin/main --reach`, with origin/main literal. run_tests.py:336 changed_files uses `git diff --name-only base --`, a two-dot diff against the work tree, so a branch behind main also picks main's files. Also :345 default_base, :63 CHANGED_COMMAND, docs/monthly-run.md:383,389,434.
- The OFCI agents hit `cheap-lints main` (builder, test-author) and run_tests.py via the repo docs. What made the record writer run tests is unknown: its role file has no test step.
- No git pre-push hook runs tests. The red-run guard (hooks/guard.py:326) reads trailers only.
2. Records: no record rules on the pick's base, and no owner sentence says a record writer skips tests. Nearest:
- lanes-run-no-full-ci-job.md:5, owner 2026-10-27: "a lane runs only the suites its change touches."
- ofci CLAUDE.md:17, owner 2026-12-01 11:23 CST: "all 2370 tests should not be occuring per commit".
3. Prior work: no PR or branch fixes this. The same class is open as debt stack-breaks-review-log (`--review-record` reads a stacked lane against main). Related merged: PR 3402, PR 3721.
4. The options:
- (a) Diff against the PR base, the parent lane's branch on a stack.
  - claude-settings: edit builder.md:66 and test-author.md:24 to say `cheap-lints <PR base>`. The parent must be on origin (merge.py:5978 prefixes origin/). Red test: a role-file lint case that fails on a literal `cheap-lints main`; check for an existing agents-file test home first.
  - ofci: run_tests.py changed_files uses a merge-base (three-dot) diff, and checks.yml:23 and default_base take the PR base. Red test: a fixture repo whose stacked branch, with a one-line .md commit, picks the parent's .py tests today.
- (b) Only the pushed commits: needs @{push} support in cheap-lints and pre_ready_rows; a first push has no ref; earlier commits get no proof. Weakest.
- (c) A record writer skips tests: claude-settings already does this, so the leak is a brief or ofci's docs. A guard is not needed yet.
Safety, plainly:
- claude-settings: no loss. cheap-lints is no merge proof (bin/cheap-lints:4). The ready pass, lane lint and CI test the PR against its own base. When the parent merges, the PR retargets to main and CI reruns.
- ofci: its `changed tests` step IS the merge proof (requiredChecks none; private-repos-no-ci.md:33). Under (a), a stacked PR proves only its own diff against the parent. That is safe only if the parent's PR is proven against main before it merges, and the child is re-proven after it retargets to main. The refuter should test that premise.
Input Needed: ofci is another repo, so its edit needs your word, or the ofci session's. Should I also fetch ofci fresh? I read the local clone only.
Filed: none.
