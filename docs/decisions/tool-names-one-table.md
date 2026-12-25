# Each act a check judges has one table of tool names, for every platform

## The ruling

Owner, 16:50 CST Dec 24, 2026 (ruling `own-tool-name-translator`): "expand its scope after it solves it to have all kinds of "derived translator" helppers in a sense". Owner, 00:38 CST Dec 25, 2026 (ruling `own-translator-every-family`, waiting page card 1393, option c, every family): "ensure as part of this it's cloud/local/mac/windows/softwares/platforms as much as it can be is kidna the goal".

- No check is skipped because a tool has another name on a computer or in the cloud.
- One act has one table of tool names, and one small reader gives the plain form. The families share no fields, so there is no one reader for all of them.
- A list that repeats a table is derived from it. A new name goes in the table, and in the hook settings, which hold exact names (decision `start-session-not-pretooluse`).

## The families

| Act | Table and reader, in `hooks/shared_names.py` unless named | What changed |
|---|---|---|
| Page database call | `PAGE_HOOK_TOOLS`, `is_page_call` | decision `page-call-one-form` |
| Session send | `SESSION_SENDS`, `session_send` | A lane brief sent with the desktop send meets the prior-work rule and the bare-id rule, and gets the hits block. A `SendMessage` that opens as a lane brief meets both rules and gets no block itself; its forward by the app is a desktop send. |
| Session start | `SESSION_STARTS` | A desktop lane start with no backed `Prior work:` line gets a note after the call. |
| Page publish | `PAGE_PUBLISH_VERBS` | The guard and the page export read one list. No verdict changed. |
| Check-in | `CI_CHECKIN_TOOLS`, `checkin_tool` | The Stop reads the fire time that a `CronCreate` result gives. |
| GitHub write | the lists in `hooks/guard_merge.py` and `hooks/guard_run_cancel.py` | A close by the GitHub connector ends the CI wait, as `gh pr close` does. |
| Archive, title, browser | their own files | Nothing. The search of Dec 24, 2026 found no missed name. |

- The desktop send is judged by `lane-one-topic` and `lane-step-dup` only on evidence that it can read: a live step lease, or an open pull request, that shows other work. A source that cannot be read passes with one line on stderr. The cloud send still refuses there. Its Grant line is judged as on the cloud send.
- The GitHub lists are not joined. `update_pull_request_branch` is a push to one reader and an edit to another, and one table would change a verdict.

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
- A send by git mail. Pull request 5082 holds that reader, and decision `mailbox-core-waits` holds the pull request.
- A GitHub write through a connector with another server name.
- Unmeasured: how often a desktop session sends a lane brief, and whether the app sends the text that the hook rewrote. If it does not, the brief goes out with no hits, as before.

## Cost

No new hook, process, file, timer or model call. The settings name the same tools, so each call starts the same hooks as before. A desktop lane brief now pays for the same search and lease read as a cloud one.

## Rejected

- One generic translator for every family. It would be a switch over families that share no fields.
- Any tool whose name ends in `send_message`. Another server's tool would be judged as a session send.
- A pattern in the hook settings (decision `start-session-not-pretooluse`).

Kind: build
Plan: docs/decisions/tool-names-one-table.md#the-ruling (all)
