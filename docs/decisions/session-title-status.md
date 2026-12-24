# A session title opens with a code that says whether the owner must act

Question: how does the owner see, from the session list, which sessions need him?

Outcome: he reads the list and knows which session to open, without opening each one.

Kind: process
Home: hooks/title_status.py

## The ruling

Owner, 18:48 CST Dec 13, 2026, typed in the title-status lane's chat:

- "i'd prefer one status for wiating on me vs on just prs yanno it needs to be clear which needs my attneiotn?"
- "no way it needs to be in claude.md i think"
- "firstly it should for sure be a prefix not suffix, second, i think we need like tight acronmys in a sense maybe too so be creative"

Owner, same chat: "no emojis they're not windows friednly" (21:49 CST Dec 16), "do !! rather than !YOU" (21:28 CST Dec 21), and "go" (14:51 CST Dec 22), the sign-off to build the set below. On what a message of his removes, 23:41 CST Dec 21: "that makes sense for !! ?? to be cleared but how does rev mq fin or wait held always get cleared by me tpying like i feel liek theres osme nuance here".

Owner, 19:28 and 20:18 CST Dec 23, typed in the same chat: "lanes arent really live retitling themselves", and "not only that the whole titles of lanes as discussed which were to be relabeled to show what sessions are actually doing (so not just prefixes) never seem to be getting relabeled" (quoted whole but for his typed correction of "dont only").

Owner, 12:18 CST Dec 24, 2026: asked which list he reads session titles in, he said both: the claude.ai list (web and phone) and the desktop app's list. So both lists count.

Owner, 13:33 CST Dec 24, 2026: "currently the rev, mq, etc update itself often and well but the actual label of the sesssion never updates". The check line on each typed message was added the same day, in the coordinator's brief to this lane.

The set and the order are the lane's plan, which the sign-off accepted.

Owner, 15:26 CST Dec 24, 2026, typed in the parent session's chat: "also i think we need a hierarchy because sometimes a session is wiating, in review, in mq, has a questino for me, etc," and "(for prefixes)". Ruled, not built yet: the code on a session's title, for the prefix, follows the hierarchy in The codes.

Owner, 15:32 CST Dec 24, 2026, typed in the parent session's chat: "can i get a bz to show it's actively working too? also held vs wait seem a litlte obscure let's call held park instead". Ruled, not built yet: a code `bz` shows a session that is actively working. The code `held` is renamed `park`. The place of `bz` in the hierarchy is not ruled yet.

Owner, 15:32 CST Dec 24, 2026, typed in the parent session's chat: "that order is fine, can the prefix also have a second part which is a cheeky in brackets [c] if its a cloud session after it's prefix (locals get none) and a short repo name so if i have a cloud session in claude settings that has a question for me i'd love to see "`?? [c] cs: <dynamic text here>`" and if a repo isn't yet coded to have a two letter subname it just takes the first letters of its repo (and if there's duplicates say i have a repo degen and depo it'd be de1 and de2 till i address) degen would be dg, banchi bc, home would be ha, mailaudit would be ma". Ruled, not built yet:

- The hierarchy, highest first, is `!!`, `??`, `park`, `rev`, `mq`, `wait`, `fin`. "That order" is the order he was shown, where `held` is now `park`.
- The prefix has a second part. A cloud session adds `[c]` after the code. A local session gets none. Then comes a short repo name: `?? [c] cs: <text>`, where `cs` is claude-settings.
- The repo names are `cs` for claude-settings, `dg` for degen, `bc` for banchi, `ha` for home and `ma` for mailaudit. A repo with no name yet takes the first two letters of its name. If two repos get the same letters, they take `1` and `2` after them (his example: degen and depo as `de1` and `de2`) until the owner addresses it.

## The codes

A title is `<code> - <title>`. A title with no code means the session is working, or has nothing to say. When two codes are true, the one higher in this list shows.

| Code | It means |
|---|---|
| `!!` | stopped until the owner acts |
| `??` | a question or an offer waits, and work is not stopped |
| `held` | the owner told it to wait |
| `rev` | its pull request is in review |
| `mq` | its pull request is in the merge queue |
| `wait` | waiting on another session, an agent, a usage limit or a busy machine |
| `fin` | done, safe to archive |

The words after the code say what the session is doing now, and change when that changes. Each rename or check line asks for them written fresh. It names an old title only as the old one, never as the title to set (`reminder` and `check_line` in `hooks/title_status.py`). An ending such as ` - C1` and a standing role name stay. The one home of the codes and the separator is `hooks/title_status.py`.

