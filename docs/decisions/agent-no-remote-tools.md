# Which tools an agent may call

## The ruling

Grant: owner, 2026-12-26 13:48 CST, "There you go, much better, i've set you in ultracode. Proceed.", answering "Build these guardrails first, then you open all tools to helpers?". The guardrails that question named include: refuse an agent any call that raises a card; refuse an agent session start, message, archive and schedule, local as well as cloud; live things (Cloudflare, Home Assistant, GitHub) reads open and writes refused; `run_in_terminal` gets the shell checks; an unknown connector's non-read calls refused until listed.

- An agent's MCP call passes only as a read or as an act on the allowed list. Rule `agent-mcp-kind` refuses every other one, under the grant. The agent puts the exact call in its report, and the session makes it.
- A read that returns a credential is refused to an agent. An agent's terminal run that names no absolute `cwd` is refused.
- An agent's MCP call whose judgment cannot run is refused.
- An agent never starts, messages, tags or archives a session, local or cloud. It never sets a scheduled task or attaches a repo. The session that spawned the agent makes such a call. Rule `agent-no-remote-tools` refuses the calls to `claude-code-remote`, and `agent-mcp-kind` refuses the local ones. No session and no agent opens the computer folder card (rule `trust-card-in-build`).
- An agent's call to an MCP tool that the `permissions.allow` list of settings.json does not cover is refused. Rule `agent-no-mcp-tools` refuses it at two entry points: the PreToolUse guard, for each MCP tool the guard matcher names, and the PermissionRequest entry, for the prompt of any MCP tool. An agent cannot answer the permission prompt the call would raise, so the call would wait with no one to answer. It stands beside `agent-mcp-kind` until the opening change.
- An allow entry covers a call when it names the tool, its server, or a glob ending in `*`.
- Of the remote server's tools outside the 20 outward names, `agent-mcp-kind` passes an agent's read and refuses the rest. Outside Bypass mode, a prompt for one that no allow entry covers is refused. The session's own calls pass.
- Eight roles withhold every MCP tool in their agent files: builder, test-author, record-writer, reviewer, Explore, Plan, refuter and claude-code-guide (`disallowedTools: mcp__*`). The designer, the design reviewer, `general-purpose` and `claude` (the catch-all agent) withhold the outward servers: `claude-code-remote`, `ccd_session_mgmt`, `ccd_session`, `start-lane`, `ccd_pr`, `github`, `claude-artifacts`, `claude-in-chrome`, `computer-use`, `Cloudflare`, the connector server `d724dd59-4596-4cc7-bfe7-4306516d07ce`, and the computer tools of the `remote-devices` server (`mcp__remote-devices__computer_*`). They keep the rest of `remote-devices`, the cloud browser pane, and every other tool, the built-in browser pane (`mcp__Claude_Browser__*`) included. The two catch-all files override the built-in agents of those names.
- The owner's typed override lifts each of the three rules (`owner-override`), with one limit: no override lifts an `agent-mcp-kind` refusal that the `session-board` mod delivers, which is one for a tool the guard matcher does not name.

Lane picks the owner may reverse:

- The lint checks every agent file, and requires the full MCP withhold in every role but the four that keep the browser pane (the design pair, `general-purpose` and `claude`), which must withhold the remote desktop's computer tools (`lint/test_settings_matcher.py`, class `KeepRolesWithholdRemoteDesktop`) and not the rest of `remote-devices`.
- Outside Bypass mode, the remote read tools stay allowed for agents only when an allow entry covers them, since a prompt for an uncovered one is refused. `tests/guard/s29526-agent-remote-tools.py` pins that they pass the PreToolUse guard.

## The agent-mcp-kind rule

