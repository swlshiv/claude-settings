Three things went wrong in a child repo without a word. This fixes them in claude-settings, so no child changes a file.

- **The CI watcher** waited for a run that could never start in a repo whose checks start by hand only (home, ios-adblock, degen, q_max), then asked for check-ins. It now closes the wait when no workflow starts for the head. It still watches banchi and mailaudit.
- **The reply judge** had no merge grant in a cloud install, because the grant file is not copied there. It now reads it through the pointer checkout.
- **The record-writer agent** ran check commands that no child repo holds. In a child it now runs the parent's commands on the child's root.

Found by the review of what reaches a child repo by itself (owner, 17:04 CST Dec 24, 2026).

Rules checked: ci-wait-reads-run-status — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
