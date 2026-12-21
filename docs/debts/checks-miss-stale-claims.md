# No failing check judges a prose claim about code

**What.** A decision sentence that says what code does can go stale, and no check that can fail judges it. Two checks judge parts of this, and neither can fail on a plain prose claim:
- STALE008 (`lint/stale_cites.py`) fails a value cite of a module-level literal only where the range changed or removed the value it quotes, or where an added line quotes a wrong value.
- The merge prose judge (`merge/merge_prose_judge.py`, `prose_judge_plan`, decision `claims-carry-backing`) reads a line only when the line cites a changed file or the range adds it. It reports only, after the merge has landed.

A sentence about code with no value cite, on a line the range neither adds nor cites a changed file on, is judged by no check that can fail. Incident: a round 2 review of PR 4682 found two wrong claims about cost in `pr-review-record` that no check flagged.

**Where.** `lint/stale_cites.py` (STALE008) and `merge/merge_prose_judge.py` (`prose_judge_plan`).

**Decision.** `record-cites-live-code`, a sentence about code cites a live name. Truth stays with the reviewer by that record.

**Retire.** Closed when the owner rules whether a sweep of untouched decision-record lines must judge code claims, and `lint/test_stale_cites.py` pins the ruled rule.
