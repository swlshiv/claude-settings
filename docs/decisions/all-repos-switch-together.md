# Every child repo uses per-lane merge

## The ruling

Owner, 2026-12-16 21:01 CST, typed in chat: "the cutover shouldn't be at thing get rid of it all repos should be good ... its super stale get rid of it please". Meaning: the switch to per-lane merge is done in every repo. No record waits for it or speaks of it as future. Every child repo uses per-lane merge: each PR merges alone on its own green run, or joins a batch when the situation calls for one (decision `session-tiers`).

History: the switch was ruled for all child repos together on 2026-11-12 09:42 CST (Q1 a), and degen and home went first on 2026-11-13 22:13 CST (`own-degen-home-switch-now`). Git keeps the wording.

State: live in every child repo. The switch was act 4 of R42 part 2, the removal act (entry R42 of `docs/plans/restart-plan.md`).

- The merge tool is one shared script that every repo runs (`merge/merge.py`). It has one rule set, the same in every repo.
- Decision `uniform-over-variants` forbids one rule set per repo. The one rule set applies in every repo.
- Child repos read the stable branch (decision `stable-branch`) and fall back as decision `stable-fallback-warn` says.
- A red main follows decision `no-merge-onto-red-main` (a PR may merge onto a red main; UNKNOWN still refuses).

Why: act 4 changed the shared merge tool. Had the switch come first in one repo, child repos would have lost batching and got no stable branch or revert route. Refuter, 2026-11-11 22:58 CST, gap 3.

Kind: process
Home: docs/decisions/uniform-over-variants.md
