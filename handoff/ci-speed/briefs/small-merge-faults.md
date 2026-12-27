# Lane `lane/small-merge-faults`: two faults that leave a pull request stuck

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

Two debts on main, each with its place, its decision and its retire line. Read both records whole.

1. **docs/debts/confirm-skips-draft-inside.md.** A pull request that merged inside another one can still read as a draft. `merge N --confirm` then takes the draft step and ends, so its after-merge steps never run. Seen twice on banchi. Fix the order in `merge/merge_confirm.py`, `confirm`: a merged pull request goes to the after-merge steps, whatever its draft flag reads. A pull request that is a draft and not merged keeps today's answer, word for word. Read what the draft step's exit code is, which the record leaves unread.
2. **docs/debts/close-reopen-leaves-red-check.md.** A draft that is closed and opened again leaves a red `cancel-on-close` check on its head, so `merge N --ready` refuses until a new head. The record names the root: `.github/scripts/cancel_closed_pr_runs.py` takes the draft path for a reopened draft with no return-to-draft event, raises a read error and exits 1. Fix the script, not the remedy text: a reopened draft is no close and no return to draft, so nothing is cancelled for it and the check is green. A read that truly failed stays red.

**Files.** merge/merge_confirm.py, .github/scripts/cancel_closed_pr_runs.py and the suites that cover them. Hands off merge/merge_ready_pass.py, merge_lane_lint.py and the review-read module (lane ready-rows-once edits them now), and the wake step and its poster (lane early-red-all).

**Records.** Retire both debts by their retire lines (delete the record with a `Retire-run:` cite, by the repo's own form for a closed debt), if each case the line names exists and passes. Say in the plan which form that is. Decisions named in the records change in place only where a sentence is false after the fix.

**Done when:** each case the two retire lines name is red on origin/main and green after; controls pass: a draft that is not merged, a real close, a real return to draft, a failed read.
