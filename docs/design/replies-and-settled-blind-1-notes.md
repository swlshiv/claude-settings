# Replies and settled items: blind designer 1

Designer kind: blind. Mockup: `replies-and-settled-blind-1.html` in this folder. Every name, figure
and reply in it is sample data.

The brief withholds today's screen, so every outlined part is labelled "New:". No "Today:" label
and no "Departs from:" line is given, because the current behaviour was not read.

Deep links use the hash: `c=tabs|move`, `s=start|arrive|reading|ask|settled|empty|loading|failed`,
`t=light|dark` (no `t` follows the system), `d=phone|laptop|both` (no `d` draws the phone alone
on a screen under 1180 px, else both), `tab=replies|questions|sent` (Replies first only),
`labels=0` hides the New labels, `hide=tabs,move` hides options, `old=search` draws item 6's other
choice.

Focus ids: `opt-replies-first` and `opt-whose-move` carry each option. `settled-count` (Replies
first) and `settled-tally` (Whose move) carry items 5 and 6.

Sizes drawn: phone 390 px and laptop 1100 px, the two devices the brief names. Themes: light and
dark.

## Options

1. **Replies first.** Three tabs by type: Replies, Questions, Sent. Replies is the first tab and
   the page opens on it. On the phone, an Ask button sits in the middle of the bottom tab bar; on
   the laptop, a rail holds Ask and the tabs, beside a list and a reading pane.
   - Gain: a pattern he already knows from mail. A reply never shares a list with answered items.
     The unread count is on the Replies tab from every tab.
   - Loss: a reply and the question it answers live on different tabs. A reply that arrives while
     he is on Questions shows only as a badge and a short notice.
   - Pick: the safe option, if the owner wants the least to learn.

2. **Whose move.** No tabs. The screen splits by who holds the next move. Above the line: "Your
   move", where replies come first, then questions. Below the line (phone) or to the right
   (laptop): "With sessions", a tray of every answer and side question a session still holds, with
   the Ask field in it. A reply rises out of the tray into your side. A sent answer drops into the
   tray. Settled items leave the page and become marks on a tally.
   - Gain: one glance answers "what is mine to do". Replies sit above questions with no tab to
     switch. The Ask field is always on screen, in thumb reach, so a side question never moves him.
     Nothing answered stays in front of him.
   - Loss: a structure he must learn once. The tray takes about 140 px of the phone screen at all
     times.
   - Pick: **this one.** It answers all three of his quotes at the root: replies cannot be buried,
     asking needs no navigation, and settled items do not pile up.

## Design choices

3. **A reply leads with its decision.** Each reply card shows the session, the age, then the
   reply's first line in large type, then what it answers, then a two-line preview.
   - Gain: he reads the decision without opening the card.
   - Loss: a session that writes a weak first line gives a weak card.
   - Pick: keep. Sessions should be held to a decision-first first line.

4. **Settle is one press, with Undo in place.** "Settle" turns the card into a thin "Settled"
   row with Undo for 6 seconds, then the row leaves. On the laptop, the key `e` settles the open
   reply.
   - Gain: the answer to the press shows where he pressed (house rule ux-answer-at-press). A
     mistaken press is undone in place.
   - Loss: one press per reply. No "settle all".
   - Pick: keep. A "Settle all read" control can come later if he asks.

5. **Settled items clear at midnight.** Replies first shows "N settled today. They clear at
   midnight." with a Show control and Bring back. Whose move shows a tally of marks with the
   same list behind it.
   - Gain: nothing piles up past one day, and no account switch is needed to clear it.
   - Loss: a settled reply is not on the page after midnight. It is still in the session's own
     record, but not one press away.
   - Pick: clear at midnight. Other choices: clear at once, keep 7 days. The other choices change
     one line of copy only, so they are not drawn.
   - Owner grant: yes. It changes what he can get back from the page.

6. **The page keeps no list of older settled items.** After midnight, the page shows nothing about
   them, not even a search.
   - Gain: the page holds only what needs him.
   - Loss: to find an old reply, he asks a session or reads the records.
   - Pick: no list. Other choice: a search field for older settled replies, under the settled
     count (Replies first) or in the tally list (Whose move). Deep link `old=search`, or the
     "Search older settled" control.
   - Owner grant: yes. It removes a way back to old replies.

7. **The side question asks from anywhere and keeps his place.** Replies first: a bottom sheet
   over the current tab (phone) or a popover from the rail (laptop, key `/`). Whose move: the
   field in the tray, always on screen. A draft survives closing. The scroll and the notes on
   cards survive each re-draw (house rule ux-keep-what-was-made). "To" picks any session, or "Any
   session", which sends to the coordinator.
   - Gain: a side question costs no navigation.
   - Loss: "Any session" hides who answers until the reply comes.
   - Pick: keep.

8. **A follow-up starts from the reply.** "Ask a follow-up" (Replies first) or "Follow up" (Whose
   move) opens a field under the reply, sent to the same session.
   - Gain: the follow-up he described ("a random / adjacent follow up question") starts where the
     thought starts.
   - Loss: none found.
   - Pick: keep.

9. **Picking an option opens one Send button.** A tap picks an option. Only then do a note field
   and "Send <option>" show, on that card only. A sent card becomes a thin "Sent" row with Undo,
   then leaves.
   - Gain: one Send on screen at a time. No accidental send on a tap.
   - Loss: two taps to answer.
   - Pick: keep.

10. **The session's recommended option is marked by colour and its name.** The option the session
    recommends has a green edge and "<session>'s pick".
    - Gain: the label differs per card, so it reads as data, not a repeated label (house rule
      ux-label-once).
    - Loss: longer than one word.
    - Pick: keep.

11. **Unknown is not empty.** Loading shows "Checking for replies and questions" with placeholders.
    A failed read says "The page could not read your items." with Try again, and blanks every count
    and the tray (house rule ux-unknown-is-not-empty). Empty says one sentence and one control that
    leads on (Ask a session).
    - Pick: keep.

12. **A live arrival moves; a deep link does not.** A reply that arrives while he looks rises from
    the tray (Whose move) or slides in (Replies first), with a ring for 3 seconds and a short notice.
    Reduced motion shows the ring only. The `s=arrive` deep link shows the landed reply with the ring
    and no motion, so a screenshot is stable.
    - Pick: keep.

## Considered and dropped

13. **A thread per session.** Each session as a chat thread. Dropped: he thinks in decisions, not
    in sessions, and a busy day has many sessions.
14. **One card at a time, swipe to settle.** Dropped: it hides how many items wait, and a swipe is
    easy to make by mistake one-handed.

## Input Needed

- Item 5, Owner grant: yes. Clear settled items at midnight, at once, or after 7 days.
- Item 6, Owner grant: yes. No list of older settled items, or a search for them.
