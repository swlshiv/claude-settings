# An agent sender's payload may not carry the session transcript

- **What.** The reply pass reads the payload's `transcript_path`. A payload from an agent may not carry the session's transcript, so a real reply from an agent could still reach the wording judge. Unmeasured.
- **Where.** `hooks/sendmessage_state.py`, `reply_target`.
- **Decision.** `haiku-prompt-hooks` (the SendMessage wording judge; a reply passes with no judge call).
- **Retire.** A measured agent-sender payload shows its `transcript_path`, and a case in `hooks/test_sendmessage_state.py` passes a reply built from that shape.
