# A session restates another session's trace to the owner as fact

**What.** On 2026-12-12 a session told the owner, as fact, that an owner ask was "older than the next audit's window". No session had checked that claim, and it was false: the next audit's window held the ask.

**Where.** A session's report or question to the owner that quotes another session's trace. A premise in a handoff's `## Working premises` section carries its source kind and its `Checked` date.

**Decision.** `premise-format` (a premise is a statement, not a fact; its source kind says how far to trust it).

**Retire.** Not yet built. A check that refuses a report which gives another session's trace as fact with no `Checked` date and no source the session read. Write its test first, red on the current code.

Seen: 2026-12-12 x1
