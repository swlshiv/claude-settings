# The close of the reopened-draft red check debt waits for a follow-up

- **What.** A draft that is closed and opened again, with no return to draft, no longer leaves a red `cancel-on-close` check on its head. This record stays until a follow-up pull request deletes it, because the Retire is read from the base.
- **Where.** `.github/scripts/cancel_closed_pr_runs.py`, `main` and `event_action`: with no return-to-draft event, a `reopened` event and the run started by a `closed` action, it cancels nothing and exits 0.
- **Decision.** `rerun-after-body-edit-guard` (a re-run after a body edit reads the old body; its remedy names a new commit, not a close and reopen). `lanes-run-no-full-ci-job` (a lane's proof of its change is its draft pull request's CI run). `ci-speed-no-time-targets` (step `ci-cancel-on-close`: a close or a return to draft cancels the pull request's unfinished runs).
- **Retire.** Delete this file. The case `lint/test_cancel_on_close.py::ScriptMain.test_a_closed_draft_that_was_opened_again_cancels_nothing_and_exits_zero` shows the fix.

Seen: 2026-12-25 x2
