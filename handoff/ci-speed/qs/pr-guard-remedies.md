Three refusals now tell the reader an act that works the first time. No act that was refused before starts to pass.

- **Shared scratchpad.** All agents of a session share one scratchpad folder, and two that picked the same file name refused each other (228 refusals in 24 hours on the owner's Mac). Each agent now reads at its start that its own files go in a folder of its own there, named by its agent id. The refusals point to that folder.
- **Deleting a branch.** The refusal of a delete with no archive copy prints the whole line to run, with `origin/<name>` as the source. Agents that pushed a commit id were refused a second time.
- **The stop after a compaction.** The text said that starting the audit agent clears the stop, and to repeat the call. That was false since the stop holds until the report, so the repeated call was refused again. It now says to end the turn, or to rewrite the handoff when the report is already there.

## Test plan

- Red before the change and green after it: `hooks/test_agent_brief.py`, and the guard families scratchpad-owner, push-delete and compaction-audit. One compaction-audit case needs a user that is not root, so it runs in CI only.
- The printed delete line runs through the guard in a case, and passes.

Rules checked: archive-then-delete-join — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
