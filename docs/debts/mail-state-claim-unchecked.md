# A mail can say an act is done while the act still runs

- **What.** A session can send a git mail that says an act is done while the act still runs. On 2026-12-24 at 05:46 CST a mail said a pull request was back in the merge queue. Its `merge --confirm` was still running, and the pull request rejoined at 05:47. The receiving session found it by reading GitHub. No check compares a mail's claim with the act it names.
- **Where.** `mail send` (`bin/mail`, over `hooks/mail.py`).
- **Decision.** `claims-carry-backing` (a definitive prose claim carries its backing).
- **Retire.** Not built. It closes when `mail send` refuses a body that says an act is done while that act still runs, or that carries no read of the act's result. No runnable test file exists yet: `hooks/test_mail_claim.py`.

Seen: 2026-12-24 x1
