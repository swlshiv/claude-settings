# The rule audit and selector suites run only on ready runs

**What.** The Rule audit fixture suite (job `checks-2`) and the Touched-test selector fixture suite (job `checks-3`) run only on a ready run. The `scope` job skips a draft pull request, and both jobs need `scope`, so a draft run never runs them. It bit twice on 2026-12-02. PR #4152 (status labels) went red on its ready run in `lint/test_rule_audit.py`, class `RefusalCiteRepoTests`, where two new Stops printed no decision cite (reported, not re-read). Its local ready pass had passed (reported). A second PR, #4157, needed a manual run. A local run of `lint/test_rule_audit.py` on origin/main 5469e922c passed in 33.9 s through verdict; the recorded 30.8 s did not reproduce. Source: Sim Manager, 09:39 CST Dec 2.

**Where.** `.github/workflows/checks.yml`: the draft skip in the `scope` job, and jobs `checks-2` and `checks-3`.

**Decision.** none. Owner question 16 (how much local checking before a ready mark) is open and sets the fix.

**Retire.** A new `lint/test_ready_run_suites.py`, written by the lane that closes this debt, expects `checks-2` and `checks-3` to run on a draft run. If question 16 picks a local check instead, the test expects that check to stand in for them. It closes once it passes on the fix's head.

Seen: 2026-12-02 x2
