# The `_pass` password word refuses ordinary code

- **What.** The waiting-page scan treats a name ending in `_pass` as a password, in any letter case. It also refuses code where "pass" means a verdict or a loop pass, such as `first_pass = len(asked)`, `top_pass = all(...)` and `HAIKU_PASS = "Round 1: ok"`. The page then refuses an item that quotes such a line, and the sweep keeps a dirty tree that adds one. Both fail on the safe side. A review counted 59 such lines in this tree and none that held a real credential.
- **Tried.** Letting a boolean, a number, `None` and `==` pass cleared three of the 59 lines, and it let an all-digit password through. It was not landed.
- **Where.** `skills/waiting-page/export_page.py`, the `password` shape. `janitor/sweep.py` loads the same shapes.
- **Decision.** none.
- **Retire.** A rule that leaves ordinary code alone and still refuses `TCG_PASS=hunter2`, with rows for both in `skills/waiting-page/test_export_page.py`.

Seen: 2026-12-31 x1
