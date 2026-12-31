# The git-mailbox part waits, save three lifted parts

Kind: build
Plan: docs/decisions/session-messages.md#build-in-work-order (all)

## Ruling

owner, 2026-12-16 23:45 CST: the git-mailbox part of the messaging work waits until all else lands. Messaging work that is not specific to the git mailbox may fetch main and resume from main. Ruling record: `own-messaging-split-mailbox-waits`. Source: the messaging lane's message to triage, 23:50 CST, relaying the owner's answer to page item 1182 (messaging-split-landing).

The receipt part is on main: `mail status` and the claim check (owner, 13:26 CST Dec 26, 2026; decision `session-messages`, "Receipt").

Ruling `own-request-mail-answered` (decision `session-messages`, "An owed answer") lifts the hold for one more check: a
taken request is answered before its taker stops.

The hold is lifted for three parts: a mailed send counting as a send, the cloud route text, and short names with step mail. All three are built:

- A mailed send counting as a send: PR 6010.
- The cloud route text: lane `questions-by-mail`. The pick guard's refusal, the session-start mail line and skill `waiting-page` send a cloud question by `mail send` first.
- Short names and step mail: PR 6017.

- Owner, 15:38 CST Dec 27, 2026, in lane off-artifacts' chat: "Go", to "say 'lift the hold, rebuild the two parts'. I build them on today's code, then archive and close the old pull request."
- Page item 1426, option a (Yes), closed 15:48 CST Dec 27, 2026. Its Goal line carries "a question a session mails counts as asked". How a feedback duty and a consult count a mail is the lane's reading (decision `session-messages`, "Receipt").
- Page item 1415, option b, "Short names and step mail" (owner, 15:50 CST Dec 27, 2026: "Yes have this built as part of the session that's taking on the other question I just answered about git messaging include this"). Its build is on main (PR 6017).

## Lane reading and plan (not the ruling)

The messaging lane reads this as narrowing the five-lane routing ruling `own-1073-a-route-22-five-lanes` (his 16:44 CST Dec 10 words: no piece merges to main without his approval). The lane also reads PR 4607 as the mailbox core, which waits on the messaging branch. Triage has not checked either reading.

Plan (the lane's): the shared send reader, `hooks/send_text.py`, goes first, and the send guards that read it come after. This branch has no such guard yet. Only its test and its CI step read the reader.
