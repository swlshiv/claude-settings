# The pull request template does not say to read before a `Rules checked` line

- **What.** `.github/pull_request_template.md` tells a session to paste one `Rules checked: <record> — no change` line per record. It does not say to read the record and the sentence first. Lane plain-writing-mandate added such lines by script, unread, to pull request 6195 on 2026-12-31.
- **Where.** `.github/pull_request_template.md`; `lint/compliance_probes.py` (`aligned`).
- **Decision.** `child-cites-not-copies` (the records and rules check).
- **Retire.** The template says a line is written only after the pair is read. No test reads what a session read, so the close needs a `Retire-run:` cite.
