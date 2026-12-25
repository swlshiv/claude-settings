# A session title opens with a code that says whether the owner must act, then the repo and the role

Question: how does the owner see, from the session list, which sessions need him?

Outcome: he reads the list and knows which session to open, without opening each one.

Kind: process
Home: hooks/title_status.py

## Status

Ruled by the owner. Built.

## The ruling

Each ruling is stated once, with its date. Each entry is a ruling, except the one marked grant. A quote is the owner's own words, kept whole where the words still stand.

- owner, 2026-12-13 18:48 CST: one status for a session that waits on him, apart from one for a session that waits on pull requests, so it is clear which sessions need his attention. Words: "i'd prefer one status for wiating on me vs on just prs yanno it needs to be clear which needs my attneiotn?"
- owner, 2026-12-13 18:48 CST: the code goes in front of the title, not behind it, and the codes are tight acronyms. The codes stay out of CLAUDE.md. Words: "firstly it should for sure be a prefix not suffix, second, i think we need like tight acronmys in a sense maybe too so be creative" and "no way it needs to be in claude.md i think".
- owner, 2026-12-16 21:49 CST: no emojis, because they are not Windows friendly. Words: "no emojis they're not windows friednly".
- owner, 2026-12-21 21:28 CST: use `!!`, not `!YOU`. Words: "do !! rather than !YOU".
- owner, 2026-12-21 23:41 CST: his message clears `!!` and `??`. He asks how the other codes get cleared. Words: "that makes sense for !! ?? to be cleared but how does rev mq fin or wait held always get cleared by me tpying like i feel liek theres osme nuance here".
- owner, 2026-12-22 14:51 CST (grant): go ahead and build the set. Word: "go".
- owner, 2026-12-23 19:28 CST: lanes do not retitle themselves live. Words: "lanes arent really live retitling themselves".
- owner, 2026-12-23 20:18 CST: the whole titles of lanes, which were to show what sessions are doing, never get relabeled, so prefixes alone are not enough. Words: "not only that the whole titles of lanes as discussed which were to be relabeled to show what sessions are actually doing (so not just prefixes) never seem to be getting relabeled" (quoted whole but for his typed correction of "dont only").
- owner, 2026-12-23 23:58 CST, typed in a cloud session: the titles should work in every kind of session. Words: "no fix it lol it should be able to work everywhere".
- owner, 2026-12-24 12:18 CST: he reads session titles in two lists, the claude.ai list (web and phone) and the desktop app's list. Both count.
- owner, 2026-12-24 13:33 CST: the codes `rev` and `mq` update often and well, but the session's label never updates. Words: "currently the rev, mq, etc update itself often and well but the actual label of the sesssion never updates".
- owner, 2026-12-24 15:26 CST: a session needs a hierarchy, because it can be waiting, in review, in the merge queue, or have a question for him. The code shown follows the hierarchy. Words: "also i think we need a hierarchy because sometimes a session is wiating, in review, in mq, has a questino for me, etc," and "(for prefixes)".
- owner, 2026-12-24 15:32 CST: a `bz` code shows a session that is actively working. `held` becomes `park`. Words: "can i get a bz to show it's actively working too? also held vs wait seem a litlte obscure let's call held park instead".
- owner, 2026-12-24 15:32 CST: a cloud session gets `-c` after its repo short name, and a local session gets none. Each repo has a short name, and an unnamed repo takes its first two letters. Two repos with the same letters take `1` and `2`, until he addresses it (his example: degen and depo as `de1` and `de2`). He said the order he was shown was fine.
- owner, 2026-12-24 15:54 CST: a cloud session's repo carries `-c` inside the brackets, as in `mq [dg-c]` for a cloud session in the merge queue in degen. He wants limits on titles, so each title shows exactly what he needs to see. He suggested a maximum near 45 characters, and asked for slightly less if possible. His example title was "?? - claude-settings grants and fences review". Words: "let's do it this way mq [dg-c] for a cloud session in merge queue in degen, vs bz cs: for a busy local claude settings session, does that stylism make sense? and then <what's it doing> let's have that have some restrictions so that it has exactly what i need to see a proper title ... i'm thinking \"?? - claude-settings grants and fences review\" is a good max character limit (if anything slightly less)".
- owner, 2026-12-24 16:00 CST: a lane that takes a role's lease or hat carries the role in its title, after the repo, as in `mq [dg-c] triage:`. He proposed that form. He did not agree to it: he asked whether it looked right. Words: "I do think if a lane takes the lease/hat of a role like coordinator or triage it should be part of its title so mq [dg-c] triage:\n\nbz [cs] coordinator: <txt>\nbz [dg] : <txt>\n\nwould be like the completely correct stylisms, does that look right?" (the line breaks are written as `\n`; the role word is `coo`, ruled below).
- owner, 2026-12-24 16:02 CST: the code for waiting is `W8`, and the old `wait` reads as `W8`. The words of a title are in Title Case. The role word for coordinator is `coo`. Words: "change to W8"; "ideally title case, Grants and Fences Review"; "Wake Fixes"; "lets do coo".

