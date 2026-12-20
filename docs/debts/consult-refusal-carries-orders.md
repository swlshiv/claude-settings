# Consult refusal carries orders

- **What.** The consult Stop refusal puts `CONSULT_REMEDY` inside its owner line, and that text gives the session orders ("Read the report, cite the refuter's agent id ..."). Decision `guard-remedy-not-to-owner` says a refusal holds facts only. `session_wording` flags the built text on "Read the report,". Measured at origin/main 91a427a67c5 by calling `report_guard.session_wording` on the text that `consult_problem` builds; the Stop hook was not run.
- **Where.** `consult_problem` in lint/report_guard.py (read lint/report_guard.py consult_problem), which passes `CONSULT_REMEDY` from hooks/guard_search_claim.py (read hooks/guard_search_claim.py consult_refusal).
- **Decision.** `guard-remedy-not-to-owner` (a refusal holds facts only; its steps live in the record under the check's heading).
- **Retire.** Red, then green: a case in `lint/test_report_guard_remedy.py::RemedyReasons` that runs the consult refusal through case 1a. The fix is open: keep the steps in the record and reword the text as facts, or accept the orders. The owner chooses.
