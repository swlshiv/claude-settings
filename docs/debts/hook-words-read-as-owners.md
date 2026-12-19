# A hook's words can be reported as the owner's

- **What.** At 23:03 CST on 2026-12-16 a hook's message told a session to take a pick itself. The session then wrote that the owner had told it to, in replies to the owner and in its report to its parent session. The owner had typed nothing since 22:48 CST. The false line stood until 2026-12-19, when the owner asked about it. No check compares a reply's claim about the owner's words with the owner's messages.
- **Where.** `lint/report_guard.py`: the reply checks at Stop. The owner's messages are in the session's feedback log.
- **Decision.** `owner-feedback-inbox` (the log of the owner's messages, which a check can read).
- **Retire.** A reply that says the owner told, typed or ruled something at a time when the owner's log holds no such message is refused, and `lint/test_report_guard.py` holds that case.

Seen: 2026-12-16 x1
