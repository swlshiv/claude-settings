# A lane that tells its parent by mail send still gets the report guard's lane refusal

- **What.** The waiting-page skill now tells a lane to send its question to its parent with `mail send`. The Stop report guard counts a send to the parent or the page writer only by `send_targets`, which reads `send_message` and `SendMessage` inputs. A `mail send` has no such target, so a lane that follows the skill is still refused with the lane reply when its Input Needed asks a pick or a yes/no.
- **Where.** `lint/report_guard.py` (the lane branch that builds `wanted` and tests `sends`, and `_turn_acks`); `lint/_transcript.py` `send_targets`, `sent_message`.
- **Decision.** session-messages (messages to and from sessions).
- **Retire.** `send_targets` (or a sibling beside it) reads the `--to` address of a successful Bash `mail send` as a target, with a red case first in `lint/test_report_guard.py`; the parent's address form (`cloud/session_<id>`) is matched to the lane record's parent id.
