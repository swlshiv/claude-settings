# Waiting page short screens: failed Send and Ask sheet focus (design notes)

Mockup: `docs/design/page-short-screen-fixes.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` at origin/main 91a427a67c (unchanged at b9847d75ed). The mockup holds that page
whole, as a JSON string, without its three Google Fonts links. Each frame runs the page itself at the named size,
with a store in memory, and makes the state with the same presses a person makes. Today is the page as it is. New
adds the mockup's `#newcss` and `#newjs`. The checks under each frame measure that frame.
Rulings that bind: decision `page-ask-sheet-bar`.
- owner, 2026-12-19 13:56 CST: on a screen 500px high or less the bar keeps its 9.5rem floor, the ask receipt's first
  line stays whole, and the newest send receipt still shows.
- owner, 2026-12-20 13:43 CST: the open copy box lifts the bar's floor by 5.5rem, on a screen 500px high or less, and
  nothing else. This is the one exception to the 13:56 floor. The owner's priced cost runs until a Send succeeds. Lane
  choice, not the owner's words: the page closes the box when a Send starts (page.html:3771, `sendAll`) and on any
  change to an answer (`edited()`, page.html:2186). It does not wait for the Send to succeed.
Built: item 1 ("short", pick; the words are hidden only when the bar is crowded), item 2 ("grow", under the 13:43 CST
ruling) and item 4 ("reveal", pick). Item 3 is not drawn.

Deep links: `#s=fail|failall|fail1|copied|copybox|rm|rm50|edit`, `&v=both|today|new`, `&t=light|dark|both`,
`&w=<size>`, `&lab=off`, `&hide=short,grow,reveal,oneline` (`hide=` with no value shows every option; with no `hide`
the mockup starts with "grow" and "oneline" hidden).
Sizes, as the notes name them: 360x300 and 480x320 (fix 1); 667x300, 640x300 and 568x320 (fix 2).
`layout.py devices` prints `unknown` for this repo. Themes: light and dark.
Fonts: the frames use the page's fallback fonts (no network). Each check below was also run with DejaVu Sans
embedded, as a Linux-width font, in a scratch copy that is not committed. Each frame of that run reported the
DejaVu face as loaded. Both fonts gave the same verdicts. Rendered only with `shoot`, on this Mac's Chromium.

## Fix 1: a failed Send no longer pushes the Send row off a short screen (decision `page-ask-sheet-bar`; note `failed-send-short-320` for what it still misses)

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

- Built (page.html:3682-3697, 3786-3787, 651-658). The note is two parts: the first words ("Not saved (denied).")
  and the rest ("from No. 35" and "Copy the answers and paste them in chat."), which sit in `.rest` spans. `fitBarNote`
  runs when the bar changes. At 500px high or less, at any width, it marks the rest with the `.sr` shape (out of view,
  read by a screen reader) and sets `.crowded` only when the note's words cut the ask receipt's first line or the
  bar's content overflows its height limit. Otherwise the whole note shows.
- Built, while `.crowded` is set and Copy answers shows: the note's own row is dropped, so the note sits beside Copy
  answers and Send (page.html:656), and Copy answers and Send take 8px sides (page.html:657). At 520px wide or less
  without `.crowded`, the note keeps its own row (page.html:651), as today.
