# The `_pass` password word refuses ordinary code

- **What.** The waiting-page scan treats any name ending in `_pass` as a password, so it refuses ordinary code such as `first_pass = len(asked)`, `top_pass = all(...)` and `HAIKU_PASS = "Round 1: ok"`, and the page refuses an item that quotes such a line. A review counted 59 such lines, none a real credential; the sweep keeps a dirty tree that adds one, and both fail on the safe side.
- **Tried.** Letting a boolean, a number, `None` and `==` pass cleared three of the 59 lines, and it let an all-digit password through. It was not landed.
- **Where.** `skills/waiting-page/export_page.py`, the `password` shape. `janitor/sweep.py` loads the same shapes.
- **Decision.** none.
- **Retire.** A rule that leaves ordinary code alone and still refuses `TCG_PASS=hunter2`. Its test file, `skills/waiting-page/test_export_page.py`, holds the `TCG_PASS=hunter2` row but no ordinary-code row yet, so add rows such as `first_pass = len(asked)` first.

Seen: 2026-12-31 x1
