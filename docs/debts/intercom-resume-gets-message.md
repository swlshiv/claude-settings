# An unfiltered intercom message also reaches a resumed conversation

- **What.** An unfiltered `/intercom` message reaches a conversation that was resumed in a process that loaded at or before the due time. The load-time fallback counts any session whose mod loaded by then, so the resumed conversation gets it. Measured twice: a red-run probe on origin/main d827e54ed0 got 1 prompt, want 0 (round 1 review, 2026-12-18), and the round 2 fix check got 1 prompt on the groups head with an unfiltered seed. A filtered message never uses the fallback. Seen: 2026-12-18 x2
- **Where.** The load-time fallback in `deliverIntercom`, `mods/session-board/hooks/register.mjs`.
- **Decision.** `intercom` (who gets it).
- **Retire.** The owner rules whether a resumed conversation counts as a session open at the due time. If not, the fallback skips a resumed id, with a test that goes red first.
