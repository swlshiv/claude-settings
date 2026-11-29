# messaging: members

Source: Sonnet audit, 09:06 CST Nov 29 2026, of origin/main e2cb1f7f90 and origin/roadmap 38366d1a5f. session-tiers is left to the roles page.

Purpose: messages between sessions and relays.

Test: how words travel between sessions: the route (mailbox, doorbell), the address (session ids, roster), the wake, the nudge, and relays checked for carelessness. Whether a relayed word carries the owner's grant goes to owner-grants.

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
