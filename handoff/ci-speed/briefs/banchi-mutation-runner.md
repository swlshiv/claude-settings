# Lane `lane/banchi-mutation-runner`: the mutation report starts banchi's suites as banchi does, and two more test kinds count as a cover

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: origin/main. The evidence and the case list: briefs/guard-plan-H.md, plan and refuter. Where they differ, the refuter wins, and this brief wins over both. hooks/mutate_guard.py and hooks/mutate_shared.py are test content: only a test-author edits them (owner, item 447 a). So the test-author does every point here, and the builder's stage has the records only.

**1. The start of a suite (banchi's py part).** Twelve suites are red on the clean source, so the report says "0 of 10 planted edits caught" when the tool started them wrongly.
- In `BANCHI_MODULE_RUNNER`, before the first harness import: put the folder of `sys.executable` first in PATH, with no resolve of its link, and set `BANCHI_HARNESS` to "1", as banchi's Makefile does.
- The py part no longer skips `demo-assets`: `sparse_skip` is `["vendor"]`. Leave `_make_checkout` alone.
- Correct the comment above the runner that says T6 needs demo-assets.

**2. Two pick_only parts for banchi** (asked by banchi's cloud session, mail 516a85fb0b35), with the part `select` that the other banchi parts use:
- `browser`: tests `^app/tests/[^/]+\.spec\.ts$`
- `scripts`: tests `^scripts/([^/]*-selftest\.(py|sh)|docs_audit/selftest_[^/]+\.py)$`
banchi's picker prints those tests when the variable `BANCHI_SELECT` asks for them (read scripts/tests-for.py on origin/main in /home/user/swlshiv/banchi for its words and its form). A pick_only part covers a path and never runs in the replay, and it does not grow the totals of `shared` and `skip-any`. Prove on the clone that skills/ci-hygiene/pick_check.py now reports fewer `no-rule` paths, with the count before and after.

**Cases.** Plan H's list for point 1, less the two on a nested `sparse_skip`; for point 2 one case per part, red today.

**Proof on the real repo.** On a copy of the banchi clone in the scratchpad (never in the clone), run the tool with the lane's code, `--changed --limit 2`, on a change that selects some of the twelve suites. The suites read usable, and at least one planted edit is killed by an assert. Give the wall time. When this container lacks a package that the suites need, say which, and mark the proof unknown.

**Records.** decision mutation-report-scores-suites: the present-tense sentence on T6, and what the start sets. Keep the note `banchi-cli-identify-red-clean`: its cause is not proven to be the same.

The report names the order that the lead must keep: banchi's own list (whole T7 out when its groups are listed) changes before `stable` moves to this commit.

**A second gain of the `scripts` part** (mail 35db24669e47, 05:06 CST Dec 25, 2026): pick_check's planted-defect read gives `stale-case: 1f2ae134-stale-403-text` and `1f2ae134-stale-network-list`, "its catcher cannot be read", for `python3 scripts/pricearchive-selftest.py` and `scripts/archive-review-selftest.py`. `catchers` accepts only a suite in the profile's tests, and no part holds those yet. Prove on the clone that both lines go once the part is there.
