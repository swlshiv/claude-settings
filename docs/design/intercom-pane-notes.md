# /intercom pane: design notes

Mockups: `intercom-pane-a.html` (Message first) and `intercom-pane-b.html` (Tally first). Each page draws ten states at three widths, light and dark. Every session, id, time and message on them is a sample.

Drawn from `mods/session-board/hooks/lib.mjs` (`intercomPreview`, `intercomList`, `intercomState`, `intercomLine`, `sessionRow`, `groupRows`, `filterRows`, `matchCounts`, `parseFilter`) and `hooks/register.mjs` (`intercomCommand`, `intercomShow`, `openBrakePane`, `brakePaneTree`), read at bc2aaf4572d (main on 2026-12-20). Rules from decision `intercom`. The four display rows of note `intercom-groups-nits` are folded in (choices 12 to 15).

## Pick

owner, 2026-12-21 16:52 CST: "message first is better tho". Build Message first.

Message first. It keeps today's order and the repo grouping that the owner asked for (2026-12-18 22:55 CST, "grouped by repo or by recent activity"), so it departs least from the text reply. It reads a draft best: the prompt each session gets is the first thing seen, and the line to type closes the card. Tally first answers "did everyone take it?" across all messages faster, but it groups by state, not repo. Its tally bar is worth keeping as a later `widget` placement, as the brake strip was.

## Choices

