# Waiting page short screens: failed Send and Ask sheet focus (design notes)

Mockup: `docs/design/page-short-screen-fixes.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` at origin/main 91a427a67c (unchanged at b9847d75ed). The mockup holds that page
whole, as a JSON string, without its three Google Fonts links. Each frame runs the page itself at the named size,
with a store in memory, and makes the state with the same presses a person makes. Today is the page as it is. New
adds the mockup's `#newcss` and `#newjs`. The checks under each frame measure that frame.
Rulings that bind: decision `page-ask-sheet-bar`. Both fixes keep the owner's 13:56 CST Dec 19 ruling: on a screen
500px high or less the ask receipt's first line stays whole and the newest send receipt still shows. No option draws
the send receipts giving way.

Deep links: `#s=fail|failall|fail1|rm|rm50|edit`, `&v=both|today|new`, `&t=light|dark|both`, `&w=<size>`,
`&lab=off`, `&hide=short,grow,reveal,oneline` (`hide=` with no value shows every option).
Sizes, as the notes name them: 360x300 and 480x320 (fix 1); 667x300, 640x300 and 568x320 (fix 2).
`layout.py devices` prints `unknown` for this repo. Themes: light and dark.
Fonts: the frames use the page's fallback fonts (no network). Each check below was also run with DejaVu Sans
embedded, as a Linux-width font, in a scratch copy that is not committed. Both fonts gave the same verdicts.
Rendered only with `shoot`, on this Mac's Chromium.

## Fix 1: a failed Send no longer pushes the Send row off a short screen (note `failed-send-runs-off-short`)

Cause, measured. On a phone width (520px or less) with Copy answers showing, the note takes a row of its own
(page.html: "two buttons leave the status too narrow to read"). The Send row is then 102px high, 50px over the
52px that the bar's 9.5rem floor has room for. The bar stays at its floor and the row runs off the bottom. The ask
receipt is squeezed to nothing.

Today, measured (both fonts, both themes):

| State | Size | Send row | Send in view | Ask receipt's first line |
|---|---|---|---|---|
| Part saved, 3 sends (`fail`) | 360x300 | 102px | 67% | 0% |
| Part saved, 3 sends | 480x320 | 102px | 67% | 0% |
| Nothing saved, 3 sends (`failall`) | 360x300 | 102px | 67% | 0% |
| Nothing saved, 3 sends | 480x320 | 81px | 100% | 0% |
| Part saved, 1 send (`fail1`) | both | 102px | 67% | 0% |

New, with both parts below: the Send row is 52px in every state above. Send, Copy answers, the note, the ask
receipt's first line, and the newest send receipt's headline and Undo are all 100% in view. The bar is 51% of the
screen at 360x300 and 48% at 480x320: the 9.5rem floor, as today.

### 1. Short words on a short screen (option "short"). Pick.

