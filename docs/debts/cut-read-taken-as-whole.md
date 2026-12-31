# A read that was cut off is taken as the whole

- **What.** Claude read a waiting-page item cut to its first 4500 characters and told the owner that his comment had no reply. The reply sat past the cut. In the same report it said a false line it had mailed was on the card, and no read showed it there.
- **Where.** A read through `head -c`, or any other cut, followed by a claim that something is absent. `lint/report_guard.py` does not judge that claim.
- **Decision.** `claims-carry-backing` (every definitive prose claim carries its backing).
- **Retire.** `lint/report_guard.py` refuses a "no reply" or "not there" claim whose only source is a cut read. Write its case first and see it red. Not yet written.

Seen: 2026-12-30 x1