## The design

Form:

- Local: `<code> [<repo>] <role>: <words>`.
- Cloud: `<code> [<repo>-c] <role>: <words>`.
- No role: `<code> [<repo>]: <words>`.
- No code: drop the code and its space.
- Examples: `mq [dg-c] triage: <words>`, `bz [cs] coo: <words>`, `bz [dg]: <words>`.

Codes, highest first. When two codes are true, the higher one shows:

| Code | It means |
|---|---|
| `!!` | stopped until the owner acts |
| `??` | a question or an offer waits, and work is not stopped |
| `bz` | a turn is running, or the session's own agents or workflows are running |
| `park` | the owner told it to wait |
| `rev` | its pull request is in review |
| `mq` | its pull request is in the merge queue |
| `W8` | waiting on something outside the session: another session, a usage limit, a busy machine, or a run of checks |
| `fin` | done, safe to archive |

A title with no code means the session is working, or has nothing to say. Old titles still read: `held - x` reads as `park`, `wait - x` reads as `W8`, and `code - words` reads as before.

Words. The words after the code say what the session is doing now. They change when that changes. Each rename or check line asks for them written fresh. The words name the thing being worked on, not the step of the moment. They front-load the distinctive word. They hold no repo name, no `Lane <slug>:`, no PR, card or item number, and no state word that the code already says. The words are in Title Case. The rename check does not judge case. (Pick.)

Length. The whole title, ending included, is at most 40 characters. (Pick: his example is 45 characters, and he asked for slightly less. The session list shows about 40 characters beside a PR badge.) The cap has one home, in `hooks/title_status.py`.

Roles. The role words are `coo` (coordinator), `triage` and `consultant`. A session shows its role while it holds that role's lease or hat. It drops the role when it gives the lease or hat back. A lane has no role. An old role title converts: "claude-settings Triage - C1" becomes "[cs] triage: <words> - C1" (in a cloud session, "[cs-c]"). An ending such as " - C1" stays.

Repo names. The short names have one home, in `hooks/title_status.py`: claude-settings `cs`, degen `dg`, banchi `bc`, home `ha`, mailaudit `ma`. An unnamed repo takes the first letter of each of its first two words, split on `-`, `_`, `.` or `,`. A one-word name takes its first two letters. (Pick.) A derived name that equals a table value takes a number, such as `ma2`. (Pick.) A test over `docs/children.txt` (`lint/children.py`) goes red when two registered repos with no short name clash. It asks for rows such as `de1` and `de2`.

The hook does not work out the repo from folders. In a cloud session whose start folder is a parent of two clones, that fails. The full printed line carries the short-name rows and the rule. The short line does not. The full line tells the session to fill in `<repo>` for the repo its work is in, and to keep the repo the title has unless the work moved.

## When a title changes

