# The Kept growth suite row fails on main

- **What.** The "Kept growth suite" row of `bin/cheap-lints --diff main` fails on main at ac127c688f, so every lane that runs cheap-lints sees one red row it did not cause. The run names two kept product-file pairs: `hooks/feedback_guard.py::roadmap_candidates` and `hooks/question_form.py::_read_steps`. The cause is not read beyond those two names. It does not read as a Windows-only fault, but that is unmeasured.
- **Where.** The CI step "Kept growth suite" in `.github/workflows/checks.yml` runs `python3 lint/test_ruled_store.py --base "origin/$BASE_REF"`.
- **Decision.** none.
- **Retire.** The row passes on main. The runnable test file is `lint/test_ruled_store.py`.

Seen: 2026-12-17 x2
