# The all-jobs-passed action pins `@stable`

Kind: process
Home: lint/all_jobs_passed_rules.py

## The ruling

Typed in the Sim Manager's chat, Dec 3 2026:

- Owner, 09:29 CST, relayed by the Mac lane (mail 866f311efbf1), on the 40-hex pin demand: "agreed that is stale"
- Owner, 12:27 CST, on the option "68b: the lint accepts @stable only. Simplest rule, but no repo can freeze a copy, even during a bad stretch.": "approved"
- Owner, 12:27 CST, on the option "a full commit id (40 characters)": "this is not approved"
- Owner, 12:27 CST, on the option "a bad change on stable reaches every repo at once": "stable never gets bad changes though if my inteition is correct"

Prior ruling: R44 part 1, `docs/plans/restart-plan.md` line 730: child CI runs the actions from the stable branch.

Check: `lint/test_all_jobs_passed.py`, class `ActionPinForm`.
