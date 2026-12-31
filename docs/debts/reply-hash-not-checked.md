# No check reads a commit hash that a reply names

- **What.** A reply can name a commit hash that does not exist. Lane plain-writing-mandate did so on 2026-12-31 (`d8ee1c4d9f`) and corrected it in its next message.
- **Where.** `lint/report_guard.py`.
- **Decision.** `none`.
- **Retire.** A Stop check refuses a reply whose named commit hash git cannot read in the session's checkout. A case in `lint/test_report_guard.py` shows it red. Roadmap step `agent-report-shas-resolve` covers agent reports only.
