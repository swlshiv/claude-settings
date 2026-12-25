# Plan: missed-answer check on the hosted page

Status: acts 1 and 2 built in PR 5814 (open; its head is commit 9c7ac31862). Act 1 uses second sight. Act 3 built at commit eb836f574a, on the sent-card-age branch, not yet on main: the card words are in `skills/waiting-page/page.html`. Act 4 is the record rewrite, not done. Base: origin/main 7b0ede22ac, origin/roadmap 827b0df4f0. Ruling `own-missed-answer-with-page-move` (owner, 2026-12-24 18:28 CST): the missed-answer check can be part of the move of the page off claude artifacts. Building it before the cutover is this lane's own choice. Step `return-path-p3` closes into `page-moves-off-artifacts` when this lands. Lane `missed-answer-check-tests` writes the tests listed below.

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

No time bound and no number. The trigger is second sight (act 1). This plan sets no row in `hooks/limits.json`.

1. **Turn-start line for page mail on second sight** (`hooks/mail.py`, `page_still_open`, `turn_start_lines`). Built. Add `repo/<owner>-<repo>` to the one existing grep. Print one line only for page mail on second sight: mail that was already in the session's saved listing at its previous turn start and is still open. Give its count, oldest age, and "tell the triage holder, or take `lease/triage` if it is free". No answer text. An unknown age prints as unknown. `own_addrs` stays unchanged, so fresh page mail stays unlisted (`PageMailNotOwn`). Only the held mailbox PR 5082 waits on him (owner, 2026-12-21 20:03 CST); this act needs no sign-off of his.
2. **Built** (`stale_pages.py` `judge_answers`; `store_write.py` `pass_on`, `push_and_pass_on`; `ruled_store.py` `step_files_at`). **Store writer names what to pass on** (`stale_pages.py`, `store_write.py`, `bin/mail`). Split the judging part of `unread_mode` into one function over docs in memory; the command line calls it until every repo moves. After a successful push, `store_write.main` and `mail take` print its lines for the docs that write touched only: `notify-step-lane`, `answer-undelivered`, `answer-needs-reply`. Read steps from the same store commit with `step_files_at` (`lint/ruled_store.py`). No step: print the existing `note:` line. A failure prints `unknown:` and never undoes the write.
3. **Built** at commit eb836f574a, on the sent-card-age branch, not yet on main. `hostDb` in `skills/waiting-page/page.html` (the data layer of slice 2 of `page-moves-off-claude-artifacts`) reads `openMail()` in its `derive`, so a taken answer does not count. **Card words on the hosted page** (`skills/waiting-page/page.html`, hosted page only: `unpassedWords`, `itemUnpassed`, `askUnpassed`, `ageSpan`).
   - Words, one age per card: "not received yet, 2 h" while the mail is still open. "received, not read yet, 2 h" once it is taken, with no `read`, `answered` or `filed` receipt at or after the send.
   - An ask uses its own `read` field, not `rcOf`, which compares with `at` and so reads a later follow-up as read.
   - A sent card shows its words in the slot of "Read by triage" (`receipt`). An ask shows them on its "Waiting for" line. An open follow-up line in a card's thread shows them too.
   - Age in words: "just sent" under a minute, then minutes, then hours up to 48, then days. No top strip. Nothing on the claude.ai page. No time bound is copied into the page.
   - Skipped: closed items, except an overturned ruling whose mail is still open, which shows "not received yet" until its mail is taken. Answers with no item. Park answers. Any send before `AGE_FROM` (`skills/waiting-page/page.html`), which the switch sets to its own date (slice 3 of `page-moves-off-claude-artifacts`).
   - A receipt of `read`, `answered` or `filed` at or after the send ends the words. A receipt older than a follow-up does not.
   - Redraw on each read and on each 304, so the words move with time. After a failed read, the age runs to the last good read, and the words add "as of <last good read>", with its date when that is an earlier day. A send after that read has no age.
   - Departs from the earlier "Skip closed items" above: an overturned ruling shows the words until its mail is taken, because an overturn nobody picks up is the miss this check is for. A pick of the sent-card work, not a ruling.
   - Verdict per screen, per size and theme (skill `design-review`): unchecked in this record change.
4. **Records.** Rewrite in place: `SKILL.md` "Read the answers", `routing-and-sessions.md` "Tell the step's lane", and decisions `page-moves-off-claude-artifacts` and `session-messages`.

## Cost

- Act 1: one more grep path when the mailbox has moved; no process beyond the turn-start run; no file.
- Act 2: at most two short git reads per store write; no file.
- Act 3: no request, process or timer. A scan of the open answers on each page read, which already runs on the 30 s poll.

## Tests, red first on 7b0ede22ac

Time in tests is synthetic.

- Act 3, `skills/waiting-page/tests/page.test.mjs`, the cases named "hosted page: ..." (about lines 878 to 1070). Built, not run here (unchecked). They cover: an open answer says "not received yet" with its age; the age steps through just sent, minutes, hours and days; an overturned ruling nobody has taken says "not received yet", and no other closed item does; a taken answer with no receipt says "received, not read yet"; a `read`, `answered` or `filed` receipt ends the words; a receipt older than a follow-up does not; an open read mark does not make a taken answer "not received"; a new Send shows the words at once, and its Undo removes them; an answer from before the start date shows no age; an ask uses its own `read` field; time passing on 304 replies alone moves the words; after a failed read the words say "as of" the last good read, with its date on an earlier day. Three more cases keep focus, selected text and typed words through a moving age.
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