- A read, on any server: the short name matches `AGENT_READ_SHAPE` (it opens with `get`, `list`, `search`, `read` or `describe`, after an optional `ha_`, `ha_config_` or `teams_`) and holds no `and` or `or` word, or it is one of the exact names in `AGENT_READ_NAMES`. No suffix pattern counts. The GitHub reads and the APK reads that the shape misses are listed in `AGENT_ACTS` under `github` and `rea`. A tool in `AGENT_CARD_TOOLS` is refused though its name has the shape of a read: the app raises its own card for `mcp__ccd_session_mgmt__read_cloud_session`. A short name in `AGENT_SECRET_READS` is refused on any server, since it returns a usable credential: `get_connection_string` (Neon, the database login), `get_realtime_secret`, and GitHub's `get_secret_scanning_alert` and `list_secret_scanning_alerts` (an alert holds the secret).
- An act: `AGENT_ACTS`, by server:
  - the built-in browser and preview tools (not `request_access` or `file_upload`), and the same browser of the `remote-devices` server;
  - the iOS Simulator `control` (not action `set_clipboard`). Not `build`, which would pass the compile queue and the load brake: agents build through the shell;
  - terminal run (only with an absolute `cwd`), open, read and list (not `stop_terminal_tab`);
  - computer-use driving (not `request_*`, or `teach_*`, which wait on the person);
  - claude-in-chrome driving (not `switch_browser`, `file_upload`, `upload_image` or `request_credentials`);
  - claude-artifacts database writes, reads, `guide` and publish (no delete);
  - Claude Docs edits, `guide`, `query` and export (no delete), visualize, and `ccd_turn`.
- A browser batch passes only when each item passes. All lists are in `hooks/shared_names.py`.
- Everything else is refused: local session tools, scheduled tasks, app settings, sidebar, host and directory writes, GitHub writes, Home Assistant writes, Cloudflare `execute` (the allow list covers it, and an agent is still refused), artifact deletes and any unknown connector write.
- `mcp__ccd_session__*` and `mcp__start-lane__*` stay hidden by the agent files for good: the twelve roles above keep withholding them after the opening change.
- The judgment is `judgment` in `hooks/guard_agent_tools.py`, on the name as sent. It has two entry points. The PreToolUse guard runs it before `agent-no-mcp-tools`, for each tool the matcher names. The `session-board` mod asks it for every other MCP call of an agent (`mod_ask`), and skips a name the matcher names, so an override is spent once. JavaScript holds no list of names. When the mod cannot run that judgment (python fails or takes too long, or the mod cannot find the session or its folders), it refuses the agent's call, a read and a matched name too, says the check did not run and to try again, and logs a note (lane pick the owner may reverse: a stopped agent is a smaller harm than an unjudged write).
- The matcher names the acting tools that can do irreversible or outside harm, the terminal run tool, and the tools rule `one-driver` judges. `AGENT_ONLY_MATCHED_TOOLS` lists the newly named ones that no rule of the session's own judges, and the guard returns at once for the session's own call to one, ahead of the handoff and compaction-audit holds. The matcher never names an `mcp__ccd_session__*` or `mcp__start-lane__*` tool, since the entry would raise a card.
- While `agent-no-mcp-tools` stands, a listed act that the matcher names and no allow entry covers is still refused: the iOS Simulator, terminal, claude-in-chrome and computer-use calls.
- The claude-code-remote outward tools stay with `agent-no-remote-tools`.

## Terminal commands

- A `mcp__terminal__run_in_terminal` call, the session's and an agent's alike, gets the shell rules: the guard judges its `command` as a background Bash call, in the input's `cwd` when it names one, else the session's folder.
- An agent's call must name a `cwd` that is an absolute path once `~` is expanded, or `agent-mcp-kind` refuses it: without one the call runs in the tab's folder while the guard judges it in the session's folder.
- The session's side is the owner's ruling (waiting-page item `terminal-checks-main`, 15:46 CST Dec 27 2026, "Yes: a separate pull request adds the shell checks to the terminal panel"; then 15:51 CST, "definitely get that parity resolved"). An agent's side stands on the grant.
- A build or test run in the terminal meets the compile queue as a shell run does, with the same remedy.
- For an agent, the shell rules run after `agent-no-mcp-tools`, and no allow entry covers the terminal tool. So they decide an agent's terminal call only once that rule is gone, or an allow entry covers the tool.
- The sent tool name stays, so `agent-no-mcp-tools` and `agent-mcp-kind` still judge an agent's terminal call.
- `background-end` alone skips a terminal call (lane pick the owner may reverse): the call has no field for the `until:` note, so `npm run dev` in the terminal passes.

## The opening change

The owner makes it, and it is not made:

- delete guard rule `agent-no-mcp-tools` (8c), its terminal clause included;
- in the agent files, replace the MCP part of `disallowedTools` with `mcp__ccd_session__*, mcp__start-lane__*, mcp__remote-devices__computer_*`;
- re-point the lints and tests that pin 8c.

The PermissionRequest entry stays.

## The mistake

