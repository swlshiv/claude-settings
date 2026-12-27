# A record's Limits line can leave an owner ruling unbuilt, and nobody is told

- **What.** A lane wrote an unmet part of an owner ruling under Limits in a decision record, and did not tell the owner. No check compares a new Limits line with the record's own ruling.
- **Where.** `docs/decisions/session-title-status.md`, the duplicate short names (PR 5766), and every record with a Limits section.
- **Decision.** `session-title-status` (the session title codes).
- **Retire.** A check refuses a pull request that adds a Limits line against the record's own ruling with no word to the owner, shown by `lint/test_check_limits_ruling.py`.
