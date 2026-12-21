# A note's claim about the code is judged only after it merges

- **What.** A lane can merge a note that says a check is missing when it exists. The merge tool's prose judge reads it only after the merge, and only warns.
- **Where.** `merge/merge.py`, the after-merge prose judge; the ready checks judge no note claim.
- **Decision.** `claims-carry-backing` (a claim carries its backing).
- **Retire.** `merge/test_merge.py`, with a case where a ready check judges a new note's claim about the code.

Seen: 2026-12-20 x1