- Remote tools, 2026-11-07. A round-2 reviewer called `create_session`. It made an empty session, which was then archived. A test-author called `archive_session` with no target. The harness refused it. About 17:00 CST, an Explore agent in lane `replay-profile-parts` called `create_session`, and made a stray session.
- MCP tools, 2026-11-25. Each case had a brief that said to use no MCP tool, and none had an effect. About 17:00 CST, a consultant session's Haiku test-author called the iOS Simulator's detach and a preview listing, and another of its agents read a session-tool widget; the role lane's Haiku test-authors read the session start targets and an artifact, and one made a browser-pane call that the classifier refused. About 17:40 CST, the Sim Manager session's record-writer made a stray browser-pane script call. The owner's tasks that started the lane: fb-1407-1 and fb-1407-2 (2026-11-25 14:07 CST).
- `agent-mcp-kind` and the terminal checks record no incident of their own: they stand on the grant.

## The harm

- A stray or archived session.
- A message, a scheduled task, a repo or a computer acted on by an agent that no one briefed for that act.
- An MCP call that raises a prompt waits with no one to answer. The session that started the agent finds it only at a check-in (note `blocked-prompt-no-coordinator`).

## Why the agent files alone did not stop it

- An agent with no agent file held all 32 tools of the `claude-code-remote` server (measured 2026-11-07 15:42 CST; not re-measured since). The guard reads the `agent_id` key, not the agent file, so it also refuses an agent with no agent file.
- The check `session_tools_problem` in `lint/check_agent_models.py` reads the withhold line of each agent file. It does not block a call at run time.
- A brief's "use no MCP tool" line is prose only.

## The guard

- Rule `agent-no-remote-tools` (hooks/guard.py, rule 8b) refuses a call with a non-empty `agent_id` that names one of the 20 names in `REMOTE_OUTWARD_TOOLS` (hooks/shared_names.py). Those tools start, message, tag or archive sessions, set scheduled tasks, or attach repos and computers. The server has 32 tools (measured 2026-11-07 15:42 CST). Any non-empty `agent_id` counts, in any shape.
- Rule `agent-no-mcp-tools` (hooks/guard.py, rule 8c) refuses a call with a non-empty `agent_id` to an MCP tool that the allow list does not cover. The remote server is skipped there, because rule 8b judges its outward tools first.
- The allow list is read from settings.json: the install root's copy first, and the config folder's copy when the first cannot be read (`mcp_allow_entries`). Only `mcp__` entries count. When neither copy can be read, nothing is covered, so the call is refused. The cost cases in tests/guard/s43811-agent-no-mcp-tools.py pin this.
- The guard hook's PreToolUse matcher in settings.json lists tools by exact name only, with no regex. The matcher's alternative `mcp__(?!ccd_session__start_session$).*` made the desktop app show the start-session approval card, even in Bypass mode (owner test, 18:30 CST Dec 3, 2026: with that alternative removed and nothing else changed, a Bypass session started a side session with no card). The matcher names each MCP tool that a guard rule judges by exact name, and the test `GuardCodeNamesListed` in `lint/test_settings_matcher.py` pins that every MCP name the guard code writes is in it. The matcher never lists `mcp__ccd_session__start_session`.
- Rule `agent-no-mcp-tools` judges only the MCP tools the matcher names, at the PreToolUse guard. The eight roles that withhold `mcp__*` and the four agents that withhold the outward servers never reach that call for those servers. An MCP call from any other agent that the matcher does not name meets the PermissionRequest entry instead, when a prompt is raised.
- Rule `agent-no-mcp-tools` has a second entry point: the PermissionRequest hook in `settings.json`, matcher `mcp__.*`, runs `hooks/rm_prompt_answer.py` at each MCP permission prompt. An agent's prompt (non-empty `agent_id`) gets a deny with the rule's reason text (`AGENT_NO_MCP_REASON`, `hooks/guard_rule9.py`), whatever the server, unless an override for the rule lifts it. A main session's prompt (empty `agent_id`), an override lift, and bad input print nothing, so the normal prompt shows (in auto mode a readable request is refused: decision `auto-mode-owner-acts`). Unlike the PreToolUse alternative above, this regex matcher does not bring up the start-session card (owner test, 19:19 CST Dec 3, 2026). Source: owner ask fb-1920-1 (19:20 CST Dec 3, 2026).
- The guard stops a mistake, not an attacker (`guard-guards-mistakes-only`). The mistake is an agent that misreads its brief. That is why the guard exists (`building-guard-needs-mistake-or-grant`).