1. **Message first.** The pane shows one item: the draft, or one message. Order: who it is from, the prompt in a box, the due time and filter, the sessions by repo, then the lines to type. A row of Buttons picks the item when there are two or more. Gain: one thing at a time, in today's order. Loss: a problem in another message shows only as a glyph on its picker Button. Pick: yes.
2. **Tally first.** Every message on one scroll, newest first. Each message leads with a tally bar of its states, and its sessions group by state, worst first. A status line on top names what is not normal across all messages. The draft sits last. Gain: every outcome at a glance, with no press. Loss: the pane is long with several messages, and the repo grouping is gone. Departs from: `groupRows` (repo groups) and the owner's ask for repo or activity grouping; within a state group, rows still sort by repo. Not blocking. Pick: no.
3. **The pane is read-only.** No Button confirms, sends, cancels or edits. A press carries no origin (`UiPressArgument` has `plugin`, `element`, `component` and the instance, no origin), so it cannot prove a person typed it, and decision `intercom` ("The rule") needs the typed command. `/intercom confirm` and `/intercom cancel` are drawn as Text, each alone on its row, in a box bordered `suggestion`. Gain: the rule holds with no new check. Loss: the owner types two words he could have pressed. Pick: yes.
4. **Buttons change the view only.** Message first: the item picker, and a repo header Button that hides or shows that repo's rows, drawn only with two or more repos (with one, a collapse hides the whole list, ux-control-earns-place). Tally first: one Show or Hide Button per message; the tally bar stays when hidden. By default, Tally first opens each message with a state that is not normal, else the newest. Which item and which groups are open lives in the mod's memory, as `brakeDraft` does, never in the store. No Button has a hotkey (`brakePaneTree` does the same). Pick: yes.
5. **Read again, in the read-failed state.** One Button that reruns the list read (`intercomShow`): one `store.keys` and one get per key, only on a press. It writes nothing. Gain: the failed state has a way on (ux-no-dead-end). Loss: a press costs a store read. Pick: yes.
6. **When the pane opens.** A bare `/intercom` and each draft write open the pane (`session-board-intercom`) beside the text reply, as `openBrakePane` does. `confirm` and `cancel` open no pane, but redraw an open one. The text reply stays, for `claude -p` and the terminal. Unmeasured: whether the host places the pane on each surface. Pick: yes.
7. **One ThemeKey and one glyph per state.** `refused`: `error`, cross. `not reached`: `warning`, ring. `may be queued`: `warning`, half disc. `queued`: `suggestion`, disc. `not due yet`: `subtle`, dotted ring. Queued is not `success`: the prompt may never start a turn (debt `sb-command-turn-unknown`), so green would read as done. Two states share `warning`; their glyph and word tell them apart. No state rests on `subtle` against `promptBorder` (note `brake-bar-contrast`: they look alike on desktop). Pick: yes.
8. **Each state word shows once (ux-label-once).** Message first: a key row under "Sessions" gives each state with its glyph and count, and each row carries the glyph only. Tally first: the word is the group header, and its glyph is hidden from a screen reader there. One repeat stays in Tally first: an open message's group header ("Refused (1)") repeats the status line's word ("1 refused"). `label_once.py` did not flag it, as the two differ in case. The repo names, ids, branches and working or waiting on rows are data. Pick: yes.
9. **Message first, word on each row.** The other form of choice 8: the state word in a fixed column on each row, as the text list does. Gain: no key to learn. Loss: the word repeats down the list. Pick: no. The control "Hide Word on each row" removes it.
10. **The draft shows the prompt as it lands.** "Message from repo-a sent 07:28: review PR 5170 before you stop", the `intercomLine` form, in a box. A wind-down draft adds "Then the /safe-stop text, so each session runs a safe stop." "sent" here is the prompt's own wording, not a state. Departs from: `intercomPreview`, which prints "Message from repo-a, sent at the due time:" and the text indented under it. Not blocking. Pick: yes.
11. **From and saved, never sent.** A message shows "From repo-a" and "Saved 01:52." (the message's `at`). `intercomList` prints no saved time. No state reads delivered or sent. Departs from: `intercomList` (adds the saved time). Not blocking. Pick: yes.
12. **Fix 1: `skip:<4 hex digits>`.** The empty state and the filter refusal both name it so (`FILTER_ROWS` in `lib.mjs` reads `skip:<4-character id>`). Pick: yes.
13. **Fix 2: a `Closed (n)` header.** A recipient with no entry left goes under "Closed (1)", its id below, in place of "9999 no longer open" at repo-header indent (`intercomList`). Pick: yes.
14. **Fix 3: a state column 15 wide.** In the text list, `sessionRow` pads the message state to 15, so "may be queued" keeps two spaces before "active 1h ago". The pane draws the state as a glyph, or a fixed-width Text in choice 9. Pick: yes.
15. **Fix 4: blank rows in the saved reply.** "Intercom saved.", a blank row, the three facts (count, later sessions, due), a blank row, then the beat and local-only rows. The pane itself shows the saved message, not this reply. Pick: yes.
16. **Every state says "It reaches local sessions only."** Message first puts it at the foot, with the 30 s beat. Tally first puts it on top. Pick: yes.
17. **Empty state.** "No messages yet.", the line `/intercom <text>`, then the optional words in order: a time, `to <filter>` with its filter words, `wind down`. Filters are hidden here, since there is no list (ux-unknown-is-not-empty). Pick: yes.
18. **A failed read is not empty.** "Could not read the messages." in `error`, the reason, "This is not an empty list.", and Read again (choice 5). Departs from: `intercomCommand`'s catch in `register.mjs`, which replies "The command failed." and the error. Not blocking. Pick: yes.
19. **Cloud session.** "This is a cloud session." in `warning`, then "A confirm here saves nothing, and it reaches no local session." from `intercomCommand`. No list. Departs from: `intercomCommand`, whose bare `/intercom` lists the store in a cloud session too, and refuses only at confirm. Not blocking. Pick: yes.
20. **No other session open.** "No other session is open now." in `warning`, then the later line when the due time is ahead ("Sessions open at the due time will get it."). Pick: yes.
21. **Late.** "Due 02:00, late." with "late" in `warning`. Message first adds "One session took it more than one beat after." (`intercomList`'s rule for late). Departs from: `intercomList`, which prints ", late" with no reason. Not blocking. Pick: yes.
22. **The filter of a saved message reads as rows** ("Repo: repo-b", "State: waiting"), the `filterRows` form the draft uses, never the raw token. Departs from: `intercomList`, which prints no filter. Not blocking. Pick: yes.
23. **Message first picker labels.** Each message Button leads with its worst state's glyph, then the due time and the first words of the text. Gain: a refusal in another message shows before its view opens. Loss: two messages due at one time differ only by their first words. Pick: yes.
24. **Tally first status line (ux-all-is-well).** It names refused, not reached and may be queued, with counts. With none, "All is well." Queued and not due yet count as normal. With no messages, there is no status line. Gain: one line says whether anything needs the owner. Loss: a queued prompt that never starts a turn reads as normal. Pick: yes, in Tally first. `Owner grant: yes`, because it sets what counts as normal for this pane.
25. **Tally first tally bar.** One zone Box per state that shows, worst first, each a whole-percent width of its share, the brake bar's pattern. Every zone is a fill, with no empty track. Gain: one glance per message, even when hidden. Loss: one session in forty is a 2 or 3% zone. Pick: yes, in Tally first.
26. **Tally first draft place.** Last, next to the prompt where `/intercom confirm` is typed (ux-control-beside-area: the line to type sits next to where it is used). The other place is first, above the messages. Pick: last. The control "Hide First, above the messages" removes the other.
27. **Draft recipients.** Message first lists each session with its own state (working or waiting, which a filter reads), activity and branch. Tally first lists the ids per repo on one row. Pick: yes, each in its direction.

## Sizes

`layout.py devices` gives no device list for this repo. The pages draw at stand-in widths: desktop dock wide 520 px, desktop dock narrow 340 px, phone 390 px, as the brake pane did. The build sizes in cells from `e.props.bodyColumns`.

## What the build must do differently from the mockup

- **Spacing in step names, widths in whole percent or cells.** The fixed Text widths on the page (`4.2em`, `7.6em`) become cell widths.
- **Colours are ThemeKey names**: `error`, `warning`, `suggestion`, `subtle`, `promptBorder`, never the page's hex values.
- **The engine draws the title row and close mark.** The page draws them for context.
- **No disabled Button.** A control that cannot act is absent.
- **Glyph widths on the terminal are unmeasured.** The cross, rings and half disc may draw two cells wide in some fonts.
- **View state in memory**, reset at session end. A hot reload loses it (as with `brakeDraft`; unmeasured).
- **The pane redraws on its own beat** when a message is open and not every state is final, inside the 30 s beat already running. It adds no timer.

## Critique (impeccable)

DEGRADED: single-context (no tool to start an agent). The design review ran first, then the detector. `impeccable context` did not run (informed designer: the launcher fallback). The repo has no PRODUCT.md or DESIGN.md. The detector (`impeccable detect`) found nothing on either page. The browser overlay did not run: the built-in browser may not open a `file:` page, so the renders came from `shoot`. No snapshot was saved.

Design review, short form:

- Specificity: built from the intercom's own states, wording and the platform's parts. An unrelated product could not use it unchanged.
- Lowest heuristics: recognition over recall (3 of 4: Message first's glyph key must be learned; picker labels cut the text); flexibility (2 of 4: the owner types confirm, by rule).

Fixed:

- A saved message showed its raw filter token ("repo:repo-b,waiting"). It now shows the `filterRows` form, as the draft does.
- Tally first opened the newest message by default, so a refused message lower down sat hidden. It now opens each message with a state that is not normal.
- Tally first's Show Button read "Show 1". It now reads "Show 1 session" and "Hide sessions".
- Tally first's empty state said what queued means before any message existed. That row now shows only with a message.
- The Closed group repeated "no entry left" under its header. The row is the id alone.

Open:

- `not reached` and `may be queued` share `warning`. Glyph and word tell them apart; colour does not.
- Message first counts a small list three times ("Sessions (1)", the key, "repo-b (1)").
- The host's Text takes no title or accessible label. In Message first's glyph rows (choice 8), a screen reader hears the glyph, not the state word. This weighs for choice 9 (the word on each row) if the pane must read aloud. Unmeasured: what each surface's screen reader says for these glyphs.
- In Tally first, an open message's group header repeats the status line's state word (choice 8).

Questions to consider:

- Does the owner look at the pane before confirm, after it, or both? Message first serves before; Tally first serves after.
- Should a queued prompt that has not started a turn after some beats count as not normal (choice 24)?

## Label check

`label_once.py` on the 120 pages that `shoot` wrote (10 states, 3 widths, 2 themes, 2 pages): every hit is data (repo names, ids, branches, working or waiting).

## Input needed

- Choice 24: `Owner grant: yes`. Whether queued counts as normal in the status line.
- The direction: Message first recommended.
