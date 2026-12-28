# A page rebuild from git is refused by the page's write guards

- **What.** The rebuild in skill `waiting-page` sends stored records to a new page, and the guards judge them as new writes. On 2026-12-27 the rules `press-link`, `item-field-rendered` and `past-ruling` refused batches, so the session left closed cards out, dropped the owner's read marks and added a line to one card. The next account switch meets the same refusals.
- **Where.** `hooks/guard_pages.py`, on the writes of `skills/waiting-page/export_page.py --rebuild`.
- **Decision.** `waiting-data-in-repo` (the page's data is copied in git and rebuilt from it).
- **Retire.** Closed when `hooks/test_guard.py` holds a case where a write of a stored record, unchanged from the copy, passes these rules, and a case where a new or changed record is still refused.

Seen: 2026-12-27 x1
