Records and skill text only. On Dec 25, 2026 this session took slow CI checkouts for stuck ones. These texts now say what was measured.

- **Decision hang-stop:** git's silence stop (1 byte a second for 600 s) ends a dead connection. It mostly does not end a server that still sends keepalives, and it never ends a slow download. A banchi checkout took 878 s under a stricter stop and succeeded. A higher limit is not built: no stuck server is proven, and the number would be one we set ourselves.
- **Skill ci-hygiene, step 21:** when a job does not read a large folder, leave it out of the checkout. In banchi, 12 browser jobs went from a median of 15 s to 6 s, one run each.
- **Two debts:** `slow-or-stuck-read` (a slow step called stuck) and `after-merge-no-head-branch` (a cloud lane in a child repo cannot run the after-merge steps, because GitHub has deleted the head branch).

## Test plan

- Record slugs, glossary, stale cites and STE lint pass. No code changes.

Rules checked: hang-stop — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
