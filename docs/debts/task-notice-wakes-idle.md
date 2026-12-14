# A task notification wakes an idle session

- **What.** A task notification wakes a session that has nothing to do, and the session's turn is the one word "Waiting." The reply judge's waiting rule (`parallelism-keep-going`) flags such a turn, since it names no event. In the owner's count, 79 "Waiting." turns, 42 of them in one session (owner's plan, 00:22 CST Dec 13, 2026).
- **Where.** The wake, not the reply. The waiting rule in `hooks/reply_judge.py` notes each such turn.
- **Decision.** `reply-judge-samples-never-refuses`, the accepted limits of the notes.
- **Retire.** A change stops or answers the wake, so no such turn draws a waiting note, and a case in `hooks/test_reply_judge.py` shows it. The suite passes.

Seen: 2026-12-13 x79
