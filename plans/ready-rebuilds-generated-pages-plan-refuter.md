# Refuter verdict: the ready pass rebuilds the generated pages it checks

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-rebuilds-generated-pages-for-refuter.md

## Plan, word for word

**Verdict: `revise`**

The plan reaches the outcome. But one proof fails, one recommended option breaks a limit in the brief without saying so, and PR 1 reaches beyond the ready pass.

**Extra parts:** none. The file holds the brief, the planner's one-line dispatch and the plan. The dispatch names `ready-rebuilds-generated-pages-brief.md`, and I judged the brief text embedded in this file. Line numbers are from main at 786db63f47.

**Premises that fail or change acts**

1. **B3 proof of concept pages fails.** `render_concept` copies every byte outside the block markers from the page itself (`lint/hook_catalog.py:1088-1089`, `:1109`). So `--concepts --check` at a commit passes a hand edit to a concept page's prose or `## Members` list. Under Q1(a), that hand edit would then count as a page-only commit and carry the review and the relayed yes.
   - The repo already proves concept pages in `concept_regenerated` (`lint/check_silent_undo.py:1085`). It checks the text outside the block, that the recorded commits descend from the old ones, and the render.
   - A page-only proof needs the bytes outside the block to equal the parent's, plus that render. Extend that home. Do not use `--check`.
2. **Q1(a) breaks Limit 1, and the plan does not say so.** Widening `page_only` (`merge/merge.py:2544`) makes `claim_only`, `relayed_head_holds`, `clean_merges_after`, `head_under_claims` and the other callers accept more commit shapes. It also changes what "page-only commit" means in the owner's relayed-yes grant in `.claude/CLAUDE.md`. Q1 must say that (a) lifts "No check may accept more" and widens a standing grant, so it needs the owner's word, not a pick.
3. **A1 is not limited to the ready pass.** `pre_ready_rows` is also called by `bin/cheap-lints:102` (with no `pre`) and by `fast_checks` (`merge.py:6245`). Their calls stay the same, but they would start stopping after phase A and printing `not run` for phase B. The brief says "changes the ready pass only". Put the split on the `run_ready_checks` / `draft_step` path, or gate it on `pre`.
4. **"PR 1 can land now" fails under Q2(a).** Decision `config-lands-after-its-reader` (line 8) says a new config key lands in a second PR, after `stable` holds the code that reads it. So Q2(a) turns PR 1 into two PRs.
5. **The cost-pin re-point cites the wrong grant.** The owner's 23:38 words approve the rebuild, not a second ci-job start (rule `outcomes-grant-covers-named-act`). Cite the step text, or ask.
6. **Clash answer (brief item 4) mixes up two cases.** Incident 4257 clashed with an open PR (4262), not with main, so "the lane merges main first" does not clear it.
   - Today `clash_verdict` reads `info["head"]`, the head before the rebuild (`merge.py:5974`), and refuses before any ci-job run.
   - After the step the same refusal stands. The remedy is to wait for the other PR to merge, then merge main.

**Premises the code settles**
- Premise 3 holds. `bin/ci-job` walks the steps in workflow order, filters by `--step`, and keeps going after a FAIL (main loop near line 1815; `--step` runs stay serial, line 153).
- The squash risk does not apply. `merge.method` is `merge` in `.github/stamp.json`, and main's log shows merge commits. Drop that risk.
- The concept test suite is `lint/test_hook_catalog.py`, which the plan left as unknown.
- Premise 2's unknown is now known: there is one more generated-page check, `Map check` (`bash .github/scripts/map-check.sh`, job `checks-rest`, `.github/workflows/checks.yml:1407`). Brief item 1 names CI steps too, so the plan must say whether the map is in or out. Whether its output depends only on the tree is unknown.

**Simpler routes**
- **Phase split:** `bin/ci-job` already tags each step's kind (`kind[...]`, `suites[...]`, near lines 1744 and 1834). A ci-job option that runs the named non-suite steps first and stops before the suites on a FAIL gives:
  - one place that decides which steps are suites
  - no new config key, so no second config PR
  - nothing copied into `merge.py`
  - It gives up an explicit list per repo. Unknown: how ci-job tags `Retired names` (`lint/test_retired_names.py`) and `Windows split guard` (`lint/test_windows_split.py`). Both are scans of the tree with `test_` names, so Q2(b) would misplace them too.
- **Proof cost:** prove only the generators for the files a page commit touches. A records-only commit then keeps today's 0.56 s instead of costing about 50 times more on every walk of the merge history.
- **PR split:** the catalog is fully generated and depends only on the tree, so adding it to `page_only` with a byte-for-byte proof is a narrow change. Concept pages bring the hard parts: the `origin/roadmap` ref, prose outside the block, and shallow clones. The catalog could land apart from the concept pages.

**Gaps**
- The plan is about 84 lines. The brief asked for 60 or fewer.
- Q1 must name the standing-grant change and the Limit 1 lift (item 2 above).
- Tests must cover `bin/cheap-lints` and `--fast-checks` behaving as before, if the split stays in `pre_ready_rows`.

Files:
- `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_silent_undo.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\bin\ci-job`
- `C:\Users\ShivamSemwal\Clones\claude-settings\bin\cheap-lints`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\config-lands-after-its-reader.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\checks.yml`
