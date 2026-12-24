# Cloud start hooks run the code install.sh just copied

## The ruling

In a cloud session, `install.sh --cloud` runs the repo's startup hooks itself, after it has copied them into `~/.claude` (`START_CMDS` and `start_entry_watchdog` in install.sh).
In the `~/.claude/settings.json` it writes, only its own refresh hook fires on `startup` (`HOOK_CMD` in install.sh).
An entry fires on a source when its matcher is `""`, `*` or missing, or when the matcher, as an anchored regex, matches the source (`FIRES_JQ` in install.sh).

- The refresh hook passes the hook input to `install.sh` in `CS_HOOK_INPUT`. `install.sh` reads `.source` from it, and with no readable input it takes `startup` (`START_SRC` in install.sh).
- A repo entry that fires on `startup` leaves the generated file, or stays there for `compact`, `clear` and `fork` only, as far as it fires on them (`START_CMDS`, `FIRES_JQ`).
- A dropped entry runs only when it fires on that source, in the order of the repo `settings.json`. Its output is part of the refresh hook's output (`start_entry_watchdog`).
- Its stdin is the text of `CS_HOOK_INPUT`, or empty when that is unset, as Claude Code gives a hook its input. It is never `install.sh` itself, which `bash -s` reads from stdin (`HOOK_CMD`).
- Each entry is bounded by its own `timeout` field. An entry with no `timeout` field takes the value of the row `command-hook-timeout` in `hooks/limits.json`; if that row cannot be read, such an entry runs with no bound of its own. The refresh hook sets no `timeout` of its own, so the app's own limit for that event applies to it: a hung cloud start holds the session's start until that limit stops it. A cut entry is logged as a WARNING, and the next entry runs. Without `timeout` on the machine (macOS), a shell watchdog bounds the entry the same way: it runs the entry in its own process group and kills the group at the bound, so a grandchild does not outlive the cut (`start_entry_watchdog`, with the bound `START_TMO`).
- Each run has `CLAUDE_CODE_REMOTE=true` (`start_entry_watchdog`): the install is in the cloud by definition. The repo's pull hook keeps its own cloud exit, and `actions/ste-lint/test_action.py` starts no background fetch.
- A failing entry is logged and never fails the install. Matchers are anchored, so `startup` does not fire on `resume`, and `startup_x` does not fire on `startup` (`FIRES_JQ`). If `install.sh` cannot read the entries, it logs a WARNING and runs none (`START_CMDS`).
- Without `jq`, `settings.json` is copied whole, nothing is dropped, and nothing runs here (the `command -v jq` branch in install.sh).
- Entries for other sources stay in `settings.json`. No refresh runs on `compact`, `clear` or `fork`, so those hooks run the installed generation (matcher `startup|resume` in the refresh hook's settings block, install.sh).
- On those three sources `hooks/session_start.sh` fetches a cloud mirror's followed ref at depth 1 when the session's folder is in a git tree, and the next prompt reinstalls (decision stale-install-cost). The refresh hook's matcher stays `startup|resume`: a refresh beside the start hooks would run old ones.
- Local installs are unchanged. Their `settings.json` links to the clone, so the hooks are never stale (the link list in install.sh's header).

Ruled by: the claude-settings coordinator, lane cc-facts-unknown-cloud, 2026-11-03 (coordinator brief: fix the cause, never mute a real unknown).

## The defect it stops

A cloud container starts from an environment snapshot, made by the setup script at an earlier main.
At SessionStart, Claude Code runs the matching hooks in parallel.
So `hooks/daily_note.py` ran the snapshot's stale `hooks/precompact_handoff.py` before the refresh hook replaced it.

- Seen 2026-11-03: a snapshot made 21:34 UTC predates commit d40b779 (the PATH fallback for the Claude Code binary, 22:02 UTC).
  Each new lane session printed "compaction facts are unknown: CLAUDE_CODE_EXECPATH is not set", in the pre-fix wording, and named it under Input Needed. Four or more lanes did so.
- Timing in one container: `cc-behavior.json` written 04:01:18.6 UTC, `~/.claude/hooks` refreshed 04:01:23.9 UTC.
- Main's check, given the same env (AI_AGENT set, PATH with `/opt/node22/bin`, no CLAUDE_CODE_EXECPATH), reads `/opt/claude-code/bin/claude` and prints nothing. The PATH inside the hook env itself is unmeasured; the claude process's PATH holds `/opt/node22/bin`.

## Limits

- The fix lands in a container only once its snapshot holds the new `settings.json`. An older snapshot still runs its stale startup hooks, and then `install.sh` runs the fresh ones too.
  A stale line can show beside the fresh one until the environment's snapshot is rebuilt.
- A running cloud session does not stay on its snapshot's hooks. `hooks/stale_install.py` reinstalls them at the next prompt after the local copy of the ref that the install follows moves (`stable` by default, which moves only on green): a session that began on Dec 23, 2026 printed "reinstalled hooks at de44a4b (was b74c715)" at 00:19 CST Dec 24. Unmeasured: a start from an old snapshot, and the age of the plugins.
- The setup script (`cloud-setup.sh`) runs `install.sh --cloud` with no hook input, so the startup entries also run once at snapshot build. `daily_note.py` then stamps that Central day, and a session on the same day skips its guard.log note. Note: cloud-setup-runs-start-hooks.
- An entry that fires on resume but not on startup (matcher `resume`) is neither dropped nor run, so it still runs stale. The repo has none. Note: cloud-resume-only-hook-stale.
- Cost: no new process type. The startup hooks start once per session start, as before, from inside the refresh hook (unmeasured). Each compact, clear or fork also starts `session_start.sh` (`hooks/test_install_src.sh`, `cloud_settings1`). It starts at most one more Python, for `session_gh_login.py`, not pinned. On a mirror it adds at most one fetch, bounded at 2 s.
- Not proven: that a running cloud session picks up a new `settings.json`, and that the mirror's fetch ends within 2 s there. A fetch that does not end prints "freshness unknown".

Kind: build
Plan: docs/decisions/cloud-start-hooks-run-fresh.md#the-ruling (linux)
Home: install.sh