- `bz` is set with a turn's first tool call, unless a higher code applies. At the end of the turn, the session sets the code that is then true. A turn that a message no person typed starts may not set `bz` (see Limits).
- The other codes are set at the end of a turn, never in the middle of work. Only the end of a `!!` or `??` comes earlier, with the owner's message.
- The owner's message ends only `!!` and `??`. The message hook prints the rename line (`title_line` in `hooks/local_time.py`), and the session renames itself in that turn. `rev`, `mq`, `W8` and `fin` change when the work changes. `park` changes when he lifts the hold.
- A session renames itself when its code, or what its words say, is no longer true.
- A message that no person typed, such as a CI event, a check-in or another session's message, ends no code and lowers none. It prints no title line, except in two cases (see Limits).
- `fin` only when no work is left. A merge does not show that by itself.
- A turn that needs no other tool skips `bz`. A desktop session with no title yet still gets the start line.

## What prompts a rename

No rules file carries the codes. A printed line does:

- each message the owner types (`message_line` in `hooks/title_status.py`): the rename that drops `!!` or `??`, else a check of the whole title, done at the end of the turn. A desktop session with no title yet gets a start line;
- each next-step box, on the desktop or in the cloud (`wrap_up_line` in `hooks/title_status.py`): `!!` when the session marks itself blocked, `??` for any other question, else a check of the whole title;
- a pull request opened (`rev`), from a hook that runs only on a shell call whose text holds `create`;
- the merge tool's enqueue line (`mq`) and its after-merge run (`fin`).

Under a title that already has the form, the typed-message, next-step box and Stop lines give the form and the codes only. The `rev`, `mq` and `fin` lines pass no old title, so they always give the full rules (`rules` in `hooks/title_status.py`).

`park` and `W8` have no signal. The session sets them from the list that each printed line carries.

## Enforced

A PreToolUse hook on the two rename tools refuses a title that:

- is over 40 characters;
- has a code that is not in the list;
- has the wrong form for cloud or local;
- has `#<number>`, `PR <number>` or `card <number>` in its words;
- starts its words with `Lane `.

The refusal states the rule. The owner asked for these restrictions. A title the owner types himself does not pass through this hook.

The rename check is the only new hook. It costs one process per rename call, writes no file, and is silent on any error (`hooks/test_title_status.py`). `bin/lane-start` prints the new form for the cloud starts it makes (`cloud_title` in `hooks/title_status.py`).

## Backstop

In `hooks/stall_watch.py`, `stop()` checks the title. If the title is still `bz`, and the session has no open agent of its own and no open local workflow task, the stop blocks once and asks for the end code. `stop_hook_active` prevents a loop. A background shell does not count. A Workflow launch shows as a task with status `async_launched`, a `taskId` and `taskType` `local_workflow`, and no `isAsync` or `agentId`. The backstop is silent when the title has another code, in a terminal session, or while an agent or workflow is open. (Pick.) It reads the transcript backward to the newest title, in the Stop hook that already runs.

## Picks

These are the lane's picks. The owner did not rule them.

- The order puts `bz` under `??` and above `rev` and `mq`. So `bz` never hides a question, and a session with an open pull request can still show `bz`.
- `W8` sits above `fin` and below `mq`.
- The 40-character cap, and the words rule.
- The form when there is no role or no code.
- The letters for an unnamed repo, and the number that breaks a clash.
- The backstop in `stop()`.

## Limits

