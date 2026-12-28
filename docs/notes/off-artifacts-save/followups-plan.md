**Plan: two pull requests. A is route texts, review remarks and records. B is the hosted page's close press. B needs no deploy.**

I read code at adef7decb5 (PR 6010's head) and origin/main at ea0b91591d. PR 6010 is not on main yet, so both parts wait for its merge. I ran no test. Line numbers are at adef7decb5 unless marked "main".

## Premises

- P1 [read] With 6010, `mail send` to `repo/<owner>-<repo>/triage` counts for the question duty. **Holds**: `lint/report_guard.py` `_mailed`, `_question_route` (about 3014-3260).
- P2 [notes] The SessionStart text still names `send_message` for a question. **Fails**: `hooks/session_start.sh:162` (`mail_line`) already says `mail send` to `repo/<owner>-<repo>/triage`. No edit.
- P3 [notes] The guard remedies say `send_message` for a question. **Fails as worded**: `OWNER_REFUSAL` and `LANE_REFUSAL` (`report_guard.py:2425-2432`) name no tool. They do omit the mail route: the reader gets only a session id (`:3262`). The words `send_message` stand only in the records and the skill.
- P4 [notes] SKILL.md near line 446 is a question route. **Partly**: 446 and 631 tell a session about an answer or a park. The question route is line 361. All three name `send_message`.
- P5 [read] F13 is real. **Holds**: `MAIL_TAKEN_LINE_RE` (`lint/_transcript.py:1044`) drops `by <addr>`, and `consultant_sent` (`hooks/guard_search_claim.py:675-694`) never sees it.
- P6 [read] F14: the code is right (`requests <= requested`, `_transcript.py:760`). Only the case is missing. **Holds.**
- P7 [read] The hosted close is mail of kind `answer` whose JSON body has `act: "close"`. **Holds**: main `page.html:2577` and `setAnswer`; `host/core.mjs:52` (`SEND_KINDS`).
- P8 [ruling] The press starts no turn. Source: `docs/decisions/answered-returns-waiting.md:66` (main), which also says the hosted part is not built. **Holds.**
- P9 [read] A skipped close is still read at the writer's next turn. **Holds, with no new code**: the writer runs `mail read --addr repo/<owner>-<repo>` at each turn start (SKILL.md:422), and that command never reads the seen file (`bin/mail` `show`).

**Simpler route for B:** filter only in `mail wait` and `mail peek`. Leave the Worker, `page.html`, `mail read`, `mail take` and the session-board mod unchanged.

## Pull request A: mail first, plus the review remarks

**1. Red cases first** (test-practices P2, P3)
- `lint/test_report_guard_page_writer.py`:
  - An unsent owner question's refusal names `repo/<owner>-<repo>/triage`.
  - An unsent lane question's refusal names `cloud/<parent id>` and the triage address.
  - Control: a checkout with no origin names no address.
- `lint/test_report_guard_route.py`, beside `test_rt_red_a_taken_mail_to_the_consultant_role_backs_a_pick` (F13):
  - A mail to the consultant role that the sender's own address took does not back the pick.
  - Use one cloud and one `pc/.../<session id>` row. The existing case, taken by the consultant, is the control.
- `lint/test_report_guard_page_writer.py`, `stop_after_reply` (F14):
  - Add an option that lists the same request at an earlier turn start. The reply must still be the ack.
  - This passes today, so prove it with a mutant: `requests <= requested` becomes `not requests`, and the case goes red.

**2. Refusal text, `lint/report_guard.py` `_question_route`**
- Get the triage address from the code `_mailed` already uses (`page_addr` plus `PAGE_WRITER_ROLE`), in one small helper.
- Owner text: add to `who` "a `mail send` to <address> counts as that send".
- Lane text: add "a `mail send` to cloud/<parent id> or <address> counts as that send". Keep the words "not sent to its parent", which a test pins (`test_report_guard_page_writer.py:833`).
- Write it as a fact, never an order. `lint/test_report_guard_remedy.py` refuses orders in Stop texts.

**3. F13, smallest fix**
- `_transcript.py`: `MAIL_TAKEN_LINE_RE` also captures the taker. Add `mail_takers(records)` returning `{id: taker}`. `mail_taken_ids` becomes its key set, so its other reader (`report_guard.py:2975`) is unchanged.
- `consultant_sent`: skip a mail when `mail_targets(taker)` holds this session's own id. Take the id from `override.remote_session_id()`, else `CLAUDE_CODE_SESSION_ID`.
- Unknown: whether a local hook's env holds `CLAUDE_CODE_SESSION_ID`. With no id, the take counts as today. The builder checks this first.
- Left open: `mail take --addr <consultant's own address>` records that address as the taker (`bin/mail` `main`, last lines; note `mail-take-names-the-folder`). This fix does not stop that.

**4. F15: a note only.** One file, `docs/notes/mail-ack-misses-unlisted-request.md`.
- The harm is small: one new question may pass on the last turn's send.
- Reading a cut list as "a request may be hidden" would refuse real acks whenever much mail is open.

**5. Skill and records**

| File | Change |
|---|---|
| `skills/waiting-page/SKILL.md:361` | A lane mails its parent, `cloud/<id>`; `send_message` second |
| `SKILL.md:446` and `:631` | `mail send --to cloud/<id> --kind inform`; the desktop tool for a `local_<id>`, as line 447 already says |
| `skills/waiting-page/reference/routing-and-sessions.md:71` | Cloud to cloud: mail first. A lane brief stays on `send_message` |
| `docs/decisions/guard-remedy-not-to-owner.md:212, 227` | Mail first in both routes |
| `docs/decisions/decisions-reach-a-clickable-pick.md:11` | It quotes refusal texts the code no longer holds ("Send it now: send_message..."). Replace them with the current texts (grant "Drop dead words") |
| `docs/decisions/session-messages.md:46` | "No build is started" is stale. Say: questions go by mail first; lane briefs stay on `send_message`. Add the F13 rule to the consult bullet under "Receipt" |
| `docs/decisions/plan-refuter.md:46` (F16) | Add the role address `repo/<owner>-<repo>/consultant`, and that the sender's own take does not count |
| `docs/decisions/page-moves-off-claude-artifacts.md:197` (main) | "but for the head lines, address block and script marks the host adds" |

**Left alone, on purpose**
- `hooks/guard.py:2196`: the remedy for a SendMessage to a session id. It is not about questions, and such a send may be a lane brief.
- `hooks/start_check.py:17, 61`: a failed-start report.
- `hooks/feedback_guard.py:1354` and `CONSULT_REMEDY`: they name no tool.

**Check:** `lint/test_report_guard*.py`, `hooks/test_call_judge.py` and the record lints, each through `verdict`. Then a search for `send_message` in the files above finds only lane briefs, desktop sends and second-place mentions.

**Risks**
- The longer texts could trip the order detector or the pinned substrings.
- If the triage lease is free, nobody reads the address. "Counts as that send" stays true, and `session_start.sh:162` already covers the free case.

## Pull request B: the close press wakes no session

**1. Red cases first**, a new class in `hooks/test_mail_wait.py`. The first three are red today.
- Poll: a close from `page/<label>` arrives, and `mail wait` ends with exit 3, not 0.
- Start: an open close that the seen file does not hold does not end the wait.
- `mail peek` returns no `lines` and no `keys` for it.
- Controls that must still wake: a plain pick, `act: "park"`, a `commentOnly` answer, the kinds `ask`, `read` and `undo`, a close body from a sender that is not `page/`, and a body that is not JSON.
- A close beside another mail: only the other mail is named.
- `mail read --addr repo/...` still lists the close afterwards. Capture of a close already has a case (main `skills/waiting-page/test_store_write.py:1207`).

**2. `hooks/mail.py`**
- Add `_is_close_press(env, tip, message, run)`. It is true only when `from` starts with `PAGE_SENDER`, the kind is `answer`, and the JSON body has `act == "close"`. A failed read or a bad body returns false, so it wakes.
- `wait`, at start: take closes out of `unnamed` before `_wake_lines`, record them in the seen file with `named`, and exit 0 only when other mail is left.
- `wait`, in the poll: take closes out of `fresh` and add their ids to the in-memory `seen`, so each is read once per waiter.
- `peek`: take closes out of `fresh`. The mod submits only when `keys` is not empty (`mods/session-board/hooks/register.mjs`, about 1153-1163), so it needs no change or update.
- Do not filter in `open_messages`: `mail read` and the turn-start listing share it.

**3. When the close is filed**
- At the writer's next turn, by the `mail read` it already runs.
- With no other wake, a cloud writer's `mail wait` ends at its limit (6600 s by default) and wakes it anyway. A writer on the mod waits for its next turn.
- Fallback: the "still open since the last turn" line (`page_still_open`) counts it on second sight.

**4. Records**
- `answered-returns-waiting.md:66` (main): replace the "not built" sentence with what now happens.
- `session-messages.md`, "The doorbell: mail wait": a close press wakes nobody. Cost: one more `git show` for each new page answer. Keep the sentence that `WakeCost` pins ("wake adds one `git show`... `git log`").
- `SKILL.md:422` and main `:543-544`: the doorbell never announces a close; `mail read` lists it.
- Step `page-that-answers-it-quiet` on the roadmap branch: the coordinator marks it done after the merge.

**Check:** `hooks/test_mail_wait.py` and `hooks/test_mail.py` through `verdict`, with the red run on the PR's base commit.

**Risks**
- A `mail wait` already running keeps the old code until it ends, so one more wake can happen after the change goes live.
- An Undo pressed after the close was taken sends an `undo` mail, which still wakes. An Undo before the take deletes the mail and wakes nobody. The first case is rare, so I left it.
- The comment in main `page.html` `hostDb`, "the mail a write sends is what wakes the session", becomes slightly wrong. Fix it with the next page change, not here, so B does not touch the page.

**Deploy:** none. The filter runs in `hooks/mail.py` on the reader's side and goes live when `stable` moves.

## One or two pull requests

Two. A changes Stop guards and records; B changes the doorbell. They share only `session-messages.md` and `SKILL.md`, on different lines. Merge either first, then merge main into the other. Each merges on its own green run (merge-practices M3), a small review fix gets a fix check (M6), and the note is its own file (M7).

## Names

`mailbox`, `page writer`, `triage` and `page` follow `GLOSSARY.md`. "Hosted page" and "doorbell" have no glossary row, but the records already use them. The plan adds no new term, only the function names `_is_close_press` and `mail_takers`.

**Input needed:** none.

# Refuter's changes: all taken. Where they differ from the plan above, these win.

**Verdict: revise. PR A: revise. PR B: revise. Neither is dropped, and two pull requests is right.**

I read adef7decb5 and origin/main at ea0b91591d. PR 6010 (mailed questions count as sent) is not on main, as the plan says. I ran no tests. Line numbers are main's for B and adef7decb5's for A.

## PR B (quiet close): revise

The core holds. A reader-side filter needs no deploy, and the writer's `mail read` still lists the close (`skills/waiting-page/SKILL.md:422`).

**1. Gap: an untaken close can still wake the writer through another session.**
- `page_still_open` (`hooks/mail.py:542-552`) counts every page mail that is still open on second sight. `turn_start_lines` (`:584-613`) prints it with no lease check, so any session in the repo with a mail address can see it.
- The line says "Tell the triage holder". A session that obeys sends a message, and that message starts the writer's turn. That defeats "Yes, no turn".
- Today a close wakes the writer, so it is taken soon. With B it can stay open for hours, so this line becomes common.
- The plan calls this line a "Fallback". It must leave closes out instead, with a red case.

**2. Simpler route: mark the close in the grep that already runs.**
- `open_messages` (`:486-521`) already runs one `git grep -e "^Msg "`. Add `-e '"act":"close"'` and set a `close` mark when the sender starts with `page/` and the kind is `answer`.
- `wait`, `peek` and `page_still_open` then skip marked mail. `mail read` ignores the mark, so it still lists the close.
- The page writes the body with `JSON.stringify` (`page.html:2577` and `hostDb` `send`), and the Worker passes that string on (`host/core.mjs:372-392`). I tried the pattern on three sample bodies: it matched the real close, and not a note that quotes the same text.
- Gain: no `_is_close_press`, no extra `git show`, and no failed-read branch. The pinned cost sentence stays true (`hooks/test_mail_wait.py`, `WakeCost`).
- It gives up tolerance for a body with spaces in its JSON. Such a close would wake the writer, which is the safe side. Pin the page's exact form in a test.

**3. The plan's cost claim fails for `peek`.**
- The plan's cost line says "one more `git show` for each new page answer".
- `peek` returns no key for a close, so `mark` never records it. Each time the mail tip moves, `peek` reads every open close again. The grep mark removes this cost.

## PR A (route texts and review remarks): revise

**1. F13 (the sender takes its own consult mail) has a simpler fix, at the receipt.**
- `message_status` (`hooks/mail.py:221-236`) already reads the taken file. That file holds both the sender (`Msg ... from <addr>`) and `Taken-by: <addr>`. `bin/mail` writes both from `own_addrs`.
- When the two are equal, let `mail status` print a word other than `taken`. `MAIL_TAKEN_LINE_RE` (`lint/_transcript.py:1044`) then does not match, and `consultant_sent` needs no change.
- This removes `mail_takers`, the session-id lookup in the hook, and the plan's open "Unknown" about `CLAUDE_CODE_SESSION_ID`.
- Side effects: `mail_claim_problem` (`report_guard.py:2975`) also stops counting a self-take, which is correct. Change only what `bin/mail` prints, since `stale_pages.py:1642` reads the state from `message_status`.
- It leaves the same hole as the plan: a take with `--addr <consultant's own address>`.
- If the plan's route is kept, use the existing homes: `mail.own_addrs` for the address and `guard_shared_tree.session_id_of` (`:555`) for the id. Do not build a new lookup.

**2. P2 (SessionStart text needs no edit) holds only in part.**
- `hooks/session_start.sh:162` says a question "goes to your parent session, or with no parent to the triage ... by `mail send` to `repo/<owner>-<repo>/triage`". It gives an address only for triage. A lane with a parent gets no mail address for that parent.
- The brief names this text, and the plan changes the same route at `SKILL.md:361`. Edit both, or the two will disagree.

**3. Risk the plan omits: `cloud/<parent id>` is never checked.**
- `mail.judge` (`hooks/mail.py`, `kind == "cloud"`) refuses only a `cse_` id or a wrong part count. A `local_` id would pass, print `sent` and count, yet no session reads that address. A computer session reads `pc/...` (`own_addrs`).
- Unknown: whether a cloud lane's `parent_session_id` can ever name a computer session.
- Fix: print `cloud/<parent>` only for a `session_` id, else only the triage address. The triage address already counts for a lane (`to_writer` in `_question_route`).

**Holds, keep as planned:**
- P1 (mail to triage counts), P3, P4 and P5.
- F14 (`requests <= requested`, `_transcript.py:760`): the planned mutant proves the case.
- F15 as a note only.
- F16 (`plan-refuter.md:46`) and `page-moves-off-claude-artifacts.md:197`.
- `decisions-reach-a-clickable-pick.md:11` does quote refusal texts that the code no longer holds.

## Changes to make

| PR | Change |
|---|---|
| B | Mark closes in the `open_messages` grep. Skip them in `wait`, `peek` and `page_still_open`. Drop `_is_close_press` and the cost-line edit. Add a red case for the turn-start line. |
| A | Fix F13 in the output of `mail status`. Edit `session_start.sh:162`. Limit `cloud/<parent>` to `session_` ids. |