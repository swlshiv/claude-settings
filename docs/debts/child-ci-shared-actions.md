# No child repo calls the shared queue-scope action yet

**What.** `actions/queue-scope` (PR #5450, merged) holds the merge queue rule read. It has one output: does this base have a merge queue. No child holds code that asks that question, and no child repo calls the action yet. Only joyous has a `.github/scripts/ci-scope.sh`, and it holds no draft or queue code. Children skip drafts with `if:` lines in their own workflow files. Not every child does: tile-windows skips drafts in `ci.yml`, and rea, shiv-mac and sillage have no draft skip in `checks.yml`. Banchi's pilot comes first. The merge tools run a lone copy of `ci-scope.sh` (`merge/combine_train.py`, `merge/merge.py` `--express`), so that script cannot depend on a file beside it. Roadmap step `test-map-design` names the ruling that asks for this work (`own-child-repos-copy-test-split`, 2026-12-23 01:56 CST). The ruling asks that children copy the split of tests. It does not ask for this shared action.

**Where.** `.github/scripts/ci-scope.sh` in this repo, and `actions/`.

**Decision.** `shared-savings-mandate` (one shared home for each job across the owner's repos).

**Record.** `child-ci-split` (how a child splits its CI between draft, ready and merge queue runs). Only pull request A changes this debt's action. Pull request C builds another shared action. B and D are banchi changes.

**Retire.** Closed when the `queue-scope` action is in `actions/` and banchi calls it. No test file yet.
