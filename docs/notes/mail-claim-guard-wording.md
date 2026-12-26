# The mail receipt guard reads wording, so some claims pass and some honest lines do not

Home: `mail_claim_problem` in `lint/report_guard.py` (decision `session-messages`, "Receipt"). Found by the round 2 review of PR 5907 (mail receipt), 2026-12-26; no incident. It judges only a turn with an untaken mail.

- Refused though honest: "The mail has not been sent.", "No acts are waiting for the coordinator.", "All tests passed for the lane."
- Passed though a claim: "Sent the report.", "Triage was told.", "The coordinator has my report."