## When a title changes

- A code is set at the end of a turn, never in the middle of work. Only the end of a `!!` or `??` comes earlier, with the owner's message.
- The owner's message ends only `!!` and `??`. The message hook prints the rename line (`title_line` in `hooks/local_time.py`), and the session renames itself in that turn. `rev`, `mq`, `wait` and `fin` change when the work changes, and `held` when he lifts the hold.
- A session renames itself when the code, or what the words say, is no longer true.
- A message that no person typed, such as a CI event, a check-in or another session's message, ends no code.
- `fin` only when no work is left. A merge does not show that by itself.

## What prompts a rename

No rules file carries the codes. A printed line does:

- each message the owner types (`message_line` in `hooks/title_status.py`): the rename that drops `!!` or `??`, else a check of the whole title, done at the end of the turn;
- each next-step box, on the desktop or in the cloud (`wrap_up_line` in `hooks/title_status.py`): `!!` when the session marks itself blocked, `??` for any other question, else a check of the whole title;
- a pull request opened (`rev`), from a hook that runs only on a shell call whose text holds `create`;
- the merge tool's enqueue line (`mq`) and its after-merge run (`fin`).

`held` and `wait` have no signal. The session sets them from the list that each printed line carries.

## Limits

- No hook that sets a title is built. A hook can rename: measured 13:56 CST Dec 24, 2026, in one desktop session, a PostToolUse hook of type mcp_tool (server ccd_session_mgmt, tool set_session_title, session_id `self`) renamed it with no model call. A command run by an agent the session started fired it and renamed that session. A settings file written mid-session reached another running session. But such a hook only copies text from the event's JSON: it cannot write the words or pick the code.
- The cloud rename tool rejects `self` (measured 14:00 CST Dec 24, 2026).
- The desktop app's session list does not show the `sessionTitle` a hook gives when a message arrives (Claude Code docs, `hooks`). Measured 11:49 to 11:57 CST Dec 23, 2026, in one desktop session: the title reached the transcript, the session's record in the app kept `??`, and the next-step box, which reads the transcript, saw no code.
- A queue merge while the session sleeps leaves `mq` until its check-in or its next turn, because only the merge tool's after-merge run prints the `fin` line (`say_title_line` in `merge/merge.py`).
- The lines print in a desktop or a cloud session (`rename_tool` in `hooks/title_status.py`). A terminal session has no
  rename tool, so it gets none. Owner, 23:58 CST Dec 23, 2026, typed in a cloud session: "no fix it lol it should be
  able to work everywhere".
- A desktop rename does not always reach the claude.ai name. Measured 12:40 CST Dec 24, 2026: one probed desktop session had no `mcp__claude-code-remote__set_session_title` tool (of that server it had only list_events), and claude.ai can keep the default "Chat on <machine>" though the session renamed itself on the desktop. A later probe session that day, renamed by its hook, showed that name in the claude.ai list (one session, session_01MVD32MNmTHZEfActCspqS1). The cause of the difference is unknown. A cloud session set an archived desktop probe session's claude.ai name once, at 12:45 CST that day. Nothing is built to do that.
- A cloud session writes no custom-title record. Its title is the one its own rename call gave (`title_in` in
  `hooks/title_status.py`). One that never renamed itself has no title to read, so its box line asks it to read its own.
- The hooks send an agent no line: the session it runs in renames itself.
- A title check can print for a check-in the session set, when its record is not on disk yet: telling it apart would need a further read of the transcript.
- A desktop session with no title to read gets no title check on a message.
- A check-in the session set, with a text under 20 characters, can still end `!!` or `??`: it is too short to match.
- When the hook is given no title and the transcript's last 1 MiB holds none, the code stays.

## Cost

Per owner message: no new process and no file written (`hooks/test_title_status.py`), and no further read of the transcript: the title is the one the hook is given, else the one in the transcript's end that the message hook already reads (`hooks/test_feedback_inbox.py`). Under a `!!` or `??` it also reads back through the transcript, for a check-in the session set and for the code underneath. Each typed message of a desktop session with a title, and of a cloud session, also puts a check line in its context. Per shell call whose text holds `create`: one hook process and no child process, in every kind of session; it speaks only when the call opened a pull request in a desktop or cloud session (`hooks/test_title_status.py`). Per next-step box: at most one process, which reads the end of the transcript and writes no file (`hooks/test_title_status.py`). Per title change: at most one rename call by the session. Each next-step box of a titled desktop session, and of a cloud session, also puts a line in its context (`hooks/test_title_status.py`).
