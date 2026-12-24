# The merge preview says the head's checks are green without a read

- **What.** `merge <pr>` with no `--confirm` prints a "head checks" line. In a repo whose `merge.requiredChecks` is "first-proof" or "none", that line says "green" and reads no check. claude-settings uses "first-proof", so its preview says "green" for a head whose checks are red or pending. `--confirm` reads the head's checks under "first-proof", so it still refuses that head.
- **Where.** `merge/merge_confirm.py` `preview`, which calls `head_state` without `needs_proof`. `merge/merge_host.py` `head_state` then returns "green" at once.
- **Decision.** `merge-needs-current-base` (the proof of the live head under "first-proof").
- **Retire.** Under "first-proof" the preview reads the head as confirm does, and a red head reads red. Check: `merge/test_merge.py`.
