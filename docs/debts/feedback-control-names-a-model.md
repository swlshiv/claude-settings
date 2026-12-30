# A control prompt that names a model makes the hook print a model grant

- **What.** The control case `case_typed_text_around_a_paste_is_filed` in `hooks/test_feedback_inbox.py` is red on origin/main `0ee52f700d`. It is red with the session's `CLAUDE_CODE_SESSION_ID` and every `CLAUDE_CODE_REMOTE*` variable unset, and also with every `CLAUDE*` and `CCR*` variable unset. So the cloud variables are not the cause. The first prompt, `send opus now <pasted_content ...>`, names a model. `hooks/local_time.py` reads it as a model grant and prints the grant line, "Model override: ... until 17:28 CST", where `ran_central` expects one Central line. Measured 2026-12-30, run under `red-run`. Unchecked: whether that run wrote the grant into a real config folder, or only into the case's temporary one.
- **Where.** `TYPED_TEXT_AROUND_PASTE` in `hooks/test_feedback_inbox.py` (its first pair), and `override_line` in `hooks/local_time.py`.
- **Decision.** none.
- **Retire.** Re-point the first prompt to words that name no model, or make the case expect the grant line for that prompt. Either way the case goes green. A case in `hooks/test_feedback_inbox.py` shows it closed.
