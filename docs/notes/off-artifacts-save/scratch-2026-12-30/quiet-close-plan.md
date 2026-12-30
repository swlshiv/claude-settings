# "That answers it" sends no turn

Ruling: owner, page item 1429, option a, "Yes, no turn" (15:55 CST Dec 27, 2026). The option's text: "The press saves the close and sends nothing; the card still leaves your page at once." Loss he accepted: "The git copy of the card stays open until the session next wakes." Its cause, his words (15:51 CST the same day, triage's chat): "Why does hitting that answers it automatically submit a turn to you? IS there any value in you being notified when i hit that answers it".

Read: origin/main bb9bcfd134, skills/waiting-page/page.html: `closeKept`, `sendAll`, `notifyClaude`, `openSent`, `setSentStatus`, the Undo of a sent panel, `withdrawAll`.

## Behaviour, the claude.ai page (this pull request)

1. The press on a kept card writes the answer with `act: "close"` as today, with the same Undo and the same refusal handling.
2. That write alone sends no comment to Claude. A Send that holds a close and other answers still sends one comment, which names the other answers only.
3. The receipt says what is true: the close is saved, and the session files it at its next wake. It never says that a wake was sent, and never reads as a failure.
4. An Undo of a quiet close sends no comment either, since no session heard of the close. An Undo of anything else is unchanged.
5. "That answers it" on an ask (the `dismissed` field) is unchanged by this pull request: check that it sends no comment today, and report it if it does.

## The hosted page (a later pull request, after lane/mail-short-names)

There the mail is the save, so it is still sent. `mail wait` then must not wake a session for a page answer whose body holds `act: "close"`. Out of this pull request.

## Records

- `skills/waiting-page/SKILL.md`, the "That answers it" lines (about 230 and 543): the writer finds closes at its next wake or turn start.
- `docs/decisions/answered-returns-waiting.md`: one line with the ruling.
- The comment above `closeKept`, which says that the press has Send's wake.
