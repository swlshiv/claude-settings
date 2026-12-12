# An owner ask has no tracked home that stays open

**What.** An owner ask is something the owner asks for in chat that is neither an answer to a question nor a grant. In every session in every repo, not only design work, such an ask has no tracked home that stays open. The feedback log (decision owner-feedback-inbox, which sends owner feedback to a log before the turn ends) takes `handoff` as the home of a `standing` item only. A `task` or `ruling` homed to `handoff` is refused. The handoff is rewritten whole at each checkpoint (glossary `handoff`), so a standing item there is not a durable home. No later reader sees open asks: a brief for a designer or builder and a landing report do not read the log's open items. So asks drop silently. A lone message of one or two plain lines needs no item at all (owner-feedback-inbox, Burst), so a short ask never gets a home. Incidents: the owner's 2026-12-11 14:24 CST ask ("question options as rows rather than the columns we run now") and his 2026-12-11 14:35 CST ruling that Triage's latest reply stays expanded were both missed by the card mockup. Seen 2026-12-12.

Owed, not designed: every ask gets a tracked home the same turn and stays open until it ships or the owner drops it. `handoff` stops being a home for asks. Whoever briefs or lands work in that area reads the open asks.

**Where.** `hooks/feedback_guard.py`, the Stop check. Its `KIND_WORDS` maps `standing` to `handoff`. Its `HOME_KINDS` lets a `task` home name only the `todo`, `debts` or `notes` layout paths. Its `problems` checks that each open `standing` id appears in the handoff. `skills/project-ops/scripts/brief_from_step.py` (behind `bin/brief`) reads no feedback log, by grep (2026-12-12). `lint/report_guard.py` reads only the Stop hook's feedback record, by grep (2026-12-12). No code reads the log's open items for a brief or a landing report.

**Decision.** owner-feedback-inbox (owner feedback goes to a log before the turn ends).

**Retire.** Closed when `hooks/test_feedback_inbox.py` has cases that fail on main and pass after the fix. They show that a short lone ask, as well as a burst, gets a home outside `handoff` the same turn, and that the ask stays open at the next Stop until it ships or the owner drops it. The brief and landing-report part has no test file yet. The design names one.

Seen: 2026-12-12 x1

## Ruling

Owner ruling, 2026-12-12 15:29 CST, the owner's words: "ther'es probably a larger concept point here than how narrowly you thought of this that ought to be applied, and i do agree that debt / guard ought tob e made/filed".

It covers filing this debt and a guard for the same gap. It does not cover the mechanism's design or the guard's build.
