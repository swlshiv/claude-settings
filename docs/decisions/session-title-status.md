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

The set, the order and the cadence are the lane's plan, which the sign-off accepted.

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

The rest of the title never changes with a code. The one home of the codes and the separator is `hooks/title_status.py`.

## When a title changes

- A code is set at the end of a turn, never in the middle of work.
- The owner's message removes only `!!` and `??`. A hook does it, with no model call. `rev`, `mq`, `wait` and `fin` change when the work changes, and `held` when he lifts the hold.
- A session renames itself only when the code it should show differs from the one it shows.
- A message that no person typed, such as a CI event, a check-in or another session's message, removes no code.
- `fin` only when no work is left. A merge does not show that by itself.

## What prompts a rename

No rules file carries the codes. A printed line does, at the moments a code changes:

- the next-step box (`!!` when the session marks itself blocked, `??` for any other question);
- a pull request opened (`rev`), from a hook that runs only on a shell call whose text holds `create`;
- the merge tool's enqueue line (`mq`) and its after-merge run (`fin`).

`held` and `wait` have no signal. The session sets them from the list that each printed line carries.

## Limits

- A hook can set a title when a message arrives, not when a turn ends (Claude Code docs, `hooks`: `sessionTitle` is read on `UserPromptSubmit` and `SessionStart`). So a turn-end code is the session's own rename, one tool call.
- Unproven until seen: whether the desktop app's session list shows a title that a hook set. If it does not, the session's next turn-end rename corrects the title.
- A queue merge while the session sleeps leaves `mq` until its check-in or its next turn.
- The lines work only in a desktop session. A cloud or command-line session has no next-step box.
- An agent cannot rename the session it runs in, so the hooks send it no line.
- A check-in the session set, with a text under 20 characters, can still remove `!!` or `??`: it is too short to match.
- When the hook is given no title and the transcript's last 1 MiB holds none, the code stays.

## Cost

Per owner message: no new process and no file written (`hooks/test_title_status.py`), and no further read of the transcript: the title is the one the hook is given, else the one in the transcript's end that the message hook already reads (`hooks/test_feedback_inbox.py`). Under a `!!` or `??` it also reads back through the transcript, for a check-in the session set and for the code underneath. Per shell call whose text holds `create`: one hook process and no child process, in every kind of session; it speaks only when the call opened a pull request in a desktop session (`hooks/test_title_status.py`). Per next-step box: at most one process, which reads the end of the transcript and writes no file (`hooks/test_title_status.py`). Per code change: at most one rename call by the session.
