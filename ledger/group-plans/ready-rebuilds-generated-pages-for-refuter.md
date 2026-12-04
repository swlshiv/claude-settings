# Brief: the ready pass rebuilds the generated pages it checks

Step: `step:ready-rebuilds-generated-pages` (open sheet). Repo: swlshiv/claude-settings.

## The owner's words (by Mac mail, all Dec 3, 2026 CST)

- 23:35, on a ready pass lost to a stale generated concept page: "why is that not just mechanically done timely?"
- 23:38, on "the fix is to make the tool rebuild it first, not to add a manual check": "for sure approved i think this is a gripe other triage sessions actually have told u that uve since relayed to windows to keep inopen work"
- 23:40: "agreed" to the Sim Manager building it now with its own subagents.

Build nothing beyond these words and the step text below without a question first.

## The step

`merge <pr> --ready` regenerates every generated page it checks before it runs its checks, as it already does for `docs/records.md`, and it runs the checks that need no test run first, so that a miss costs seconds and not a whole pass.

## Incidents (counted, this PC, Dec 3, 2026)

- PR 4251: pass failed after 8 min on the row "Hook catalog check": `docs/concepts/roles.md` was stale. `python3 lint/hook_catalog.py --concepts` fixed it (22 pages changed).
- PR 4252: pass failed after 8 min on the row "Rules and records move together": the PR body lacked a `Rules checked: <record> — no change` line. A body line cannot be generated; it can be checked first.
- PR 4257: pass failed on an open-PR clash on `docs/catalog.md` (a generated page) with PR 4262.

## What the plan must find, each with file and symbol

