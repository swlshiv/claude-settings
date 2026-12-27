# Lane `lane/ready-checks-at-merge`: in a repo with CI off, the lane lint runs the repo's ready checks too

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: origin/main. Source: the q_max session, 03:36 CST Dec 25, 2026 (compassdc/q_max#39), and q_max's debt gate-skips-hub-changes. The plan and its refutation, with file and line: /tmp/claude-0/-home-user/29cebc79-fe29-5069-be46-6547e6361bc4/tasks/wiijvl1ya.output (JSON, `result.p` and `result.r`). Where they differ, the refuter wins, and this brief wins over both.

**The gap, proved from the code.** In a repo whose `merge.requiredChecks` is "none", `merge N --confirm` asks for one thing: a lane-lint PASS on the live head. Lane lint runs no test row of `merge.readyChecks`. Only the draft-to-ready step runs them. So a commit pushed after the ready mark, a pull request opened as not a draft, and a ready mark set by hand each merge with no test. In q_max a push to main deploys and migrates production.

**The ruling that shapes the fix.** Decision private-repos-no-ci: "The one gate under "none" is a lane-lint PASS on the live head" (owner pick, page item 1025 b, 2026-12-07 20:12 CST). So `--confirm` gets no gate of its own and runs no test. What earns the PASS changes. Decision lanes-run-no-full-ci-job allows a lane's lint to run the suites that its change touches.

**1. merge/merge_lane_lint.py, `lane_lint`.** When the target is a pull request, the lint state is "pass", the base's `requiredChecks` is "none" and its `readyChecks` is not empty, run them through the existing `run_ready_checks` in the lint tree, after the touched tests. A FAIL or an unknown means no PASS and no comment, and `--lint-unknown-ok` does not lift it. The output must hold no line that matches READY_PASS_FMT, since the ready guard reads that as a whole ready pass. The refusal ends with the lane-lint remedy, not with "stays a draft". A row that `--lint` ran a moment ago (q_max `Code check`, degen `STE lint`) runs once, not twice.

**2. The comment says that they ran.** One line, `Ready checks: PASS`, all or nothing, only when point 1 ran them and each passed or was skipped by the repo's own scope rule. Under "none" with `readyChecks` declared, a PASS without that line does not count. Put that filter in one helper that every reader calls: lint_verdict, the carried head, the replaced source, merge/merge_pr_ledger.py and merge/merge_audit_prs.py. Every other repo gets today's comment byte for byte.

**3. No double run at `--ready`.** Under "none", a head whose PASS holds the line runs only the rows that read the pull request's body (DRAFT_READY_NOT_READ). The printed source is the lane-lint PASS on that head, never "the draft run on GitHub", on each base.

**Cases.** The plan's list. First red: a ready pull request, "none", `readyChecks` ["Unit tests"], lint passes, "Unit tests" fails: today a PASS is posted.
Controls: "first-proof" and a check list run no ready row in lane lint; "none" with no readyChecks (home, joyous) keeps today's text; a clean merge of main on top still carries the PASS. Run the older "none" cases of merge/test_merge.py by class too (note changed-check-skips-siblings).

**Records.** decisions private-repos-no-ci and lanes-run-no-full-ci-job, item 8 of actions/stamp/README.md, the "none" lines of skill ci-hygiene. State the cost: one run of the ready rows for each head that is linted, in q_max, degen and ios-adblock; the time on a normal change is unmeasured until the lead measures it before the merge. Say that open PASS comments in those repos stop counting once.

**Also, two small texts:**
- skills/ci-hygiene/snippets.md says that the hang-shell download was measured only for an `if:` expression that reads false. zizmor refuses that form in a child (audit `obfuscation`). Look in a child's run log, read only (compassdc/q_max or swlshiv/banchi), for a step with the literal `if: false`; say what was seen, or that it is unmeasured and why a child uses it.
- The compliance row `silent-undo` asks for its verdicts in a decision record. A child may rule that one-time acts stay out of its decisions (q_max D-570). The row takes a note in the child's notes folder too, for every repo alike.