- No hook that sets a title is built. A hook can rename: measured 13:56 CST Dec 24, 2026, in one desktop session, a PostToolUse hook of type mcp_tool (server ccd_session_mgmt, tool set_session_title, session_id `self`) renamed it with no model call. A command run by an agent the session started fired it and renamed that session. A settings file written mid-session reached another running session. But such a hook only copies text from the event's JSON: it cannot write the words or pick the code.
- The cloud rename tool rejects `self` (measured 14:00 CST Dec 24, 2026).
- The desktop app's session list does not show the `sessionTitle` a hook gives when a message arrives (Claude Code docs, `hooks`). Measured 11:49 to 11:57 CST Dec 23, 2026, in one desktop session: the title reached the transcript, the session's record in the app kept `??`, and the next-step box, which reads the transcript, saw no code.
- A queue merge while the session sleeps leaves `mq` until its check-in or its next turn, because only the merge tool's after-merge run prints the `fin` line (`say_title_line` in `merge/merge.py`).
- The lines print in a desktop or a cloud session (`rename_tool` in `hooks/title_status.py`). A terminal session has no rename tool, so it gets none.
- A desktop rename does not always reach the claude.ai name. Measured 12:40 CST Dec 24, 2026: one probed desktop session had no `mcp__claude-code-remote__set_session_title` tool (of that server it had only list_events), and claude.ai can keep the default "Chat on <machine>" though the session renamed itself on the desktop. A later probe session that day, renamed by its hook, showed that name in the claude.ai list (one session, session_01MVD32MNmTHZEfActCspqS1). The cause of the difference is unknown. A cloud session set an archived desktop probe session's claude.ai name once, at 12:45 CST that day. Nothing is built to do that.
- A cloud session writes no custom-title record. Its title is the one its own rename call gave (`title_in` in `hooks/title_status.py`). One that never renamed itself has no title to read, so its box line asks it to read its own.
- The hooks send an agent no line: the session it runs in renames itself.
- A title check can print for a check-in the session set, when its record is not on disk yet and the call that set it is before the transcript's last 1 MiB: telling it apart would need a further read of the transcript. A check-in set by create_trigger is not read back at all, so it can print one too; whether such a fire arrives in the same session is unmeasured.
- The shapes of the cloud event frames (`CLOUD_EVENT_HEADS` in `hooks/shared_names.py`) come from a probe, not from a seen transcript.
- A desktop session with no title to read gets the start line, also when its title is only outside what the hook reads.
- A cloud rename that the check refused is still in the transcript, so it reads as the title until the next rename.
- A check-in the session set, with a text under 20 characters, can still end `!!` or `??`, or print a title check: it is too short to match.
- When the hook is given no title and the transcript's last 1 MiB holds none, the code stays.
- A stale `bz` can stay after an interrupted or limit-ended turn.
- A message no person typed prints no title line, except in two cases. (1) A peer message that starts "Another Claude session sent a message:" and is followed by a cross-session-message tag prints one. Under `??` or `!!`, that line is the rename that drops the code. Whether the harness sends that form is unmeasured (the open debt on other notices saved to the mailbox). (2) A send_later check-in whose call is older than the transcript tail prints a title check (see the check-in bullet above). A turn that such a message starts gets no `bz` line, except in those two cases. The Stop backstop (Backstop section) still catches a `bz` that is set at the stop.
- Two unlisted, unregistered repos can show the same short name. The children test checks only registered repos.
- The short line (new-form title) lists the codes without their meanings, so a session that has seen only short lines has no meaning for `park` or `W8` in context.

## Cost

Per typed message: no new process and no file written (`hooks/test_title_status.py`), and no further read of the transcript: the title is the one the hook is given, else the one in the transcript's end that the message hook already reads (`hooks/test_feedback_inbox.py`). Under a `!!` or `??` it also reads back through the transcript, for a check-in the session set and for the code underneath. Each typed message of a desktop or cloud session also puts a title line in its context: under 700 characters when the title in hand has the form, else the full rules (about 1,700 characters), as `hooks/test_title_status.py` pins for the short one. A message no person typed puts none. Per shell call whose text holds `create`: one hook process and no child process, in every kind of session; it speaks only when the call opened a pull request in a desktop or cloud session (`hooks/test_title_status.py`). Per next-step box: at most one process, which reads the end of the transcript and writes no file (`hooks/test_title_status.py`). Per title change: at most one rename call by the session. Each next-step box of a titled desktop session, and of a cloud session, also puts a line in its context, of the same two sizes (`hooks/test_title_status.py`). Per rename call: at most one process and no file written (`hooks/test_title_status.py`). Per Stop with no open agent or workflow, in a desktop or cloud session, the backstop reads the transcript backward to the newest title, in the hook that already runs; that time is unmeasured.
