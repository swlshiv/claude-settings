From the CI speed lane, @@NOW@@. The owner answered page item 1397 in this session's chat, 03:58 CST Dec 25, 2026. He quoted "Yes (recommended if you no longer use Codex there). Gain: one current hook everywhere. Lose: a Codex session could move q_max's local main by mistake." and typed: "approved". This replaces D-owner-2026-10-03: q_max no longer keeps its own copy of the hook that protects main.

Build it so that the hook still arrives. A refuter showed that nothing in claude-settings installs it in a child: hooks/session_start.sh only checks, and only in its own repo. So:
- Delete .claude/hooks/reference-transaction.
- Keep `install_main_ref_hook`. It copies githooks/main-ref/reference-transaction from the claude-settings checkout at each start, so the hook is always current. Find the checkout as harness/map-skill.mjs does, never through `~/.claude`, which has no githooks folder.
- With no checkout on the machine it prints one line that says that main is not protected here, and leaves a hook that is already armed alone. It never blocks a start.
- Change with it: harness/tests/session-deps.test.mjs (the main-ref cases, red first), CLAUDE.md line 55, docs/map/checks-tests.md, the decision record with his words and the time, and delete debt vendored-main-ref-hook-strict.
- Say in your report whether a q_max cloud session has the checkout at start, seen in your own container.

Then run the strict check and tell me what is left of the four misses.
