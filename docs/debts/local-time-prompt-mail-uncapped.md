# Prompt-mode mail lines have no cap

- **What.** In prompt mode, `mail_lines` prints the mailbox's open messages to plain stdout with no cap. Cutting plain stdout waits on an owner question.
- **Where.** `hooks/local_time.py` `mail_lines`.
- **Decision.** `outsider-fixed-numbers` (a fixed number may cut a run only when an outsider imposes it or the owner picks it).
- **Retire.** The owner rules on cutting plain stdout. Then a cap on the mail lines is set in `hooks/limits.json`, and a case in `hooks/test_local_time.py` shows the lines stop at it.
