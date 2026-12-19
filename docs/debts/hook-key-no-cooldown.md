# The hook key list keeps no cooldown, so a dead key is tried first on every call

- **What.** A key at its monthly budget fails every call with a limit error, and the list keeps no state, so each call pays one failed child start before the next key runs. A key at its budget is normal work for this owner, who sets each key's budget on the Anthropic Console. The cost lasts until the owner fixes or drops that key.
- **Where.** `hooks/decision_watch.py`: `_run_model` and `_hook_keys`.
- **Decision.** `reply-judge-samples-never-refuses` (the model call, several keys that fall through, no cooldown).
- **Retire.** A cooldown that skips a key after a limit failure, with a case that shows the skip: `hooks/test_decision_watch.py`.

Seen: 2026-12-17 x1
