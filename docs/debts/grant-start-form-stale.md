# Lane start templates show the old Grant form

**What.** Several files show the lane start line as `Grant: <owner words>, <time>`. That form is right for a `create_session` start, which the relay rule does not judge. A `send_message` brief copied from these files is refused by rule `relay-grant-words`, because a relayed grant quotes the owner's exact words. Harm: a lane or coordinator hits one needless refusal when it copies the form.

**Where.**
- `docs/decisions/session-tiers.md`, line 88, the "Lane start and effort" entry.
- `docs/decisions/agent-model-cap.md`, line 163, "The lane effort pin".
- `skills/project-ops/templates/brief.md`, `brief-arbiter.md`, `brief-batch-runner.md`, `brief-consultant.md`, `brief-coordinator.md` and `brief-triage.md`, each line 1.
- `skills/project-ops/tests/test_brief_from_step.py`, line 46, the `GRANT` constant.

The rule itself sits in `hooks/guard_relay_grant.py`. The `create_session` form stays pinned by `tests/guard/s29666-rule9.py`, so that file keeps the old form.

**Decision.** relayed-grant-read-from-page (a relayed grant counts only when the receiver reads it from the page). Its "What a relay message carries" section sets the `send_message` form.

**Retire.** Closed when each place above names both starts: the quoted form, `Grant: "<exact words>" (owner, <time>) covers <act>`, for a `send_message` start, and `Grant: <owner words>, <time>` for a `create_session` start. `hooks/test_guard.py` shows it closed: a case in family `relay-grant-words` that reads the templates, red on the current text first.