1. Every generated file a ready check or a CI `checks` step refuses when stale: the hook catalog (`docs/catalog.md`), the concept pages (`docs/concepts/*.md`), the records page (`docs/records.md`), and any other (search `lint/` for `--check` modes that compare a file with generated output). For each: the generator command, its measured seconds on this PC, and whether its output depends on anything outside the tree (the PR body, GitHub, the clock).
2. How `merge --ready` rebuilds and pushes the records page today (`rebuild_records` in `merge/merge.py`; the page-only commit; the rule that a lane may not commit `docs/records.md`), and how the merge tool's head binding treats tool-made commits (`relayed_head_holds`; "page-only commit" in the standing grants of `.claude/CLAUDE.md`; decision `pr-review-record` on which new heads need a fix check). The rebuilt pages must ride the same route: one tool-made commit, no new review owed, no weaker binding. If a concept page or catalog commit cannot count as page-only under today's rules without changing what a check accepts, say so: that is a question for the owner, not a build choice.
3. The order of the ready checks (`merge.readyChecks` in the repo's merge config) and which need no test run. Plan the reorder: cheap first, with the measured seconds of each.
4. The clash case: two open PRs that both change a generated page. After the step, does the pass regenerate over the conflict, or must main be merged first? Name what the pass does today (`merge` output: "open-PR clash").
5. Tests: the existing cases that cover `rebuild_records` and the ready checks' order (extend before add); the cost test for the added generator runs.
6. Records: which decision record holds the ready checks (likely `lanes-run-no-full-ci-job` and `ready-mcp-mark-guard`); the sentence to change; the cost sentence.

## Limits

- No check may accept more than it does today. A page that is stale after the tool's own rebuild still fails.
- The step changes the ready pass only. CI keeps checking the pages.
- No new long-lived process, no timer, no log.
- One PR if it fits; say so if the reorder and the rebuild should be two.

## Wanted back

A plan of 60 lines or fewer: the acts in order, the files and symbols, the risks, the open questions for the owner (each with options), and the check that proves each act.


---

# Plan: the ready pass rebuilds the generated pages it checks

## Brief, word for word

Plan the task in this brief file; read it whole first: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-rebuilds-generated-pages-brief.md

Repo: C:\Users\ShivamSemwal\Clones\claude-settings (read `git show origin/main:<path>` after `git fetch -q origin main`, or the files in the checkout; do not switch branches). Read docs/map/ first if it helps you find the merge tool's parts. Read only. Run no test suite and never `cheap-lints` in any form; you may time a single generator command (for example `python3 lint/hook_catalog.py --check`) once each, through `verdict`.

Give back the plan the brief asks for, 60 lines or fewer, each claim with file and symbol.

## Plan, word for word

**Plan: the ready pass rebuilds the generated pages it checks (step `ready-rebuilds-generated-pages`)**

This needs two PRs. PR 1 runs the cheap checks first, so a miss refuses early. It can land now. PR 2 rebuilds the catalog and concept pages, and it waits on owner question Q1. Under today's rules only a commit that changes `docs/records.md` alone counts as page-only. A commit that rebuilds the catalog or a concept page would move the reviewed head and the relayed-yes head, so a fix verifier would be owed. Main is at 786db63f47.

**Premises**
1. brief: `--ready` rebuilds `docs/records.md` before its checks. HOLDS: `merge/merge.py` `draft_step` calls `rebuild_records` and then `run_ready_checks`.
2. brief: the catalog, concept and records pages are the generated pages a ready check refuses. HOLDS: one step, "Hook catalog check", runs `hook_catalog.py --check`, which checks all three (`lint/hook_catalog.py` `main`). No other ready check compares a file with generated output. `find_time_pinned --check` is a check for new findings, not for a generated page. The CI-only Map check (job `checks-rest`) is outside this step: unknown.
3. brief: reordering `merge.readyChecks` puts the cheap checks first. FAILS: `bin/ci-job` walks the named steps in workflow order and keeps running after a FAIL. `ready_job_groups` keeps only the order of the jobs. A two-phase run is needed.
4. brief: a miss then costs seconds. FAILS IN PART: the cheap phase measures about 2 min. The PR-body row lands about 40 s in.
5. brief: the rebuilt pages can take the page-only route. FAILS: `page_only` needs `files == [RECORDS_PAGE]`, and `page_is_generated` runs only `--records-only`. This is Q1.
6. Implied: generator output depends only on the tree. HOLDS for the catalog and records pages (`hook_catalog.py` docstring, "Sources, all read from the root"). FAILS for concept pages: write mode stamps the store tip of `origin/roadmap` and the last commit on HEAD that touched each member record. It refuses a shallow clone and record files with uncommitted changes (`_run_concepts`).
7. code: concept write mode (`commit = tip`) rewrites every page whose store commit is behind the tip, even when `--check` passes that page. A rebuild in the tool would then touch about 22 pages on almost every PR and cause open-PR clashes. A write mode that writes only stale pages is needed.
8. brief: a lane never commits `docs/records.md`. HOLDS: decision `records-index-at-merge` ("A lane never commits…"), and guard `records-page` in `hooks/guard.py`.
9. brief: the open-PR clash refuses today. HOLDS: `clash_verdict` reads `info["head"]` first. `cross_measure` counts a conflict on any path and has no exception for generated pages.
10. brief: decisions `lanes-run-no-full-ci-job` and `ready-mcp-mark-guard` hold the ready checks. HOLDS for the first (its paragraph "The ready checks"). The second only reads the printed line forms, so it changes only if a printed line changes.
11. owner, 23:38 and 23:40: rebuild in the tool, not a manual check, built now. HOLDS. No record holds these words yet.

**Generated pages** (check mode timed once each on this PC; write mode not measured, because it would write files)
- `docs/records.md`: `python3 lint/hook_catalog.py --records-only`, 2.2 s. Reads only the tree.
- `docs/catalog.md`: `python3 lint/hook_catalog.py` (it also writes the records page). About 14.8 s, worked out as 28.9 s for the full check minus 14.1 s for concepts. Reads only the tree.
- `docs/concepts/*.md`: `python3 lint/hook_catalog.py --concepts`, 14.1 s. Also reads `origin/roadmap` (`ruled_store.STORE_REF`) and git history. None of the three reads the PR body, GitHub or the clock.

**Ready check seconds**
Source: one log of a live ready pass on this PC, 23:41 to 23:46 today, read as the gaps between `=== verdict run` lines in workflow order.
- No test run (phase A): Code check 30, Glossary homes 3, Ruling kind 2, Rules and records 6, Silent undo 14, Comment narration 3, STE lint 15, Hook catalog 13, Record slug length 3, Cost line pins 2, Prompt rule-id 6, Mutant anchor census up to 28, `checks-3:Time-pinned` not measured. About 125 s in all.
- Test runs (phase B): Retired names 38, Skill model rows suite 25, Project-ops roles suite 44, Windows split guard 56, `checks-rest:project-ops scaffold` 7. About 170 s in all.

**PR 1: cheap checks first, refuse on the first miss**
- A1. `merge/merge.py` `pre_ready_rows`:
  - After the clash row, run phase A, one `ci_job_run` per job.
  - On any result that is not a pass, print `not run NAME: a cheaper ready check failed first` for each phase-B check and for `debt retire`, then return. This copies the existing clash branch.
  - Otherwise run phase B, then the debt check.
  - `run_ready_checks`, `fast_checks` (`bin/cheap-lints`) and `combine_train` (through `ready_job_groups`) keep their callers unchanged.
- A2. Which steps are phase A comes from Q2. For option (a), add the key's validation next to `readyDiffChecks` in the config check (`merge.py` about line 3214) and declare it in `.github/stamp.json`.
- Tests (decision `test-practices`: P12 extend before add, P2 red run through `bin/red-run`, P3 a red counts only for its named cause, P4 one cause per failure message):
  - Add rows to `ClashReadFirst` in `merge/test_ready_pass.py`: a phase-A fail makes 0 phase-B ci-job calls and prints the `not run` lines. Control: a phase-A pass runs phase B.
  - Re-point `test_six_cheap_checks_share_one_ci_job_start_and_read_no_github` (`merge/test_lane_lint.py:5206`): the checks job now starts twice, and still makes no `gh` call. This loosens a cost pin, so P9 applies. Cite the owner's 23:38 grant in the red-then-green commit.
- Records: decision `lanes-run-no-full-ci-job`, paragraph "The ready checks". Add one sentence on the two phases. Cost sentence: "one more ci-job start and one ci-scope.sh run, for a job that holds both kinds". Rewrite the `pre_ready_rows` docstring line "so they add no ci-job start".
- Done when: the new rows are red on the old code and green on the new code, and the merge check passes.

**PR 2: rebuild the catalog and concept pages (after Q1)**
- B1. `lint/hook_catalog.py` `_run_concepts` and `main`: add a write mode that writes only the pages `--check` finds stale. Test: extend the concept suite. Its file name is unknown, so find it first.
- B2. `merge/merge.py`: add one function next to `rebuild_records`, built on `run_records`. It runs the records generator, the catalog generator, then the stale-only concept write.
  - The result is one tool-made commit.
  - Add a `Drops-lines: docs/catalog.md` trailer. Silent undo already excuses concept pages (`concept_regenerated`) and the records page (`generated_page`), and `allowed` already reads that trailer, so silent undo accepts no new commit shape.
  - Called only from `draft_step`: default base, no claim, after `merge_base_in`. Not from `heal_page` or the ready confirm, because the step covers the ready pass only.
- B3. Q1 option (a):
  - `page_only` accepts a commit whose files all sit in a generated-page constant exported by `hook_catalog` (rule `building-allow-list-is-the-constant`).
  - `page_is_generated` proves the catalog and records pages byte for byte, and each concept page by `--concepts --check` at that commit.
  - The callers inherit it: `proven_head`, `relayed_head_holds`, `clean_merges_after`, `claim_only`, `head_under_claims`, `repair_shape`.
- Tests (P11: test the check on its rule's own cases, the allowed ones too):
  - Extend `test_the_generator_runs_in_the_merge_worktree_in_records_only_mode` (`test_merge.py:13455`). It is the cost test, and it pins the number of generator runs.
  - Add stale-catalog and stale-concept rows to `DraftReady`, tests at lines 31332 to 31389.
  - Add generated-page commit rows to `PageOnlyRecordCarry` (27478) and `test_a_relayed_yes_survives_a_page_only_rebuild_commit_on_the_claim_head` (12093). Add hand-edit controls in the form of the test at 27429.
- Records:
  - Decision `records-index-at-merge`: its `--ready` line says "rebuild the page"; widen it to the generated pages, and update the page-only definition.
  - Decision `merge-practices` M3: the "page-only commits" wording.
  - Cost sentence: per ready pass, about 15 s for the catalog and about 14 s for concepts. Per carried page commit, up to about 29 s of proof, against a 0.56 s median today (`claim_only` docstring).
- Done when: the rows are red on the old code and green on the new code, and a page that is still stale after the tool's own rebuild still fails "Hook catalog check" in `wt`.

**Risks**
- The proof on every merge walk costs about 50 times more per page commit.
- The concept write needs a full clone and the `origin/roadmap` ref. A shallow clone, for example in a cloud session, reads unknown and stops the pass.
- A concept page records a commit sha from the branch. If the repo squash-merges, CI cannot read that commit and reports unknown. The merge method is unknown.
- `ready_page_state` and its guard `records-page-ready` still judge only the records page.

**Clash case (brief item 4)**
Today the pass refuses on the clash row before any rebuild. A head that conflicts with main gets BEHIND from `holds_base`, and `merge_base_in` merges main only when the merge is clean. After the step nothing changes: the lane merges main first.

**Questions for the owner**
- Q1 (blocks PR 2): which commit form carries the catalog and concept rebuild?
  - (a) Widen `page_only` to the generated-page set, with a generator proof for each page. Recommended.
  - (b) A second commit form with its own proof. That is a duplicate home.
  - (c) A plain commit that owes a fix verifier.
  - (d) No push: refuse in seconds and name the command. Departs from: the owner's 23:38 words.
- Q2 (PR 1, not blocking): how does the tool know which checks are phase A?
  - (a) A new merge config key that lists them. Recommended, because it is explicit.
  - (b) Work it out from each step's `test_*.py` run line. That copies ci-job's suite reader into `merge.py`.
  - (c) Reuse `readyDiffChecks`. That key means something else.
  - Code check goes in phase A: it takes 30 s and runs no test.
- Q3 (not blocking): what happens to a clash that only touches generated pages?
  - (a) It still counts. Recommended, because no check then accepts more.
  - (b) It becomes a report line, and the merge rebuilds the pages over the main conflict. That extends ruling 22e (the records-page conflict repair) and practice M7 (rebuild a generated table, never merge it by union), so it is its own step.
- Q4: `--confirm` on a draft runs the same `draft_step` code, so both commands get the rebuild by default. The step text names `--ready` only, so confirm that.
