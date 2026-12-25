# Plan: missed-answer check on the hosted page

Status: acts 1 and 2 built (code on lane/missed-answer-check at a8388484cf). Act 1's trigger moves to second sight; the code does not have that yet and follows on lane/missed-answer-check. Act 3 not built; act 4 is the record rewrite. Base: origin/main 7b0ede22ac, origin/roadmap 827b0df4f0. Ruling `own-missed-answer-with-page-move` (owner, 2026-12-24 18:28 CST): the missed-answer check can be part of the move of the page off claude artifacts. Building it before the cutover is this lane's own choice. Step `return-path-p3` closes into `page-moves-off-artifacts` when this lands. Lane `missed-answer-check-tests` writes the tests listed below.

Refuter: refuter (model not recorded), 2026-12-24, revise (run a03ed436e924c2e31). It read the first draft, not this text; its changes are in this text.

## Cases still missed

| Case | Caught today by | Caught after this plan by |
|---|---|---|
| No session runs in the repo | Nothing | Act 3 |
| Waiter ended, hung, or started without `--also` | The writer's own `mail read` at its next turn | Acts 1, 3 |
| Take refused (`private`, `body`, and so on); mail stays open | The writer's report | Act 3 |
| Taken, not passed on to the step's lane | The Stop guard, only for a pick that saved a note | Act 3, then act 2 |
| Marked read or closed, never sent to the step's lane | `answer-undelivered`, which loses its trigger at cutover | Act 2 |
| Sent to a cloud lane that never took it | Chat view; the roadmap build's `stalled step` line | Left out; no new check |

## Acts, in order

No time bound and no number. The trigger is second sight (act 1). This plan sets no row in `hooks/limits.json`. The row the code has today goes when the code follows.

1. **Turn-start line for page mail on second sight** (`hooks/mail.py`, `turn_start_lines`). Built on a time trigger in `page_overdue`; the second-sight trigger is not in the code yet. Add `repo/<owner>-<repo>` to the one existing grep. Print one line only for page mail on second sight: mail that was already in the session's saved listing at its previous turn start and is still open. Give its count, oldest age, and "tell the triage holder, or take `lease/triage` if it is free". No answer text. An unknown age prints as unknown. `own_addrs` stays unchanged, so fresh page mail stays unlisted (`PageMailNotOwn`). Only the held mailbox PR 5082 waits on him (owner, 2026-12-21 20:03 CST); this act needs no sign-off of his.
2. **Built** (`stale_pages.py` `judge_answers`; `store_write.py` `pass_on`, `push_and_pass_on`, `step_files`). **Store writer names what to pass on** (`stale_pages.py`, `store_write.py`, `bin/mail`). Split the judging part of `unread_mode` into one function over docs in memory; the command line calls it until every repo moves. After a successful push, `store_write.main` and `mail take` print its lines for the docs that write touched only: `notify-step-lane`, `answer-undelivered`, `answer-needs-reply`. Read steps from the same store commit with `step_files` (`lint/ruled_store.py` `step_path` and `_batch_blobs`; this text named `step_blob`, which the code does not use). No step: print the existing `note:` line. A failure prints `unknown:` and never undoes the write.
3. **Not built.** The age words and the "not passed on" card are not in `skills/waiting-page/page.html`, and `hostDb` is not in the code yet (slice 2 of `page-moves-off-claude-artifacts`). The sent-card age words are being built in lane `sent-card-age`. **Card words on the hosted page** (`skills/waiting-page/page.html`, hosted page only).
   - In `hostDb` `derive`, read `openMail()`, not `raw.mail`, so a taken answer does not count.
   - Not picked up: its mail is still open.
   - Picked up, not passed on: taken, with no `read` receipt at or after `askedAt`, and no `answered` or `filed` receipt. Those two count as handled.
   - An ask uses its own `read` field, not `rcOf`, which compares with `at` and so reads a later follow-up as read.
   - Skip closed items, answers with no item, and park answers. Asks and answers before a start date are not counted, as `READ_FROM` does.
   - Each sent card shows its age in words in the slot of "Read by triage" (`receipt`): "not picked up, 2 h", or "picked up, not passed on, 2 h". No top strip; no time bound is copied into the page.
   - Redraw on a 304 too, so the words move with time. After a failed read, say "as of <last good read>". Each screen gets a verdict per size and theme (skill `design-review`).
4. **Records.** Rewrite in place: `SKILL.md` "Read the answers", `routing-and-sessions.md` "Tell the step's lane", and decisions `page-moves-off-claude-artifacts` and `session-messages`.

## Cost

- Act 1: one more grep path when the mailbox has moved; no process beyond the turn-start run; no file.
- Act 2: at most two short git reads per store write; no file.
- Act 3: no request, process or timer. A scan of the open answers on each page read, which already runs on the 30 s poll.

## Tests, red first on 7b0ede22ac

Time in tests is synthetic.

- `page.test.mjs`: an open answer shows its age; a `read` after its ask clears it; taken with no receipt reads "not passed on"; a receipt older than a follow-up does not clear it; Undo clears; a read mark never raises it; `answered` and `filed` count as handled; asks before the start date are not listed; time passing on 304s alone moves the words.
- `test_store_write.py`: a touched doc prints its lane to tell; a close with no recorded send prints `answer-undelivered`; a recorded send prints nothing; an untouched closed item prints nothing; a failed step read prints `unknown:` and keeps the write.
- `test_mail.py`: page mail already in the saved listing at the previous turn start and still open gives one line; page mail first seen at this turn start gives none; another repo's gives none; an unknown age prints as unknown; an unmoved mailbox costs one git process and writes no file.
- `test_stale_pages.py` stays green. Merge under `merge-practices` M3 and M6.

## Risks and the pick

- Several sessions may print act 1's line at once; the lease and the one-time take stop double handling.
- Old open answers stay hidden only through the start date. Fix that date before the build.
- Pick (this lane, after refuter a5abaebcbe3400ff4 found the no-number route): act 1 uses second sight and no time bound. A session may not pick a number (decision `outsider-fixed-numbers`). The route gives up two things: a session with one turn says nothing, and a session with long gaps speaks late. How long an answer of his waits is unmeasured.
- Pick (this lane; a refuter's simpler route, not an open question): no top notice when no session is live. The card shows the age. A phone alert needs a Worker timer, which the timer rule (`outcomes-mechanize-rules`) bars unless its record shows it saves more than it costs.

## Retire

- At claude-settings' cutover: its comment-wake `--unread` step and its `woke` writes.
- After the last repo moves: the `--unread <dir>` command and the `woke` field. Keep the judging function, receipts and `--close-batch`.
