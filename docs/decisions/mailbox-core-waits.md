# The mailbox core waits; the rest of messaging may resume from main

Kind: build
Plan: docs/decisions/session-messages.md#build-in-work-order (all)

owner, 2026-12-16 23:45 CST: the git-mailbox core waits until the rest of the messaging work lands. Messaging work that is not mailbox-specific may fetch main and resume from there. Record: `own-messaging-split-mailbox-waits`. Source: the messaging lane's message to triage, 23:50 CST, relaying the owner's answer to page item 1182 (messaging-split-landing).

It narrows `own-1073-a-route-22-five-lanes` (his 16:44 CST Dec 10 words: no piece merges to main without his approval).

The lane's reading, not checked by triage: this narrows that ruling; PR 4607 is the mailbox core; the piece lists below.

- The mailbox core (PR 4607) waits on the messaging branch.
- The first such work is the shared send reader, `hooks/send_text.py`. The send guards for SendMessage, send_message and `mail send` are to read it. This branch has no such guard yet. Only its test and its CI step read it.
- The build steps in decision `session-messages` are git-mailbox work. They wait with the mailbox core.
