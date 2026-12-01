# The merge and dispatch guard families have no mutant target

**What.** `hooks/mutate_guard.py` has no mutant target for `hooks/guard_merge.py`. Per the ruling, the families `merge` and `dispatch-pr-head` score 0 mutants, so their guards carry no mutation proof. Not measured here. Some rows anchor text in `guard_merge.py` under target `guard` (`gh-root-flag`, the `records-page` rows). No row anchors the dispatch head check (`shell_hit`, `_dispatch_run_shown`). Mistake: Claude changes the dispatch head check and every suite stays green. Harm: a wrong refusal or allow of `gh workflow run` on an open PR's head goes unseen.

**Where.** `hooks/mutate_guard.py`: `TARGETS` has no `guard_merge` entry. `GUARD_MODULE_FAMILIES` has the row `"hooks/guard_merge.py": ["merge", "dispatch-pr-head"]`.

**Decision.** `dispatch-not-on-pr-head` (a dispatch run stays off an open PR's head; it defines rule `dispatch-pr-head`).

**Retire.** `hooks/test_mutate_ci.py`, with a case that is red while `merge` or `dispatch-pr-head` scores 0 mutants of `hooks/guard_merge.py`. The closing PR adds the target and at least one mutant per family. One of them breaks the in-progress refusal (decision `dispatch-not-on-pr-head`).

## Ruling

Sim Manager, 2026-12-01 02:44 CST: "file the missing mutant target for guard_merge.py as a debt in this PR."
