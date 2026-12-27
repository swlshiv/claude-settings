Findings that lived only in a session's scratchpad now have records. Words only: no code, no test, no decision changes.

**New debts, each seen in real work:**
- `clash-hides-ready-checks`: a clash with another open pull request stops every ready check after it, so each clash costs one more round.
- `ready-count-reads-wrong`: `merge N --ready` printed "2466 skipped" for a step whose log says 6. Cause not proven.
- `ready-also-fails-false`: `merge N --ready` said a check also fails on the base, where it passes in a clean checkout. Cause not proven.
- `hand-reading-goes-stale`: a child repo's hand reading turns stale when its row's words change, though the thing it judged did not.
- `confirm-skips-draft-inside`: a pull request that merged inside another one stays a draft, so its after-merge steps never run.

**New notes:** `waiter-quoted-done`, `compile-queue-no-mac-job`.

**Seen again:** debt `close-reopen-leaves-red-check` and note `windows-redmainbrake-unsplit`.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
