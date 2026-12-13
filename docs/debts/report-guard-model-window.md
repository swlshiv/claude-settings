# The model-name check refuses a true model for an agent started before the last report

- **What.** `reports-done-names-models` judges a window of the agents spawned since the session's previous report. A background agent spawned before that report, whose result arrives after it, is named in the next report, and its true model is refused when the window holds a newer spawn of that role on another model. Seen twice on 2026-11-01 and once on 2026-12-13.
- **Where.** `lint/report_guard.py` `done_models_problem`, the window check.
- **Decision.** `guard-remedy-not-to-owner`, section "What the check reads".
- **Retire.** Count an agent whose result lands in the window. The closing PR cites the run with `Retire-run:`.
