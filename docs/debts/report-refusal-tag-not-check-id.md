# A report refusal's closing tag names no check id

- **What.** Each refusal of `lint/report_guard.py` ends with ` (rule reports-order-of-labels)`. The guard.log ids of the checks (`pick`, `report-shape`, `model-name`) are not in the refusal text, so a `guard-outcome` claim uses the printed tag and lands in its own `--outcomes` row, apart from the check's refusals.
- **Where.** `_stop_hook` in `lint/report_guard.py`, where it joins the reasons; `check_id` gives the ids.
- **Decision.** `guard-remedy-not-to-owner` (what a report refusal says).
- **Retire.** The closing tag names the `check_id` of each joined reason. A test author first re-points the cases that pin the old tag (in the report guard, hand-off and rule audit suites). A case in `lint/test_report_guard_log.py` shows the tag names the logged ids.
