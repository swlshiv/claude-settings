# protect.py without --queue can overwrite the queue ruleset

**What.** Without `--queue`, `protect.py` takes the first branch ruleset whose include names the branch as the one to update. That can be the queue-only ruleset `<branch>-merge-queue`. It holds the merge_queue rule and the rollup pinned to GitHub Actions (app 15368), and no bypass actor. A run with `--confirm` then PUTs the ruled body over it. The PUT drops the app pin and adds the deletion and non_fast_forward rules and the Admin pull-request bypass. The preview names the added rules and the bypass, but not the lost pin, because `differences` compares check names only. Banchi (ruleset 30291961) and mailaudit (ruleset 30304656) hold such queue-only rulesets now, per the PR #5427 review. Not read live in this change.

**Where.** `skills/project-ops/scripts/protect.py`. In `main`, the loop that sets `held` takes the first match, and the no-`--queue` path has no test for a queue rule. `differences` compares only check names. `ruled_body` writes the check with no `integration_id`.

**Decision.** `main-branch-protection`. Its queue form is its own ruleset, pinned to app 15368 (its "Queue form" line). The overwrite removes that form.

**Retire.** A case in `skills/project-ops/tests/test_scaffold.py::Protect` shows that a run without `--queue` never PUTs over a ruleset that holds a merge_queue rule, and that the preview names a dropped app pin. The case is still to add.
