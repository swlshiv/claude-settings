# kept growth stale base

**What.** A branch behind main fails the local "Kept growth suite" lint when main has since dropped KEPT pairs in `lint/test_ruled_store.py`: the pairs still on the branch read as additions against `origin/main`. Example: on 2026-12-20 the queue family branch, which changes none of them, named eight such pairs.

**Where.** `lint/test_ruled_store.py --base origin/main`, which `bin/cheap-lints --diff origin/main` runs: it compares the branch's KEPT list with the tip of the base, not with the merge base.

**Decision.** merge-needs-current-base.

**Retire.** A case in `lint/test_ruled_store.py` fails while a branch that adds no KEPT pair, cut before a base that dropped one, reads as KEPT growth.

Seen: 2026-12-20 x2
