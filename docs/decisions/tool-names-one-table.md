# Each act has one name on top, and its platform parts sit one level below

## The ruling

Owner, 16:50 CST Dec 24, 2026 (ruling `own-tool-name-translator`): "expand its scope after it solves it to have all kinds of "derived translator" helppers in a sense". Owner, 00:38 CST Dec 25, 2026 (ruling `own-translator-every-family`, waiting page card 1393, option c, every family): "ensure as part of this it's cloud/local/mac/windows/softwares/platforms as much as it can be is kidna the goal".

Owner, 03:52 CST Dec 25, 2026 (same ruling): "it should be so robust despite the operating system / platform like i imagine there'll be very clear ways to show the windows parts vs linux parts vs mac parts vs cloud vs local etc and their quirks are all one level below the concepts itself".

Owner, 13:16 CST Dec 26, 2026, on what comes next: "first just adapter capabilites for claude-settings between mac/windows/linux/cloud/local (assume all claude tho for now) and then the next step would be ensuring compliance-check and ci-hygiene brings it into our child repos, and then at the very end would there be off claude consideratoins".

- The order is his: this repo's platform parts first, the child repos second, a move off Claude last.
- No check is skipped because a tool has another name on a computer or in the cloud.
- One act has one table of tool names, and one small reader gives the plain form. The families share no fields, so there is no one reader for all of them.
- A list that repeats a table is derived from it. A new name goes in the table, and in the hook settings, which hold exact names (decision `start-session-not-pretooluse`).

## The three levels

| Level | Holds | Where |
|---|---|---|
| Act | One plain name and one plain form. Its caller holds no tool name and no test of the operating system. | The act's home function, listed in `docs/map/homes.md` |
| Part | The tool names of each surface (cloud, desktop, local), or one function per system, whose name ends `_windows`, `_linux`, `_macos` or `_posix`. | The tables in `hooks/shared_names.py`. A system part sits directly beside the act's function. |
| Quirk | What is odd about that part, in one sentence. | The part's docstring |

- To see the Windows parts, search for functions that end `_windows`. The same works for the other systems.
- A pull request may move an older act to its home when that closes a gap or deletes a copy. It names each change of behaviour, per system. It moves nothing for looks.
- A read that can fail answers unknown, and its caller says what unknown means. `pid_running` in `hooks/_nowindow.py` is the example.
- A check in `lint/test_settings_matcher.py` fails on code that compares a tool name with Bash alone, or that writes the Bash and PowerShell pair outside its table. A real Bash-only line says `# bash-only: <reason>`.
- A check in `lint/check_one_home.py` fails product Python that makes one of two named calls outside its home: `os.kill(pid, 0)` (home `pid_running`, `hooks/_nowindow.py`), and a read of `CLAUDE_CODE_REMOTE` (home `is_cloud`, `hooks/shared_names.py`). A real exception says `# system-home: <reason>`. It bans no other system test.

## The families

| Act | Table and reader, in `hooks/shared_names.py` unless named | What changed |
|---|---|---|
| Page database call | `PAGE_HOOK_TOOLS`, `is_page_call` | decision `page-call-one-form` |
| Session send | `SESSION_SENDS`, `session_send` | A lane brief sent with the desktop send meets the prior-work rule and the bare-id rule, and gets the hits block. A `SendMessage` that opens as a lane brief meets both rules and gets no block itself; its forward by the app is a desktop send. |
| Session start | `SESSION_STARTS` | A desktop lane start with no backed `Prior work:` line gets a note after the call. |
| Page publish | `PAGE_PUBLISH_VERBS` | The guard and the page export read one list. No verdict changed. |
| Check-in | `CI_CHECKIN_TOOLS`, `checkin_tool` | The Stop reads the fire time that a `CronCreate` result gives. |
| GitHub write | the lists in `hooks/guard_merge.py` and `hooks/guard_run_cancel.py` | A close by the GitHub connector ends the CI wait, as `gh pr close` does. |
| Shell call | `SHELL_TOOLS`; `shell_segments` in `hooks/ci_wake.py` splits the text by shell | Eight sites in the Stop checks skipped PowerShell. A PowerShell push, merge, failed try or memory write now reads as the Bash one does. |
| Stop by name | `hooks/guard_kill.py` | The Windows forms are refused (decision `a-kill-by-pid-needs-an-owned-pid`). |
| Archive, title, browser | their own files | Nothing. The search of Dec 24, 2026 found no missed name. |

- The desktop send is judged by `lane-one-topic` and `lane-step-dup` only on evidence that it can read: a live step lease, or an open pull request, that shows other work. A source that cannot be read passes with one line on stderr. The cloud send still refuses there. Its Grant line is judged as on the cloud send.
- The GitHub lists are not joined. `update_pull_request_branch` is a push to one reader and an edit to another, and one table would change a verdict.

## Off Claude

Owner, 09:12 CST Nov 13, 2026 (ruling `portable-own-features`): "i want all the features etc that i've built to be translatable across systems yanno? hence why i built my own messaging system, triage page/status, hooks etc". Owner, 11:12 CST Dec 10, 2026: "I plan on becoming code platform agnostic ie using codex/antigravity/opencode".

This section, its events and the two "Rejected" lines on a move off Claude are a session's picks (20:14 CST Dec 26, 2026), made after a plan and a refuter. The quotes above are his.