- Design, measured in the mockup (the refused-Send page cases, `REFUSED_SEND_CASES` at 360x300 and 480x320, run `underLimitWithReceipts`: the bar's cap, the Send row at 99% or more in view, and receipt parts that scroll inside their boxes. They do not assert the ask receipt's first line; a test-author is adding that assert, and it is not on the branch yet. The mockup's numbers are not re-measured on the page): the row keeps its 52px, so
  the floor, the ask receipt's first line and the newest send all hold as ruled. Copy answers stays a full 44px
  button. Its press still says "Copied. Paste it in chat." where it was pressed (rule `ux-answer-at-press`). With 16px
  sides, DejaVu Sans at 360x300 made "Copied. Paste it in chat." wrap to three lines (row 71px, ask receipt's first
  line 7%).
- Loss: on a short screen the note does not name the item where the Send stopped. That item's card still holds its
  pick, and Send still counts it ("Send 1"). The note wraps in a narrow column. A crowded bar drops the rest from
  view at any width at 500px high or less. That case is unmeasured on the built page.
- Departs from: `sendAll`'s one-string bar note, now built as parts. The 520px own-row rule (page.html:651) is kept,
  and only a crowded bar moves the note beside the buttons. Not blocking.
- Builder: the page case "a failed Send tells the owner to paste the copied answers in chat" (skills/waiting-page
  tests, page.test.mjs) reads the bar's text, which keeps the hidden words.

### 2. The open copy box lifts the bar's floor (option "grow"). Built under the 13:43 CST ruling.

- Built (page.html:547-551, 2186). At 500px high or less the bar's height limit is `max(40dvh, 9.5rem)`. While the copy
  box is open it is `max(40dvh, calc(9.5rem + 5.5rem))` (page.html:551), so the cap is 15rem (240px at a 16px root
  size) and the 40% share stays. `edited()` closes the box. It runs when a Send starts (`sendAll`, page.html:3771) and
  on any change to an answer. The comment at
  page.html:548-549 says what the 5.5rem keeps in view. The mockup's `--note-x` version is not the built code, and
  page.html has no `--note-x`.
- Gain: the open copy box fits in the bar with the Send row and the status line. The page test (the copy box cases in
  skills/waiting-page/tests/page.test.mjs) runs at 360 by 300 and 390 by 500, with an ask receipt and three send
  receipts showing and a refused answer opening the box. It asserts the box, Send and the status line at 90% or more
  each, and the bar within its cap. The mockup measured the copy box and the ask receipt's first line at 100% in view, with
  the bar at 76% at 360x300 and 65% at 480x320. The page cases assert the cap and 90% in view at 360x300 and 390x500; the mockup's 76% and 65% are not re-measured.
- Loss, as the owner accepted it: while the box is open, the bar covers most of a screen 500px high or less, and the
  cards above get less room.
- Builder: none. Decision `outsider-fixed-numbers` applies to the 5.5rem, and its comment is at page.html:548-549.

### 3. Not drawn: the receipts give way while the note shows

It would keep the floor, but it hides the newest send receipt. That goes against the 13:56 CST Dec 19 ruling. Left
out on the coordinator's word.

## Fix 2: the control that answers a press in the Ask sheet stays in view (decision `page-ask-sheet-bar`)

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
  and with a 143-character one (commit da12b23f9c8). The Edit case at 568 by 320 holds. The Edit case at 667 by 300 is built (commit cee266841af, a quarter of the edit box's first line in view).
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
- Page cases, all built: a refused Send with an ask receipt and three send receipts at 360 by 300 and 480 by 320
  (`REFUSED_SEND_CASES`, page.test.mjs), Remove of a 143-character last ask at 667 by 300 and 640 by 300 (commit
  da12b23f9c8), and Edit at 667 by 300 (commit cee266841af).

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
- P2, built: the refused-clipboard copy box lifts the bar's floor (item 2, under the 13:43 CST Dec 20 ruling). The
  page cases assert the cap and 90% in view at 360x300 and 390x500; the mockup's numbers are not re-measured.
- P2, open: on a short screen the Not saved note does not name the item (item 1's loss).
- P3, open, mockup only: the harness tags sit over the buttons in some frames; `&lab=off` removes them.
- P3, open: item 4 moves the list after a press.

## Input Needed

- Item 2 for a tall note that is not the copy box (a longer error code, "Not added", "Undo failed"): not granted, not
  built. Options: a) grant it; b) leave it out. Recommendation: b, because the owner's 13:43 CST Dec 20 ruling covers
  the copy box only.
- Critique question: on a short screen, is "Not saved (denied)." enough, or must the note name the item where the
  Send stopped? Naming it costs a second line, which passes the floor.
- Critique question: should item 4's scroll be instant, or animate for people who allow motion?
