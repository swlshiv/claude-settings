# No case pins the turn an app-led prompt starts

**What.** The four `owner_text` reads in the feedback guard cut the app blocks first (`_owner_words`). `hooks/test_feedback_inbox.py` pins the page and repo anchors. No case pins the turn read: an app-led prompt starts a turn, and an app frame behind an app block stays a notice.

**Where.** `hooks/feedback_guard.py`, `_turn_text`, `_is_notice` and `_turn_records`.

**Decision.** owner-override (an owner override lets a refused or asked act through).

**Retire.** Closed when `hooks/test_feedback_inbox.py` has a red case: an owner prompt that an app block leads starts a turn, so `page_link_check` reads only what follows that prompt.
