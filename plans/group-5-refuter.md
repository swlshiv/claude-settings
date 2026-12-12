**Verdict: HOLDS WITH CHANGES (revise).** No premise that changes the acts fails. Lane B is missing three acts, and two lines in the plan are wrong.

**Extra parts in my brief and inputs.** The brief gave file paths, not word-for-word text. Its verdict labels differ from my role's labels (HOLDS WITH CHANGES = revise). The plan carries a planner-process "Deviations" section (its fetch, the Banchi read, the advisor rate limit). I judged the plan without that section.

**Premises (checked at 6ada05f809):**
- P1 holds: `bin/cheap-lints:60-62` and `lint/test_cheap_lints.py:162`. But the decision cite is off: the sentence "A repo with no list runs no ready check" is at `docs/decisions/lanes-run-no-full-ci-job.md:57`, not line 50.
- P2 holds as the plan states it: commit e0f303130e ("Add Code check to the ready checks") is real, `.github/stamp.json:10` lists it, and `actions/code-check/code_check.py:224` runs ruff.
- P3: unknown (I made no gh call). Local branch `origin/lane-lint-pinned-trees` touches no `bin/cheap-lints`, which fits the plan.
- P4 and P5 hold: `bin/ci-job:24-30`, `:170`, `:407`, `:1193`, `:1276`. Lane lint runs job `checks` (`merge/merge.py:4231`), which holds the Rule audit fixture suite (`.github/workflows/checks.yml:328-330`).
- P6 holds: the claim commit 72ca11b80 edits two test files. `actions/stamp/stamp.mjs:932-936` runs the repo's `regenerate` command after a claim, and Banchi's `regenerate` has no map-fix.
- P7 holds: `merge/merge.py:2427-2429` writes only Record-claim and Verified. `lint/check_red_run.py:122` judges added test lines. The claim is pushed to the PR branch (`merge/merge.py:5986-5989`).
- P8 holds by branch read: `origin/lint-runs-ci-python` sits on `origin/lint-runs-listed-suites`. The branch-to-PR mapping is unknown without gh.

**Gaps (acts the task needs that the plan omits):**
1. **Lane B cost line.** Both earlier ready-check adds also edited the cost docstring of `pre_ready_rows` in `merge/merge.py` (commits e0f303130e and f7a550f1f2, 2 files each). Lane B lists only `stamp.json`. So "Lanes A and B share no file" fails: both touch `merge/merge.py`. The regions differ, so they can still run in parallel.
2. **Lane B red test.** The repo's pattern is a checked-in case in class `PreReadyDeclared` (`merge/test_lane_lint.py:5208`), like the Code check case near :5231. The plan's planted-break run on a scratch branch is a manual measurement, not a red test the repo keeps. Keep it as the cost and behaviour proof, and add the case.
3. **Lane B record.** The Code check add got a Mistake/Harm/Cost paragraph at `lanes-run-no-full-ci-job.md:61`. Lane B needs the same: mistake PR 3858, harm a 40-minute CI run. The "Rules and records move together" check may also demand it.
4. **Lane B review.** Adding a ready step changes a check's verdict, so rule `roles-solo-reviews-logic-diffs-only` requires a reviewer. The plan's "skip review if…" hedge should go.
5. **Lane A test home.** Put the case in class `VerifiedLine` (`merge/test_merge.py:29780`), which already tests the claim commit's trailers, not near :2520.
6. **Unassigned skill edit.** Q1's recommended one-line edit to `skills/plain-english-map/SKILL.md` is in no lane.
7. **Items dropped without a reason.** Gripe 113 holds four items the plan never names:
   - the macOS-only-job run before merge (gripe W);
   - the MCP pin case (`claude-settings-gripes.md:117`);
   - the pin-move branch `ci-python-pin-315`;
   - gripe 230's "a ready pass that runs nothing refuses or warns loudly" (ruled out at `lanes-run-no-full-ci-job.md:57`; say so).

   Name each as moved or dropped, with its reason.

**Risk the plan understates.** PR 3871's branch inserts a `lintSuites` line right after `.github/stamp.json:10`, and Lane B edits line 10. A merge of main will likely conflict, not merge clean.

**Simpler route.** None better for Lane A. A `Record-claim` exemption in `lint/check_red_run.py` would add a second exempt path; the trailer is cheaper. For Lane B, lane lint already runs the suite. Dropping Lane B gives up the local ready-run catch for sessions that never run lane lint. Keep it.

Files: `/Users/shivinate/Developer/claude-settings/merge/merge.py`, `/Users/shivinate/Developer/claude-settings/merge/test_lane_lint.py`, `/Users/shivinate/Developer/claude-settings/merge/test_merge.py`, `/Users/shivinate/Developer/claude-settings/docs/decisions/lanes-run-no-full-ci-job.md`, `/Users/shivinate/Developer/claude-settings/.github/stamp.json`