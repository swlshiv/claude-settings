# A queued relay message can make an owner turn a relay turn

**What.** The one-line relay check reads a turn's first message. A task notice or peer note queued mid-turn, after the owner's prompt and a tool call, becomes that first message. So an owner turn with a background agent is judged as a relay turn. A three-line reply is blocked with "this turn began with a peer note". Harm: one extra rewrite after a reply the owner already read.

**Where.** `lint/report_guard.py`, the one-line relay check (rule `output-tracking-turn-one-line`). Its call to `relay_reply_problem` passes `last_incoming_index(..., queued=True)` (about line 4408). `lint/_transcript.py`, `last_incoming_index`, its `queued` argument (about line 419).

**Decision.** `guard-remedy-not-to-owner` (its section "One-line relay guard", which holds rule `output-tracking-turn-one-line`).

**Retire.** A fix that counts a queued relay message only when the unqueued turn start is already a relay frame. `lint/test_report_guard_relay.py` shows it closed.
