# A renamed CI step refuses with the wrong remedy for a marked copy

**What.** When a CI step is renamed, the refusal for a marked copy of a list names the wrong remedy. A session that follows it does not fix the copy.

**Where.** `lint/check_copied_lists.py`, the refusal text for a marked copy.

**Decision.** `copied-lists-fail`, the copied-lists check.

**Retire.** The refusal for a renamed step names the right remedy. The case that shows it is in `lint/test_check_copied_lists.py`.

Seen: 2026-12-12 x1
