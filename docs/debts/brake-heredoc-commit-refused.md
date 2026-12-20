# The saving step refuses a heredoc commit message

- **What.** At the save line (92%), the main session's `git commit -m "$(cat <<'EOF' ... EOF)"` is refused as a chained command. Claude normally writes a commit message in that form.
- **Where.** `chainsCommands` in `mods/session-board/hooks/lib.mjs`, which reads a `$(` inside double quotes as a second command.
- **Decision.** `usage-brake` (the usage brake), the saving step.
- **Retire.** A heredoc commit message passes at the save line in the main session, and a case in `mods/session-board/session-board.test.mjs` shows it.

Seen: 2026-12-13 x1
