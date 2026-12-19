# The merge limits still allow only an own PR

**What.** The standing grant lets a session merge any PR in any of the owner's repos. Two limits still allow only the session's own PR. In auto mode, the `settings.json` entry "Lane Own Merge" allows only the own merge. In a cloud session, the merge tool refuses a lane's confirm of a PR whose head is not its own step's. A session that uses the grant in either place is refused.

**Where.** `settings.json`, `autoMode.allow`, entry "Lane Own Merge"; only the owner widens it. `merge/merge.py`, `lane_own_pr_refusal` and its `CLAUDE_CODE_REMOTE` call.

**Decision.** `standing-merge-grant`.

**Retire.** Closed when the entry and the cloud role proof both allow what the grant allows, or the owner rules that they stay narrower. No case covers it yet.
