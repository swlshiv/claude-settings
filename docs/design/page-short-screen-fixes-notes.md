# Waiting page short screens: failed Send and Ask sheet focus (design notes)

Mockup: `docs/design/page-short-screen-fixes.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` at origin/main 91a427a67c (unchanged at b9847d75ed). The mockup holds that page
whole, as a JSON string, without its three Google Fonts links. Each frame runs the page itself at the named size,
with a store in memory, and makes the state with the same presses a person makes. Today is the page as it is. New
adds the mockup's `#newcss` and `#newjs`. The checks under each frame measure that frame.
Rulings that bind: decision `page-ask-sheet-bar`, the owner's 13:56 CST Dec 19 ruling: on a screen 500px high or
less the bar keeps its 9.5rem floor, the ask receipt's first line stays whole, and the newest send receipt still
shows. The picks (items 1 and 4) keep that ruling. Item 2 passes the floor and is drawn for the owner only, hidden
by default.

Deep links: `#s=fail|failall|fail1|copied|copybox|rm|rm50|edit`, `&v=both|today|new`, `&t=light|dark|both`,
`&w=<size>`, `&lab=off`, `&hide=short,grow,reveal,oneline` (`hide=` with no value shows every option; with no `hide`
the mockup starts with "grow" and "oneline" hidden).
Sizes, as the notes name them: 360x300 and 480x320 (fix 1); 667x300, 640x300 and 568x320 (fix 2).
`layout.py devices` prints `unknown` for this repo. Themes: light and dark.
Fonts: the frames use the page's fallback fonts (no network). Each check below was also run with DejaVu Sans
embedded, as a Linux-width font, in a scratch copy that is not committed. Each frame of that run reported the
DejaVu face as loaded. Both fonts gave the same verdicts. Rendered only with `shoot`, on this Mac's Chromium.

## Fix 1: a failed Send no longer pushes the Send row off a short screen (note `failed-send-runs-off-short`)

Cause, measured. On a phone width (520px or less) with Copy answers showing, the bar note takes a row of its own
(page.html: "two buttons leave the status too narrow to read"). The Send row is then 81px or 102px high, over the
52px that the bar's 9.5rem floor has room for. The bar stays at its floor and the row runs off the bottom. The ask
receipt is squeezed to nothing. The same happens after the Copy answers press, which writes a new note in the row.

Today, measured (both fonts, both themes):

| State | Size | Send row | Send in view | Ask receipt's first line |
|---|---|---|---|---|
| Part saved, 3 sends (`fail`) | 360x300, 480x320 | 102px | 67% | 0% |
| Nothing saved, 3 sends (`failall`) | 360x300 | 102px | 67% | 0% |
| Nothing saved, 3 sends | 480x320 | 81px | 100% | 0% |
| Part saved, 1 send (`fail1`) | 360x300, 480x320 | 102px | 67% | 0% |
| After Copy answers (`copied`) | 360x300, 480x320 | 81px | 100% | 0% |
| After Copy answers, clipboard refused (`copybox`) | 360x300, 480x320 | 137px | 100% | 0% (copy box 0%) |

New, with "short" alone (the pick): in `fail`, `failall`, `fail1` and `copied` the Send row is 52px. Send, Copy
answers, the note, the ask receipt's first line, and the newest send receipt's headline and Undo are all 100% in
view. The bar is 51% of the screen at 360x300 and 48% at 480x320: the 9.5rem floor, as today.
In `copybox` the box opens under the row, and "short" alone cannot hold it: the row is 127px at 360x300 and 108px
at 480x320, the copy box 17% and 57% in view, and the ask receipt's first line 0%. Only item 2 fixes that state.

### 1. Short words beside the buttons on a short screen (option "short"). Pick.

- What, at 500px high or less, at any width: the Not saved note shows its first words: "Not saved (denied)." The
  rest, "from No. 35" and "Copy the answers and paste them in chat.", is kept for a screen reader (the page's `.sr`
  shape) and hidden from view.
