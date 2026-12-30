# Git mail, first pull request: a mail that shows `sent` counts as a send

Read: origin/main a6b81a9f43. This text replaces mail-plan.md where the two differ. A refuter's findings (run a0f729e026d5eae1f, revise) are folded in.

## Rulings

- Owner, 15:38 CST Dec 27, 2026, in lane off-artifacts' chat: "Go", to "say 'lift the hold, rebuild the two parts'. I build them on today's code, then archive and close the old pull request."
- Page item 1426, option a (Yes), closed 15:48 CST Dec 27, 2026. Its Goal line: "a question a session mails counts as asked, and cloud sessions can message each other through git". This is why a question or a feedback duty counts at `sent`, not at `taken`.
- docs/decisions/session-messages.md, "Receipt" (owner, 13:26 CST Dec 26): a mail is received only once taken. This still governs what a reply may claim.
- docs/decisions/questions-go-to-owner.md line 9: a queued SendMessage counts only once cleared. That stays for SendMessage. Mail gets a named exception there.

## Behaviour

1. A `mail send` counts as a send when the shell call that ran it did not fail, is not from a sidechain, and its result holds the `sent <id> to <addr>` line. One home for this reading: a helper in lint/_transcript.py. It gives, per send, the address from the `sent` line and the body from `hooks/send_text.py` `mail_send_bodies`. lint/report_guard.py's present pairing (`_shell_outputs`, `_MAIL_SENT_LINE_RE`, `mail_claim_problem`) moves to that helper; its verdicts do not change.
2. Feedback duties (hooks/feedback_guard.py), report duties and the question-sent-to-the-page-writer duty (lint/report_guard.py) accept such a mail exactly where they accept a delivered send_message, with the same content tests on the body.
3. Addresses that count for the question duty: the page writer's or the parent's own address (`cloud/session_…`, `pc/…`), and this repo's triage role address `repo/<owner>-<repo>/triage`. For a repo item, no address check beyond the one that native sends have today.
4. A consult (hooks/guard_search_claim.py and the report's consult check) counts a mail only once a `mail status` result shows it taken. A refuter run still clears that duty too.
5. An unreadable body counts as the native path counts an unreadable text today: never as proof of content.

Out: a change to bin/mail, a check of the mail's `from`, a fetch at Stop, a faked `sent` line (decision guard-guards-mistakes-only).

## Red tests (extend existing tables, test-practices P2, P3, P12)

- hooks/test_feedback_inbox.py: a sent mail that names a page item clears the duty. Red on main.
- lint/test_report_guard_page_writer.py: a question mailed to the triage role address, to the writer's own address and to the parent's own address (both `cloud/` and `pc/`) passes. Red on main.
- lint/test_report_guard_route.py: a taken consult mail backs a pick (red on main). An untaken one does not.
- lint/test_report_guard_stamped.py: the same reading works when the guard runs from its stamped copy.

Controls that stay refused, each proved by a mutant: a wrong address, `echo` with no send, a failed send, an item named only in `--to`, a send in a sidechain.

## Records in the same pull request

- docs/decisions/mailbox-core-waits.md: the two rulings above; the hold is lifted for the mailed-send count, the cloud route text, and short names with step mail (page item 1415, option b).
- docs/decisions/session-messages.md, "Receipt", last bullet: rewritten to the behaviour above.
- docs/decisions/questions-go-to-owner.md line 9: one sentence, the mail exception, citing item 1426.
- docs/decisions/owner-feedback-inbox.md where it names what counts as a send.
- docs/debts/notes.md: delete the line `feedback-mail-send-no-proof`.

# Changes after round 1 (review of 6dc0fef58c, FAIL). These win over the text above.

1. The body comes from the stored mail, not from the command or its file (F1, F2, F7). The `sent <id> to <addr>` line names it. A helper in hooks/mail.py reads `mail/<addr>/<id>.md`, else `done/<addr>/<id>.md`, at the local cache's mail ref, and gives the text below the header. `bin/mail` `send` moves that ref to its own commit once the push lands, so the mail is there without a fetch. The Stop checks call the helper only when a duty is still open and the turn holds a `sent` line: one git start per mail judged. A mail that is not in the cache proves no content. The body pairing by count in lint/_transcript.py goes away. The address and the "did it go out" test still come from the `sent` line alone.
2. The question duty tests the mail's own `sent` line, not a list that also holds native sends (F3). A mail to someone else beside a failed native send to the triage address clears nothing.
3. A pick mailed to the parent's own address is exempt from `consult-before-ask`, as one mailed to the writer is. A native send by the parent's raw id is exempt too, as `@parent` is today (F4).
4. Records (F5): item 1426's Goal line carries only "a question a session mails counts as asked". That a feedback duty counts at `sent`, and that a consult counts only at the take, are the lane's readings: write them as such, with the reason. For feedback: a take needs the other session to wake, so the sender could not clear its own duty. For a consult: an answer needs a reader.
5. A case covers a mailed pick to the triage role, to the writer and to the parent being exempt (F6).
6. `mail status` and the turn-start and wait listings keep their verdicts with the moved ref. A case holds that a send moves the ref, and that a refused push leaves it.

# Left by the test-author at the safe stop (agent a2573c9597f608dca, no file changed)

- Fixture: build the cache with `Store` from hooks/test_mail.py; `Store.seed` writes only `mail/`, so it needs a folder option for `done/`. Seed the lint and feedback cases through `MAILBOX_CACHE`, with `MAILBOX_REPO` at a URL that is not live.
- F4: `consult_problem` at 6dc0fef58c may already exempt a mail or a native send to the parent's id when the parent comes from the session's own record. Check that first; the gap may be a session with no remote id.
- The "unreadable body" control in hooks/test_feedback_inbox.py becomes "mail not in the cache".

# Settled after the red tests (f67db752f2). These win over the text above.

1. Point 3 (F4) already works at 6dc0fef58c when the session's own record names its parent. Build nothing for it. A session with no remote id cannot know its parent, for a mail and for a native send alike: leave it as it is.
2. New: an ack after a mail. A pick mailed to the parent, then "got it" from the parent, is refused by `consult-before-ask`, while the same native send passes: `_turn_acks` and `last_incoming_index` do not see mail targets. Behaviour 2 says a mail is accepted exactly where a delivered send is, so both must read the mail's `sent` line address too. The test-author adds the red case.
3. `pc/` addresses in the cases: a real one ends in the session's `CLAUDE_CODE_SESSION_ID`, or has no session part. The test-author re-points the cases that use a `local_…` id.
