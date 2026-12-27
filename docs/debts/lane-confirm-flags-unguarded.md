# A lane's confirm can carry the red-main flag

**What.** Nothing refuses a lane's `merge --confirm` the flag `--base-red-ok`. In a cloud session a lane's confirm runs on any ready pull request in claude-settings, whichever session opened it, and in another listed repo of the owner's on its own pull request alone (`lane_own_pr_refusal`). On a claude-settings pull request whose head is not its step's lane branch, it also runs `standing_refusal` (`lane_on_another_head`), which needs a passing review log past docs. Neither check reads this flag. On a local machine no code holds it to those repos or pull requests. I found no lane-role check beside that flag in `merge/merge.py` (only the closing-reason check). Mistake: a lane adds it to get past a refusal. Harm: the lane merges past an UNKNOWN main, with no owner in the loop. Reported 2026-11-15 (lane lane-merges-own-pr-code); not run.

**Where.** `merge/merge.py`, the confirm path of a lane-tagged session (`MERGE_ROLES`, `refuse_closing_reason`).

**Decision.** `no-merge-onto-red-main` (a PR may merge onto a red main; UNKNOWN still refuses, and `--base-red-ok` lifts only an UNKNOWN read).

**Retire.** A lane-tagged `--confirm` refuses that flag. A case in `merge/test_merge.py` runs it as a lane and expects a refusal, red without the guard.
