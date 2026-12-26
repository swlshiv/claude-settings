# The git-mailbox part waits; the rest of messaging may resume from main

Kind: build
Plan: docs/decisions/session-messages.md#build-in-work-order (all)

## Ruling

owner, 2026-12-16 23:45 CST: the git-mailbox part of the messaging work waits until all else lands. Messaging work that is not specific to the git mailbox may fetch main and resume from main. Ruling record: `own-messaging-split-mailbox-waits`. Source: the messaging lane's message to triage, 23:50 CST, relaying the owner's answer to page item 1182 (messaging-split-landing).

The receipt part is on main: `mail status` and the claim check (owner, 13:26 CST Dec 26, 2026; decision `session-messages`, "Receipt"). Counting a mail send as a send still waits.

## Lane reading and plan (not the ruling)

The messaging lane reads this as narrowing the five-lane routing ruling `own-1073-a-route-22-five-lanes` (his 16:44 CST Dec 10 words: no piece merges to main without his approval). The lane also reads PR 4607 as the mailbox core, which waits on the messaging branch. Triage has not checked either reading.

Plan (the lane's): the shared send reader, `hooks/send_text.py`, goes first, and the send guards that read it come after. This branch has no such guard yet. Only its test and its CI step read the reader.
