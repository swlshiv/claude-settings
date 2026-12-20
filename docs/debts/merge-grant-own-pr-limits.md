# The cloud merge limits still allow only an own PR

**What.** The standing grant lets a session merge any PR in any of the owner's repos. Two limits in a cloud session still allow only the session's own PR. In a cloud session, the merge tool refuses a lane's confirm of a PR whose head is not its own step's. It also refuses a coordinator, triage or consultant confirm of a PR whose body lacks that session's link. A session that uses the grant in these places is refused. The auto-mode limit is fixed by PR 5107 (the `settings.json` entry "Lane Own Merge" now covers any pull request).

**Where.** `merge/merge.py`, `lane_own_pr_refusal` and `standing_refusal`, both on the cloud confirm. The cloud repo limit in `hooks/guard_merge.py` (decision `merge-confirm-repo`, a cloud confirm names its own repo) limits by repo, not by PR. `skills/project-ops/templates/brief-coordinator.md` tells a coordinator to merge its own pull request, which matches these limits.

**Decision.** `standing-merge-grant`, the merge grant.

**Retire.** Closed when both cloud proofs allow what the grant allows, or the owner rules that they stay narrower. Two cases show the cloud part closed, one per proof: `merge/test_merge.py::LaneOwnMerge.test_a_cloud_lane_confirm_allows_another_sessions_pr` and `merge/test_merge.py::StandingMergeRole.test_a_standing_confirm_allows_another_sessions_pr`. They are not written yet, so the check reads red until the fix adds them. Whichever of PR 5107 (the auto-mode entry) and the cloud fix merges second deletes this debt.
