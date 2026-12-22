# The cut-list check misses a comprehension cut kept under a name

**What.** `lint/check_cut_lists.py` passes a list cut inside a comprehension when the comprehension is kept under a name and that name reaches a reader later, as in `lines = [f(r) for r in rows[:5]]` and then `"\n".join(lines)`. The same cut written directly in a print is flagged.

**Where.** `lint/check_cut_lists.py`. The live sites are `hooks/reply_judge.py` (`lines`, the route rows in the judge prompt) and `lint/ruled_store.py` (`entries`, the rulings not on main).

**Decision.** `cut-lists-end-with-total` (a list cut for a reader ends with its total).

**Retire.** The check follows a cut through a comprehension kept under a name, as it follows a cut kept by a plain assignment. `lint/test_check_cut_lists.py` holds a case that flags such a cut and fails on the current check.