- What, at 500px high and 520px wide or less, while Copy answers shows:
  - The note sits beside Copy answers and Send, and wraps there, instead of taking a row of its own. That also holds
    "Copied. Paste it in chat." on two short lines beside the buttons.
  - Copy answers and Send take 8px sides, as the bar's send receipt buttons already do on a short screen
    (page.html, `.bar .sent .row .btn`). With 16px sides, DejaVu Sans at 360x300 made "Copied. Paste it in chat."
    wrap to three lines (row 71px, ask receipt's first line 7%).
- Gain: the row keeps its 52px, so the floor, the ask receipt's first line and the newest send all hold as ruled.
  Copy answers stays a full 44px button. Its press still says "Copied. Paste it in chat." where it was pressed
  (rule `ux-answer-at-press`).
- Loss: on a short screen the note does not name the item where the Send stopped. That item's card still holds its
  pick, and Send still counts it ("Send 1"). The note wraps in a narrow column. A wide short screen (wider than
  520px, 500px high or less) also loses those words, though the row has room for them there. That case is unmeasured.
  A builder may limit the hiding to 520px wide or less; the mockup does not draw that.
- Departs from: `sendAll`'s one-string bar note, the 520px rule that gives the note a row of its own while Copy
  answers shows, and the bar buttons' 16px sides, all at 500px high or less only. Not blocking.
- Builder: `sendAll` keeps the note's parts, and `renderBar` builds them as spans; the words are today's. The page
  case "a failed Send tells the owner to paste the copied answers in chat" still finds its words in the DOM.

### 2. The bar's floor grows by the note (option "grow"). Drawn, hidden by default. Owner grant: yes

- What: at 500px high or less the bar's height limit is `max(40dvh, 9.5rem)` plus `--note-x`. `--note-x` is what the
  Send row holds above one button row (Send's height and the row's padding), set by `fitBarNote` from a
  ResizeObserver on the row. With one button row it is 0, so nothing changes where nothing is wrong.
- Gain: no note can cut the Send row: the copy box, a longer error code, "Not added" or "Undo failed". It is the only
  drawn fix for `copybox`: with it the copy box and the ask receipt's first line are 100% in view, and the bar is
  76% of the screen at 360x300 and 65% at 480x320. With "short" hidden it alone also fixes `fail` (bar 67% at
  360x300, 63% at 480x320).
- Loss: it passes the ruled 9.5rem floor while a note or the copy box is taller than one row, and the cards above get
  less. The 13:56 ruling sets that floor, so this needs the owner's grant.
- Pick: not picked. It stays in the mockup, hidden; its "Show" control draws it.
- Builder, only on a grant: add `+ var(--note-x, 0px)` to the two `max-height` lines in the first
  `max-height: 500px` block. Its comment must say what it keeps in view (decision `outsider-fixed-numbers`).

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

The note's 2/3 for the 50-character ask and its Edit case at 568x320 came from the page case's own font on Linux.
Neither font here reproduces them. The 50-character state is drawn as the page case's control.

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
- Built: `revealAnswer(el)` runs last in `renderStack` (page.html:4530). The `if (atEnd)` block before it
  (page.html:4520-4523) is kept, not replaced. The Remove cases at 667 and 640 by 300 run with a 50-character last ask
  and with a 143-character one (commit da12b23f9c8). The Edit case at 568 by 320 holds. No Edit case at 667 by 300 is
  built yet (see For the builder).
- The 568 by 320 Remove case (`ask sheet: six queued asks at 568 by 320`) first expected the form at its end (commit
  5775eacfb10). Commit 681a5a08450 changed it. It now passes when the form is at its end (2 px slack), or when the
  focused Undo remove sits flush with the band edge that the reveal moved it to (1 px slack). This follows rule
  `ux-answer-at-press` (docs/design/principles.md). The owner never ruled on "exactly at its end". The cost is the
  Loss above.

### 5. A removed ask on one line (option "oneline"). Drawn, not picked.

- What: in the sheet's short form, a removed ask's words are one line, cut with an ellipsis, so Remove never makes
  its row taller.
- Gain: alone it also fixes the Remove states (Undo remove 100% at 667x300 and 640x300).
- Loss: it does not fix Edit (the edit box stays 56% in view), so "reveal" is needed anyway. The removed words show
  only in part until Undo remove.
- Pick: not picked; "reveal" alone covers it. The mockup starts with it hidden; its "Show" control draws it.

## For the builder

- The mockup's harness (store, presses, timer freeze, checks, tags) is not for the page.
- `#newjs` wraps `renderBar` and `renderStack`. In page.html each part goes into the function it wraps.
- Page cases to add: a failed Send with an ask receipt and three send receipts at 360 by 300 and 480 by 320, before
  and after the Copy answers press (Send, Copy answers and the ask receipt's first line in view; the row one button
  high). Remove of a 143-character last ask at 667 by 300 and 640 by 300 is built (commit da12b23f9c8). Still to add:
  Edit at 667 by 300 (the answer at least 90% in view).

## Critique (impeccable, degraded: one context, no browser overlay)

Assessment A, design review of the New frames:

| Heuristic | Score (0-4) | Note |
|---|---|---|
| Visibility of system status | 3 | The Not saved and Copied notes stay in view beside the buttons; the item name is lost on a short screen. |
| Match with the real world | 4 | The page's own words, unchanged. |
| User control and freedom | 4 | Send, Copy answers, Undo send and Undo remove all stay in view. |
| Consistency and standards | 4 | 8px button sides follow the bar's own short-screen rule. |
| Error prevention | 3 | The refused clipboard still cuts the row without item 2. |
| Recognition over recall | 3 | The person must recall which item failed, from its card. |
| Flexibility and efficiency | 3 | No change. |
| Aesthetic and minimalist design | 3 | The note wraps in a narrow column at 360px. |
| Error recovery | 3 | Copy answers works; the copy box state needs item 2. |
| Help and documentation | 3 | No change. |

Assessment B, checks: the detector (`impeccable detect`) found nothing. Contrast, tokens and fonts are the page's
own.

Findings, and what was done:

- P2, fixed: the hidden note words were first drawn with `display: none`, which a screen reader skips. They now use
  the page's `.sr` shape.
- P2, fixed: "Copied. Paste it in chat." wrapped to three lines in DejaVu Sans at 360x300 and cut the ask receipt.
  The buttons' 8px sides fix it (item 1).
- P2, open: the refused-clipboard copy box still cuts the row with the pick alone. Item 2 is the drawn fix; it needs
  the owner's grant.
- P2, open: on a short screen the Not saved note does not name the item (item 1's loss).
- P3, open, mockup only: the harness tags sit over the buttons in some frames; `&lab=off` removes them.
- P3, open: item 4 moves the list after a press.

## Input Needed

- Item 2, Owner grant: yes. May the bar pass its 9.5rem floor while the copy box or a tall note shows? Options: a)
  yes, add "grow" (the copy box and the ask receipt's first line stay in view; the bar is 76% at 360x300); b) no, the
  copy box runs off a short screen, as today. Recommendation: a, because the copy box is the last way to get the
  answers out after a failed Send.
- Critique question: on a short screen, is "Not saved (denied)." enough, or must the note name the item where the
  Send stopped? Naming it costs a second line, which passes the floor.
- Critique question: should item 4's scroll be instant, or animate for people who allow motion?
