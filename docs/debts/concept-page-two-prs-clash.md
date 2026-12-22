# Two open PRs that rebuild one concept page refuse each other

**What.** The merge tool's ready run rebuilds a concept page's build stamp lines. Two open PRs that both rebuild one page then clash in `merge/merge_ready_pass.py` `clash_verdict`, so neither goes ready until the other merges. Seen 2026-12-13, and again on 2026-12-17: PR 4964 and PR 4958 on `docs/concepts/guards.md`. Restoring main's copy did not help, since the next ready run rebuilt the stamp. Seen: 2026-12-17 x2

**Where.** `merge/merge_ready_pass.py` `clash_verdict`, and the page rebuild that writes the "Built from store commit" and "Built from records commit" lines.

**Decision.** `records-index-at-merge` (the records index is built at merge).

**Retire.** A clash on lines that only the page rebuild writes no longer refuses a ready run. No runnable test shows this yet, so the closing PR names its test or cites a run with `Retire-run:`.
