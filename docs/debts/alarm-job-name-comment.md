# A comment on a job's name line gives the cap alarm the wrong cap

- **What.** The cap reader keeps a trailing comment on a job's `name:` line as part of the name. A job named `lint (docs)  # note` with no cap, beside a capped `lint`, then borrows lint's cap: a 40-minute cancel wakes with cap 30, and a cap end at 10 minutes of a job capped at 10 is missed. Merge's verdict is unchanged. No workflow here has the form.
- **Where.** `actions/ci-alarm/clear_rule.py`, the name read in `job_caps` (the same file's `parse_jobs` strips the comment).
- **Decision.** `no-merge-onto-red-main` (the cap-end bullet). Found in review round 3 of the CI-alarm revival PR; net safety value was positive.
- **Retire.** `job_caps` strips a comment from a job name as `parse_jobs` does. Tests in `AlarmWakes` put a comment on a job's `name:` line, for the false wake and for the missed cap end.
