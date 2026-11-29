# A review log posted in a form the merge tool cannot parse

- **What.** Review logs posted with findings after the CI line did not parse. On #2559, #2379, #2582 and #2378, triage posted findings after the CI line; merge --reviewed read #2559's as "does not parse", and the coordinator could not release it. Fixed by posting findings as plain comments, then clean logs (comments 6793608215, 6793609005, 6793609646, 6793610346); all four now parse. On Nov 28, three review logs posted without a `---` line before their findings were refused by `merge --fix-check` (PR 4043, PR 4038). Guard options: the merge tool refuses to print a log posted with appended text it cannot parse, or `--review-record` takes findings as an argument. The old note named a queued guard, step `record-post-refuses-prose`; no plan record on main names it.
- **Where.** `lint/report_guard.py`, `review_record_problem`.
- **Decision.** `pr-review-record` (the review log form and its done rules).
- **Retire.** A log posted without the `---` line, or with findings after the CI line, is refused. The cases live in `lint/test_report_guard_review.py`.
- **Reported.** Earlier incident on #2559 (date not in the old note). 2026-11-28, PR 4043 and PR 4038 (second sighting).

Seen: 2026-11-28 x2
