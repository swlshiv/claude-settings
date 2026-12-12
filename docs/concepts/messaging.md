# Concept: messaging

Messaging covers messages between sessions and relays. It says how words travel between sessions: the route (mailbox, doorbell), the address (session ids, roster), the wake, the nudge, and the check that a relay is not careless. Whether a relayed word carries the owner's grant is not on this page; that belongs to owner-grants. Each ruling or record that governs this is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: session-messages
- record: sendmessage-session-id-refused
- record: brief-ids-in-roster
- record: trust-error-docs-silent
- ruling: mailbox-replaces-send-message
- ruling: mail-read-receipt
- ruling: r57
- ruling: r49
- ruling: r56
- ruling: r18
- ruling: r22
- ruling: r51
- ruling: ow-21-q-max-past-rates-a
- ruling: ow-25-q-max-past-rates-a
- ruling: ow-28-q-max-past-rates-a
- ruling: ow-30-q-max-past-rates-a
- ruling: own-754-a-mailbox-env-repo
- ruling: own-763-add-repo-self
- ruling: own-local-session-ids-exist
- ruling: own-ids-by-harness-roster
- ruling: own-819-b-slug-or-role

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 5a3b13e7cb9fe151eeecbfec6bae4a1b31cc8402

- 2026-11-15T13:30:00-06:00, store text: `Owner chat, verbatim 13:30 CST Nov 15, relayed by the consultant (RELAYED, not typed to triage; note the owner says "lean", so this is a lean, not a firm pick):…` — store own-ids-by-harness-roster, step session-roster-at-start
- 2026-11-14T00:21:40-06:00, store text: `Owner, saved on the waiting page 00:19 CST Nov 14 (06:19:47Z), item 819, pick b: a brief names a slug or role only; the lane looks the id up in the roster (R22 …` — store own-819-b-slug-or-role, step brief-ids-from-roster
- 2026-11-13T20:56:00-06:00, store text: `Owner 20:56 CST Nov 13, on the waiting page (item 797, none of these): session ids exist for local sessions too, and that is how messaging will work.` — store own-local-session-ids-exist, step local-autonomy-equals-cloud
- 2026-11-13T19:42:37-06:00, store text: `Owner 19:42 CST Nov 13, page item 763 (act-env-repo-list-mailbox), no option, note only: a session can add the repo itself if it tries, and this should be noted…` — store own-763-add-repo-self, step mail-send-cloud-auth
- 2026-11-13T14:24:00-06:00, store text: `Owner 14:24 CST, page item 754 a: add session-mailbox to the cloud environment's GitHub repo list, so every cloud session can use mail.` — store own-754-a-mailbox-env-repo, step mail-send-cloud-auth
- 2026-11-13T12:26:00-06:00, store text: `Owner 2026-11-13 12:26 CST, relayed by the retrospective and then the coordinator (not typed to triage): end send_message and use the mailbox.` — store mailbox-replaces-send-message, step mail-guards-read-send-message
- 2026-11-13T09:06:00-06:00, store text: `Owner 09:06 CST Nov 13, answering the retrospective's draft of D19 and D20 (no read receipt on messages between sessions): D20 leaves the upstream raise; the gi…` — store mail-read-receipt, step mail-read-receipt
- 2026-11-12T14:17:00-06:00, store text: `R57, 14:17 CST (plan 79eb441): doorbell route a, a background mail-wait; the retrospective builds it ("q2: ya C").` — store ow-30-q-max-past-rates-a, step mail-doorbell-wait
- 2026-11-12T14:14:00-06:00, store text: `**R57.` — store r57, step mail-doorbell-wait
- 2026-11-12T14:14:00-06:00, store text: `14:14 CST (via coordinator, relayed by retrospective):…` — store ow-28-q-max-past-rates-a, step mail-doorbell-wait
- 2026-11-12T13:46:00-06:00, store text: `R56, asked 13:46 CST, "go" 13:52 CST (via retrospective, plan a853c38): targeted nudge to silent lanes others wait on (blockedBy target or R55 express), once pe…` — store ow-25-q-max-past-rates-a
- 2026-11-12T13:45:00-06:00, store text: `**R56.` — store r56, step coordinator-session-board
- 2026-11-12T13:37:00-06:00, store text: `13:37 CST, via retrospective: step mailbox-wake-routes may start one extra cloud session to post test comments, "ya yes start it".` — store ow-21-q-max-past-rates-a, step mailbox-wake-routes
- 2026-11-12T12:33:00-06:00, store text: `**R51.` — store r51, step pick-ack-past-ruling
- 2026-11-12T11:59:00-06:00, store text: `**R49.` — store r49, step session-mailbox-followups
- 2026-11-10T19:19:00-06:00, store text: `**R22.` — store r22, step roster-on-record-branch
- 2026-11-10T16:46:00-06:00, store text: `**R18.` — store r18, step page-wakes-and-relays
- record, 2026-11-06: Messages to and from sessions, in a form any harness can carry, ruling text: `Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST).` — session-messages, no step
- record, 2026-11-08: A SendMessage to a session_ id is refused, ruling text: `` Rule `sendmessage-session-id` in `hooks/guard.py` refuses a `SendMessage` call whose `to` is a string that starts `session_`. `` — sendmessage-session-id-refused, no step
- record, 2026-11-13: A brief names a slug or a role, never a session id; every session knows the right ids from the harness, ruling text: `` Two rules in `hooks/guard.py` keep a hand-typed session id out of a message. `` — brief-ids-in-roster, no step
- record, 2026-11-11: The trust error: docs silent, owner's plan unanswered, ruling text: `Written 2026-11-11 22:52 CST.` — trust-error-docs-silent, no step
<!-- concept-rulings:end -->