- An agent platform is one more kind of platform: the act stays on top, and that platform's part sits beside it.
- No part is built for a platform until he names one and has it installed. Until then no test can run on it.
- The largest ties to Claude, each with its home: a hook's input (`hooks/guard.py` reads it for the guard; the other hook scripts read their own) and a refusal's output (`refuse` in `hooks/guard_core.py`), the session record (decision `hooks-share-the-transcript-reader`), a judge's model call (`invoke_model` in `hooks/decision_watch.py`), the page (decision `page-moves-off-claude-artifacts`), the wake and the session id of the git mailbox (`hooks/mail.py`), session starts and sends (the families above), the hook wiring in `settings.json`, and the format of `agents/` and `output-styles/`.
- The merge tool, the leases, the lints, the git hooks and CI are plain Python, shell and git. A few read a Claude variable or folder name.

What breaks first on each, read in its docs on Dec 26, 2026 and run on none:

| Platform | Reads as is | Breaks first |
|---|---|---|
| Codex (learn.chatgpt.com/docs/hooks.md) | `AGENTS.md`, `SKILL.md` under `.agents/skills`, and the same refusal shape as our guard | A rewrite needs `permissionDecision: "allow"`, and ours sends none. An "ask" lets the call run. A file edit arrives as `apply_patch`, with its text in `command`. A new or changed hook is skipped until he trusts it. |
| OpenCode (opencode.ai/docs/instructions.md, opencode.ai/docs/build/plugins/server.md) | `AGENTS.md`, else `CLAUDE.md`; skills in `~/.claude/skills` | A refusal needs a plugin in JavaScript. The session record is a SQLite file. |
| Antigravity (antigravity.google/docs/hooks/, antigravity.google/docs/rules/) | `AGENTS.md`, `SKILL.md` under `.agents/skills` | A refusal has another shape, `{"decision": "deny"}`. A hook that crashes lets the call run. A plain `@file` line is not read in, and his global rules are one such line. |

| Event | Then |
|---|---|
| The page and the messages move off Claude (decisions `page-moves-off-claude-artifacts` and `mailbox-core-waits`) | The largest tie goes, for its own reasons. The parked lane list in decision `session-tiers` waits for it too. |
| He names a platform and has it installed | Read its docs again. Then make one refusal, such as a force push, work there from end to end. |
| That refusal works there | The session record, the model call, the session id and the wake follow, one home each. |

## Mistake and harm

- Mistake: a rule named the cloud tool only, so the same act by the desktop tool met no check. A desktop lane brief skipped five checks, prior work among them.
- Harm: on Dec 16, 2026, eight sessions started with no prior-work run, and the owner had to ask for a rerun. A closed draft held a session at its Stop on the same day.

## Still not caught

- A new or renamed tool, before the call, until its name joins the table and the settings.
- A bad desktop start, before it happens. A desktop start's brief is read after the call.
- A start that is no lane, with no prior-work run.
- A lane that a desktop session started and that holds no step lease: the topic and step rules know no work for it.
- A wrong target id typed by hand on the desktop: `target-id-in-roster` refuses on missing evidence, so it stays with the cloud send.
- A bare session id in a desktop send that is no lane brief, such as a role brief (decision `brief-ids-in-roster`).
- A brief sent by `send_later` or written by a script.
- A lane brief sent by git mail. Main reads a git-mail send (`hooks/send_text.py`, `lint/_transcript.py` `mail_sends`; PR 6010), but no brief check reads it. Lane briefs stay on `send_message`.
- A GitHub write through a connector with another server name.
- Unmeasured: how often a desktop session sends a lane brief, and whether the app sends the text that the hook rewrote. If it does not, the brief goes out with no hits, as before.

- A stop by pid on Windows, and the forms that decision `a-kill-by-pid-needs-an-owned-pid` lists as limits.
- A PowerShell write to the memory folder by a path with backslashes.
- `sim_boot_record.py` reads Bash alone, because the settings send it no PowerShell call.
- A raw process probe or cloud read in a shell or JavaScript file, through an alias, or with its signal or variable name held in a variable. An `in` test on any mapping but `os.environ`. Any of these in a test file, `tests/` or `testing/`.
- A lease keeps its own read of a dead holder. A lease has no expiry, so an unknown answer read as alive would hold it until someone lifts it (read `hooks/lease.py` `_pid_alive`).
- Some files read a process their own way (the list: note `pid-alive-copies-differ`), and `bin/wait-pid` does not cover Windows (read bin/wait-pid:16).
- Reads of a parent, a command line and a working folder still have copies in `hooks/guard_kill.py`, `hooks/git_reads.py` and `janitor/sweep.py` (read hooks/guard_kill.py:211, hooks/git_reads.py:1437, janitor/sweep.py:572).

## Cost

No new hook, process, file, timer or model call. The settings name the same tools, so each call starts the same hooks as before. A desktop lane brief now pays for the same search and lease read as a cloud one.

## Rejected

- One generic translator for every family. It would be a switch over families that share no fields.
- Any tool whose name ends in `send_message`. Another server's tool would be judged as a session send.
- A pattern in the hook settings (decision `start-session-not-pretooluse`).
- A ban on system tests outside the homes. On Dec 25, 2026, 46 product files held one, and most were right, so the list of exceptions would be longer than the rule.
- One shared reader of hook input, or one reader for every read of the session record, built for a move off Claude. It rewrites working guards, and no second platform can test it.
- A folder of links or settings for a platform that he does not run. Its copies drift.
- A new folder tree with one module per platform. The parts sit beside their act, so a reader finds both in one place.

Kind: build
Plan: docs/decisions/tool-names-one-table.md#the-ruling (all)
