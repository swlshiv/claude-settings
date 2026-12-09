# Fresh review after round 3 has no accepted form once round 2 passes

- **What.** A head that moved after round 3 owes a fresh full review. Once round 2 passes, the merge tool refuses `[1, 2 PASS, 3]` and `[1, 2 PASS]`, and the restart remedy, a repost with `--fix-check`, is refused for a round-3 record as "already holds a round 3"; a bare `--fix-check` record is accepted there, though the decision says the fresh review has no `Fix check` line.
- **Where.** `round_three_refusal` and `restart_remedies` in `merge/merge.py` (~:7565 and ~:7783 on `stable`), and the restart refusal in the record path (~:9910).
- **Decision.** `pr-review-record` (the review record form, and the fresh full review a changed head owes after round 3).
- **Retire.** A case in `merge/test_merge.py` shows that a changed head after round 3 has an accepted record form that matches the decision, and that the remedy the refusal prints is accepted when posted.