- What: at 500px high or less the Not saved note shows its first words: "Not saved (denied)." The rest, "from No. 35"
  and "Copy the answers and paste them in chat.", is kept for a screen reader (the page's `.sr` shape) and hidden
  from view. Those short words then stay beside Copy answers and Send, so the row is one button high.
- Gain: the row keeps its 52px, so the floor, the ask receipt's first line and the newest send all hold as ruled.
  Copy answers stays a full 44px button. Its press still says "Copied. Paste it in chat." where it was pressed
  (rule `ux-answer-at-press`).
- Loss: on a short screen the note does not name the item where the Send stopped. That item's card still holds its
  pick, and Send still counts it ("Send 1").
- Departs from: `sendAll`'s one-string bar note and the 520px rule that gives the note a row of its own while Copy
  answers shows, both at 500px high or less only. Not blocking.
- Builder: `sendAll` keeps the note's parts, and `renderBar` builds them as spans; the words are today's. The page
  case "a failed Send tells the owner to paste the copied answers in chat" still finds its words in the DOM.

### 2. The bar's floor grows by the note (option "grow"). Pick, as the backstop.

- What: at 500px high or less the bar's height limit is `max(40dvh, 9.5rem)` plus `--note-x`. `--note-x` is what the
  Send row holds above one button row (Send's height and the row's padding), set by `fitBarNote` from a
  ResizeObserver on the row. With one button row it is 0, so nothing changes where nothing is wrong.
- Gain: no note can cut the Send row: a longer error code, "Not added", "Undo failed" or the copy box. With "short"
  hidden it alone fixes every state above: the bar is then 67% at 360x300 and 63% at 480x320.
- Loss: while such a note shows, the bar takes more than its floor, and the cards above get less. The 13:56 ruling
  already lets the bar pass 40% here; this passes the 9.5rem floor too, only while a note is taller than one row.
- Builder: add `+ var(--note-x, 0px)` to the two `max-height` lines in the first `max-height: 500px` block. Its
  comment must say what it keeps in view (decision `outsider-fixed-numbers`).

### 3. Not drawn: the receipts give way while the note shows

It would keep the floor, but it hides the newest send receipt. That goes against the 13:56 CST Dec 19 ruling. Left
out on the coordinator's word.

## Fix 2: the control that answers a press in the Ask sheet stays in view (note `ask-sheet-focus-out-of-view`)

Cause, from `renderStack`. With the sheet at its end and scrolling as one (`.tight`), the code only ever scrolls the
form down (`Math.max(0, r.top - top)`). When Remove makes the last row taller, Undo remove at the row's top sits
above the form's top, and nothing brings it back. For Edit, that block is off on purpose, so the edit box grows
under the stuck button row.

Today, measured (both fonts, both themes):

| State | Size | Answer to the press | In view |
|---|---|---|---|
| Remove ask 6, 150 characters (`rm`) | 667x300, 640x300 | Undo remove | 0% |
| Remove ask 6, 50 characters (`rm50`) | 667x300, 640x300 | Undo remove | 100% |
| Edit ask 7 (`edit`) | 667x300 | edit box's first line | 56% (box 73%) |
| Edit ask 7 | 568x320 | edit box's first line | 100% |

The note's 2/3 for the 50-character ask came from the page case's own font on Linux. Neither font here reproduces
it. The state is drawn as the page case's control.

New, with "reveal": Undo remove and the edit box are 100% in view, with focus on them, in every state above. Add to
list and Send ask stay 100% in view.

### 4. The answer scrolls into the band the person sees (option "reveal"). Pick.

- What: after a press in the queued list, the control that answers it (the one `renderStack` focuses) sits whole in
  the band the person sees. The band is the list's box, or, when the sheet scrolls as one, the form down to the top
  of the stuck button row. A control taller than the band shows its top, where an edit box's caret is. The scroll
  goes up or down by the least that does it.
- Gain: one rule covers every press in the list: Edit, Done, Remove and Undo remove. No layout changes.
- Loss: the list can move up after a press. House rule `ux-press-moves-nothing` is not adopted, and this move is
  the one that brings the answer to the press.
- Builder: `revealAnswer(el)` replaces the `if (atEnd)` block at the end of `renderStack`. The page cases for Remove
  at 667 and 640 by 300 and for Edit at 568 by 320 hold; add the 150-character Remove and Edit at 667 by 300.

### 5. A removed ask on one line (option "oneline"). Drawn, not picked.

- What: in the sheet's short form, a removed ask's words are one line, cut with an ellipsis, so Remove never makes
  its row taller.
- Gain: alone it also fixes the Remove states (Undo remove 100% at 667x300 and 640x300).
- Loss: it does not fix Edit, so "reveal" is needed anyway. The removed words show only in part until Undo remove.
- Pick: not picked; "reveal" alone covers it. The mockup starts with it hidden; its "Show" control draws it.

## For the builder

- The mockup's harness (store, presses, timer freeze, checks, tags) is not for the page.
- `#newjs` wraps `renderBar` and `renderStack`. In page.html each part goes into the function it wraps.
- Page cases to add: a failed Send with an ask receipt and three send receipts at 360 by 300 and 480 by 320 (Send,
  Copy answers and the ask receipt's first line in view; the row one button high). Remove of a 150-character last
  ask at 667 by 300 and 640 by 300, and Edit at 667 by 300 (the answer at least 90% in view).

## Input Needed

- None. Items 1 and 2 keep the 13:56 CST Dec 19 ruling. Item 1 departs from two current behaviours on short screens
  only, and is not blocking.
