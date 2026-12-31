# Concept: messaging

Built from commit c2750adf187469d18161c229be64bc9dc8338c6a

Messaging covers messages between sessions and relays. It says how words travel between sessions: the route (mailbox, doorbell), the address (session ids, roster), the wake, the nudge, and the check that a relay is not careless. The clock writes a message's time: a send fills `@@NOW@@` (record `local-time-central`). Whether a relayed word carries the owner's grant is not on this page; that belongs to owner-grants. Each ruling or record that governs this is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: session-messages
- record: session-state-ref
- record: mailbox-core-waits
- record: intercom
- record: sendmessage-session-id-refused
- record: session-self-line
- record: agent-name-on-spawn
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
Built from store commit a3c2ce7cc1728689b9fabacfe70cd37e472d694d

Built from records commit c2750adf187469d18161c229be64bc9dc8338c6a

- owner, 2026-11-15T13:30:00-06:00: `"yeah i lean towards wanting both as both is kinda vlaid"` — store own-ids-by-harness-roster, step session-roster-at-start
- owner, 2026-11-14T00:21:40-06:00: `"B: A brief names a slug or role only; the lane looks the id up in the roster (R22 point 3 as written)"` — store own-819-b-slug-or-role, step brief-ids-from-roster
- owner, 2026-11-13T20:56:00-06:00: `"yes session ids are for local too (thats how messaging is going to work too)"` — store own-local-session-ids-exist, step local-autonomy-equals-cloud
- owner, 2026-11-13T19:42:37-06:00: `"sessions can just add it if they tried it shd just be noted to add it always"` — store own-763-add-repo-self, step mail-send-cloud-auth
- owner, 2026-11-13T14:24:00-06:00: `"754 a"` — store own-754-a-mailbox-env-repo, step mail-send-cloud-auth
- owner, 2026-11-13T12:26:00-06:00: `"end send_message, use the mailbox"` — store mailbox-replaces-send-message, step mail-guards-read-send-message
- owner, 2026-11-13T09:06:00-06:00: `"D20 -- i'm pretty sure read receipts exist, and anyways we're leaving anthropic's messaging system for our own right? can't we add read receipts there"` — store mail-read-receipt, step mail-read-receipt
- owner, 2026-11-12T14:17:00-06:00: `"q2: ya C"` — store ow-30-q-max-past-rates-a, step mail-doorbell-wait
- owner, 2026-11-12T14:14:00-06:00: `"keep mail only; a whole other route that's translataable anywhere"` — store r57, step mail-doorbell-wait
- owner, 2026-11-12T14:14:00-06:00: `"b: keep mail only ... the doorbell was supposed to be via a whole other route that's translatable anywhere"` — store ow-28-q-max-past-rates-a, step mail-doorbell-wait
- owner, 2026-11-12T13:45:00-06:00: `"maybe if there's steps clearly being waited on in the roadmap and a lane was spawned and we havent heard from them those get a targetted nudge?"` — store r56, step coordinator-session-board
- owner, 2026-11-12T13:37:00-06:00: `"ya yes start it"` — store ow-21-q-max-past-rates-a, step mailbox-wake-routes
- owner, 2026-11-12T12:33:00-06:00: `"it's weird that ure making half-baked calls; sure approved; no ruling found: <search>"` — store r51, step pick-ack-past-ruling
- owner, 2026-11-12T11:59:00-06:00: `"windows as well now that windows works -- we're just waiting on mac i believe"` — store r49, step session-mailbox-followups
- owner, 2026-11-10T19:19:00-06:00: `"its moreso that a session ended coordinwtor and all and a new coordinator and sessions respawned and somehow no one rewrote the session ids to now be the new ones; so keep no second copy in the repo"` — store r22, step roster-on-record-branch
- owner, 2026-11-10T16:46:00-06:00: `"I do think the process of what's being woken, and how to pass words along / relays needs to be vastly improved as the current process is broken/flawed; too many sessions seem too tapped in to the artifact like they'll be woken for any change to the artifact not just an update to their specific question; relayed grants need to come in more easily and more intuitively ... we never protect against maliciousness only carelessness/negligence; agreed yes -- but it should also be known by sessions how to carry my grant so that way it's not like problematic or a cause of pain; on the page, item N; <ex"` — store r18, step page-wakes-and-relays
- plans/owner-rulings-2026-11-12.md@roadmap, bullet 25, 2026-11-12T13:46:00-06:00, store text: R56, asked 13:46 CST, "go" 13:52 CST (via retrospective, plan a853c38): targeted nudge to silent lanes others wait on (blockedBy target or R55 express), once per R54 read, no broadcast. Home: decision session-tiers; step coordinator-session-board. — store ow-25-q-max-past-rates-a
- record, 2026-11-06: Messages to and from sessions, in a form any harness can carry, ruling text: `Owner asks ask-mw5b3m9hl0 (2026-11-06 12:27 CST) and ask-mw5a0ekdlv (11:56 CST).` — session-messages, no step
- record, 2026-12-30: Each session saves its state to git at turn start and turn end, ruling text: `owner, 2026-12-30 22:48 CST: go ahead with the state save, with its two flaws planned first.` — session-state-ref, no step
- record, 2026-12-16: The git-mailbox part waits, save three lifted parts, ruling text: `owner, 2026-12-16 23:45 CST: the git-mailbox part of the messaging work waits until all else lands.` — mailbox-core-waits, no step
- record, 2026-12-17: Intercom: one typed message reaches every local session, ruling text: `owner, 2026-12-17 08:33 CST: Build route A for this ask.` — intercom, no step
- record, 2026-11-08: A SendMessage to a session_ id is refused, ruling text: `` Rule `sendmessage-session-id` in `hooks/guard.py` refuses a `SendMessage` call whose `to` is a string that starts `session_`. `` — sendmessage-session-id-refused, no step
- record, 2026-12-22: Every session start says how a session addresses itself, ruling text: `` `hooks/session_start.sh` prints one line that starts `your own session:` in every session, local and cloud, in a git tree or not. `` — session-self-line, no step
- record, 2026-12-17: A lane messages its agents by the name given at spawn, never by a bare id, ruling text: `` Rule `sendmessage-session-id` (the rule that judges a SendMessage's `to`) denies a built-in `SendMessage` whose `to` is the bare agent id of a spawn that had a … `` — agent-name-on-spawn, no step
- record, 2026-11-13: A brief names a slug or a role, never a session id; every session knows the right ids from the harness, ruling text: `` Two rules in `hooks/guard.py` keep a hand-typed session id out of a message. `` — brief-ids-in-roster, no step
- record, 2026-11-11: The trust error: docs silent, owner's plan unanswered, ruling text: `Written 2026-11-11 22:52 CST.` — trust-error-docs-silent, no step
<!-- concept-rulings:end -->
