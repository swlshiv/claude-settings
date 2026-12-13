# Two repo items clear the repo-send Stop block with no proof

**What.** A repo item can clear the repo-send Stop block in two ways. Neither proves the owner ruled.
- A `[closed]` repo item is never checked. A session stuck at Stop can add `[closed]` and clear the block with no send and no ruling. The feedback log decision says an item closes once its work is done, and the guard does not check that.
- A `paused:` field after the home clears the block on PR #4157's head, not on main. The form is `paused: owner <date> <time> <zone>, "<ruling>"`. The guard checks only the spelling `owner`, so a session can write the line itself. The guard reads the pause from the owner's block in the feedback log, and the session writes that block's item lines. The block names the form only when it ignores a `paused:` field. No incident shows a forged pause.

**Where.**
- `hooks/feedback_guard.py`, `item()`: sets the closed flag. On main, line 362. On PR #4157's head, line 378.
- `hooks/feedback_guard.py`, `problems()`: a closed repo item skips `repo_problem()`. On main, line 1071. On PR #4157's head, line 1119.
- `hooks/feedback_guard.py`, `repo_paused()` and `repo_problem()`: the pause check. On PR #4157's head only.

**Decision.** The feedback log's own decision record (glossary term `feedback log`), the one with the "Closing an item" and "Repos" parts, not the session-tiers decision. Its "Closing an item" part says an item closes once its work is done. Its "Repos" part says a `[closed]` repo item is never checked. Neither part names a pause. The pause form exists only on PR #4157's head.

**Retire.** `hooks/test_feedback_inbox.py` pins the closed case in `case_repo_closed_item_is_never_checked`, and passes on it today. The fix rewrites that case to expect a block on a closed repo item with no send. It adds a case that a self-written `paused:` line blocks. Red first, then green on the fix. It closes once that file passes on the fix's head.

Source: Sim Manager pick, 10:07 CST Dec 2, 2026 (not an owner ruling), after a refuter refuted binding the pause to the transcript. The pick takes a third read: the hook's own text counts as the owner's words. Binding the pause to the transcript would block a pause given on the page or in another session.

Seen: 2026-12-02 x1
