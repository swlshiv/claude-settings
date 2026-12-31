# Setup in a single-branch clone leaves the page unknown until a second setup

- **What.** In a single-branch or shallow clone, `store_write.py --setup` writes the record branch, but `layout.py waiting-page` then prints `unknown`. A second `--setup` heals it. Read from code, not run (branch lane/repo-page-setup, pull request 6126, the one-step repo page setup).
- **Where.** `skills/waiting-page/store_write.py`: `fetch_branch` sets `refs/remotes/origin/roadmap` before the push, and `write_store` pushes without moving it. `lint/layout.py`: `hosted_page` and `read_mark` read the page mark from that remote-tracking ref.
- **Decision.** none
- **Retire.** Not built. A case in `skills/waiting-page/test_store_write.py` runs `--setup` in a single-branch clone, then `lint/layout.py waiting-page` must print the page's address, not `unknown`.

Seen: 2026-12-30 x1
