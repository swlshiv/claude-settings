# A closed repo item clears the Stop block with no send

**What.** The feedback guard never checks a `[repo]` item marked `[closed]`. A session stuck at Stop can add `[closed]` to a repo item and clear the repo-send block. No send to that repo's triage session is needed, and no owner ruling sits behind the close. The feedback log decision says an item closes after its work is done, and the guard does not check that. Found in round 1 review of PR #4157, finding F1. Source: Sim Manager, 09:45 CST Dec 2.

**Where.** `hooks/feedback_guard.py`: `problems()` skips a `[repo]` item whose closed flag is set, before `repo_problem` runs. `hooks/test_feedback_inbox.py`, case `case_repo_closed_item_is_never_checked`, pins the skip.

**Decision.** The feedback log decision (glossary term `feedback log`). Its "Closing an item" part says an item closes after its work is done or its home holds it for good. Its "Repos" part says a `[closed]` repo item is never checked.

**Retire.** `hooks/test_feedback_inbox.py` pins the gap and passes on it today. The fix rewrites `case_repo_closed_item_is_never_checked` to expect a block on a closed repo item with no send, red first, then green on the fix. Closed when that file passes on the fix's head.

Seen: 2026-12-02 x1
