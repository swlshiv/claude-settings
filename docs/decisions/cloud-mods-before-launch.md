# A cloud session waits for its mods before the first turn

## The ruling

Owner, 2026-12-24, the brief of step cloud-mods-before-launch: "Our mods are loaded in every new cloud session from its first message, with nothing for me to do."

`install.sh --cloud` adds two `env` keys to the `~/.claude/settings.json` it writes (`cloud_settings` in install.sh):

- `CLAUDE_CODE_SYNC_PLUGIN_INSTALL=1`: Claude Code installs the enabled plugins and loads them before the first turn.
- `CLAUDE_CODE_SYNC_PLUGIN_INSTALL_TIMEOUT_MS=30000`: the wait for the marketplaces ends after 30 s, so a GitHub that never answers cannot hold the start.

The same brief sets two limits: "Ask me before you change any environment's settings." A mod that is useless in a cloud session stays: "Do not remove it without my word."

The plugin list stays in the shared `settings.json` (decision `mods-install-via-marketplace`). A local `settings.json` gets neither key: a local machine keeps its plugins on disk.

## The defect it stops

A new cloud container has the enabled plugins in `settings.json` and none on disk. Read from the debug log of one cloud session on Claude Code 2.1.358, Dec 24, 2026:

- 16:08:52 CST: Claude Code skipped all six plugins, "marketplace not registered".
- 16:09:09 CST: the background install began, after the SessionStart hook ended.
- 16:09:11 CST: the first turn began.
- 16:09:14 CST: the install ended. Claude Code loaded none of the plugins into the running session.

`/reload-plugins` is not available in a cloud session (owner, 16:06 CST Dec 24, 2026), so nothing loaded them later.

## Cost

Measured in one cloud container on Dec 24, 2026, `claude -p` in a new config folder with no model reachable. Time from start to exit:

- With no wait: 2.3 to 2.5 s, 4 runs, not pinned, no mod loaded.
- With the wait: 6.0 to 8.5 s, 6 runs, not pinned, all six plugins loaded. The wait adds about 3.5 to 6 s to each new session.
- With the wait and the plugins already on disk: 2.6 s, 1 run, not pinned.
- With GitHub refusing the connection: 2.4 s, 1 run, not pinned, no mod loaded, and the session starts normally.
- With a proxy that accepts and never answers: 32.7 s, 1 run, not pinned. The 30 s bound ended the wait, and the session started with no mod.

No new process type: Claude Code already ran the same install, behind the first turn.

## Proof in real sessions

New cloud sessions started after the merge, 17:12 to 17:19 CST Dec 24, 2026, one in each of `banchi_cloud`, Default, `home_cloud`, `mail_cloud` and `Claude Settings`. Each environment had built its copy after the merge (the file times in `~/.claude`). Each had the skill `frontend-design` and the tool `start_lane` in its list on its first turn. Owner, 17:19 CST Dec 24, 2026: "Yes ok mods work".

One of these sessions waited 4.9 s before its first turn (`entry_joins` in its result event, 1 session).

## What each mod does in a cloud session

Read from the mods' code and from Claude's docs, which list the pane and the band above the prompt for the terminal, the desktop app and VS Code, not for the web or mobile app.

- `frontend-design`: a skill, so it works in every app.
- `token-weather`, `desktop-statusline`, `plain-diff`: they draw, so they are of use in the desktop app only.
- `session-board`: `/board` and `/intercom` cover the sessions of one machine, and a cloud machine holds one session. `/brake` should still apply to that session (unmeasured).
- `git-mail`: its README says a cloud session still runs `mail wait` by hand. Its wake in a cloud session is unmeasured (decision `session-messages`).
- `start-lane`: of no use there. The cloud's `start_session` tool gives the owner a card to press, and `create_session` starts a cloud session. It stays, by the owner's limit above.

## Rejected

- Install the plugins in `cloud-setup.sh`, before Claude Code starts. The CLI can do it, and it costs no start time. But the environment snapshot keeps the copy for about two days, so the mods would lag main.
- `CLAUDE_CODE_ENABLE_BACKGROUND_PLUGIN_REFRESH=1`: the mods load at a later turn, never at the first.

## Limits

- The keys work only when `settings.json` holds them as Claude Code starts. A `settings.json` that the SessionStart hook writes is too late (measured with stand-in hooks that swapped the file after 0, 5 and 12 s, 1 run each: no plugin loaded). So an environment gets the fix when its snapshot is next built: after about two days, or at once when its setup script changes.
- An environment with no setup script gets no fix.
- The cloud host ignores some `env` keys of `settings.json`, such as `CLAUDE_CODE_SUBAGENT_MODEL`. It does not ignore these two (1 run with the host's flags set: all six plugins loaded).
- Without `jq`, install.sh copies `settings.json` whole and adds neither key.

Kind: build
Plan: docs/decisions/cloud-mods-before-launch.md#the-ruling (linux)
Home: install.sh