## Cost

- The mod starts a `python3` for each agent MCP call, reads included (`python` when that run fails), and none for the session's own call (`mods/session-board/session-board.test.mjs` pins the latter). An allowed call writes no file, and a refusal appends a guard log line (`amk_cost_case`, tests/guard/s44350-agent-mcp-kind.py).
- A terminal command costs at most one guard process start, in every session, and writes and starts what the same shell call does; class `McpToolMatcher` in `lint/test_settings_matcher.py` pins its matcher entry.
- One guard process start per call to an MCP tool that the matcher names, in every session, and none for an unlisted MCP tool; classes `McpGuardStarts` and `ActingToolMatcher` in `lint/test_settings_matcher.py` pin the one guard entry and its names.
- The session's own call to a newly matched tool, the terminal run tool apart, writes no file and starts no further process (`amk_cost_case`).
- One `rm_prompt_answer.py` process start per MCP permission prompt, in every session, from the PermissionRequest entry; class `PermissionRequestMatchers` in `lint/test_settings_matcher.py` pins that entry. The hook reads the override file, if any, and writes no file, since an agent's call cannot spend a one-act override. A refused prompt appends no guard log line.
- Rule `agent-no-mcp-tools` reads settings.json at most twice per agent MCP call: once, or twice when the first copy cannot be read or has no permissions key. The cost case `agent_mcp_cost_case` pins it. Its file is tests/guard/s43811-agent-no-mcp-tools.py.
- A call that `agent-no-mcp-tools` refuses appends a line to the guard log (`refuse`), and an allowed call writes no file. The same cost case pins both.

## Gaps

- The mod judges only where the `session-board` mod is loaded. Home Assistant writes, any unknown connector write, the simulator `build` and the credential reads rest on the mod alone, since the matcher does not name them.
- When the mod's `tool.call` hook fails before it runs the call (it throws, its worker dies or it runs past the host's limit), its `.catch` refuses an agent's MCP call, a read and a matched name too. Unmeasured on a real host. Unmeasured: what the host does when the `.catch` itself fails.
- A read is judged by its name. A tool that writes under a read name passes, and a read that returns a secret under a name outside `AGENT_SECRET_READS` passes. No connector's tool schemas were searched for more such names.
- Cards: the matcher does not name `mcp__ccd_session_mgmt__read_cloud_session`, so its refusal rests on the mod. A listed act can raise a card of the app's own, such as the built-in browser's prompts on outside sites (decision `browser-prompts-are-the-apps`). Unmeasured: whether the mod's refusal comes before the app's card for a session tool.
- Writes by other routes stay: clicks or script on a signed-in site, computer use, shell commands beyond today's guards, artifact database rows and publishing, and Claude Docs edits.
- Terminal: text typed into a running program is judged as a shell command. The session's own call with no `cwd` runs in the tab's folder, which the guard cannot read. Only the guard's rules run: the other shell hooks of settings.json (`stall_watch.py`, `sim_boot_record.py` and the rest) do not see a terminal call. A Windows terminal is judged as bash.
- Terminal: a check that takes an earlier shell run as proof (`merge N --ready`, a `git show` of the plan) does not count a run made in the terminal. The shell tool's run clears its refusal.
- A guard that fails to load now also refuses a main session's `run_in_terminal`, computer-use and claude-in-chrome input calls, since the matcher names them.
- The mod has not been measured inside a Workflow agent.
- In Bypass mode no prompt is raised, so the PermissionRequest entry never runs. An agent's MCP call that the PreToolUse matcher does not name then meets only the mod's `agent-mcp-kind`: a read or a listed act passes. When the mod's run fails, it refuses the call.
- The remote-session read tools that are not outward pass the guard. Outside Bypass mode, a prompt for one that no allow entry covers is refused.
- Unmeasured: whether PermissionRequest input carries `agent_id` for an agent. The owner's live test settles it. If the key is absent, the hook stays silent and an agent's prompt shows unanswered (in auto mode it is refused).

Kind: process
Home: hooks/guard.py
Home: hooks/guard_agent_tools.py
Home: hooks/shared_names.py
Home: mods/session-board/hooks/register.mjs
Home: hooks/rm_prompt_answer.py
Home: lint/check_agent_models.py
Home: settings.json
