# Waiting page Ask sheet and send bar: three fixes (design notes)

Mockup: `docs/design/page-sheet-bar-fixes.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` on build/page-next at 3d0f793000. Its whole style block (lines 8 to 1410) is copied
into the mockup as `#pagecss`. Only `#newcss` is new.
Ruling: owner, 21:49 CST Dec 13 2026, "ya agreed", to three fixes: an Undo line inside the Ask sheet, one cap on the receipts
and the Send row on short screens, and a list that scrolls in its own box so Add and Send stay in sight.

Each frame is an iframe at the device's real size, so `dvh`, `position: fixed` and the `max-height` media queries act as
they do on a phone. Under each frame, checks measure that frame: the bar's share of the screen, Add and Send in sight, the
box in sight, the send Undo in sight. The mockup's script copies the page's after-render steps in short (`syncBarH`,
`fitSheet`, `landSent`, `updateEarlier`), so the Today frames show today's faults.

Deep links: `#s=sheet|undone|bar3|bar3ask|askonly|queue|askrcpt`, `&v=both|new|today`, `&t=light|dark|both`,
`&w=390x700|390x844|667x375|1280x800|568x320`, `&lab=off`, `&hide=head,foot,cap40,cap33`.
Sizes: 390x700, 390x844, 667x375 and 1280x800, as the brief names. 568x320 is drawn too, as the check for the bar's
floor (item 7); it is not one of the brief's sizes. `layout.py devices` prints `unknown` for this repo.
Themes: light and dark.

Measured, three send receipts, sheet closed (state `bar3`). Today: 50.4% at 390x700, 48.7% at 390x844, 59.5% at
667x375, 46.8% at 1280x800. New: 40.0% at each size. The two figures in the brief match the Today frames.

## 1. The send's Undo sits in the sheet's head row

- States `sheet`, `undone`. While the send receipts give way to the open sheet (`#sent.behind`, set by `fitSheet`), the
  head row holds one line between "Ask" and Close: the done mark, "No. 30 sent", and "Undo send (6)".
- The press calls the same `undoSend(p)` as the receipt's own Undo, and the count is the same `undoLeft(p)`. Give the
  button a new id (the mockup uses `askSentUndoBtn`).
- Gain: the line costs the sheet no height, and it never scrolls, because the head row does not scroll.
- Loss: room for words is short at 390 wide (about 84px). Longer words cut with an ellipsis and keep a `title`.
- Other option, "Foot line": the receipt in the page's one-line form (`.sline`) under the form. At 390 wide `.sline` puts
  the button under its words, so it costs about 96px of the sheet. Hide it with "Hide Undo at the sheet's foot".
- Pick: head row.

## 2. The line shows only while the receipts are behind the sheet

- Where the sheet fits beside the receipts (390x844 and 1280x800 in state `sheet`), the receipt shows in the bar as
  today, and the sheet has no line. The checks show "send Undo in sight" at every size, Today failing at 390x700 and 667x375.
- Gain: the Undo shows once on the screen (house rule `ux-label-once`, a label or status word shows once).
- Loss: the line comes and goes with `fitSheet`. That happens only when the sheet opens or closes, or a receipt lands.

## 3. Which receipt the line names

- The newest receipt whose Undo still counts. Words: "No. 30 sent" for one item, "3 sent" for more. The words name the
  writes its Undo takes back, as `sentBlock` does.
- Two Sends inside 8 s (`UNDO_S`) are rare. The older one's Undo then counts unseen, as today.
- Other option: one line for each counting receipt, at most two. Gain: no Undo runs out unseen. Loss: a second line in
  the head row does not fit at 390 wide, so it costs a row. Not drawn.
- Pick: newest only.

## 4. After the count ends, and after Undo

- After the count ends, the button leaves and "No. 30 sent" stays. After Undo: the wait mark and "Undone. No. 30 is a
  draft." The line leaves when its receipt closes (20 s, `armClose` in `openSent`), or when the receipts come back into
  view.
- The button leaves and does not keep an empty box (`.sline .btn.spent` keeps one). The line sits flush with Close, so
  an empty box would only leave a gap beside Close.
- Departs from: `.sline .btn.spent` (the ask receipt keeps the box). Not blocking.

## 5. One cap on the whole send bar: 40% of the screen

- States `bar3`, `bar3ask`. `.bar` takes `max-height: 40dvh` with any receipt. Today only an ask receipt brings that cap
  (line 541). Without one, `#sent` alone took 40% (line 571) and the Send row came on top. The receipts give way and
  scroll inside the cap. The Send row keeps its height.
- 40% is the receipts' own share today (line 570, an earlier designer's pick), so a bar with receipts is never taller
  than today's receipts alone.
- Loss: with three send receipts and an ask receipt at 667x375, the ask receipt's words scroll inside it (16px hidden:
  "The reply shows at the top of the page" is cut). Today they show whole there, because today's bar is 45.9% tall. Its
  Undo stays in sight. With an ask receipt alone (state `askonly`) the words show whole at every size.
- Other option, "Cap a third" (33.4%): with an ask receipt and three send receipts at 390x700, the newest send
  receipt's Undo is cut. Hide it with "Hide Cap a third".
- Pick: 40%.

## 6. The cap holds at every size, not only on short screens

- The brief asks for a tighter bar on short screens. Today the bar is too tall at every size (46.8% at 1280x800), and
  one rule is simpler than a cap that holds only below some height.
- Gain: one rule. Loss: on a tall desktop, three receipts scroll sooner than today.
- Departs from: the brief's "on short screens". Owner grant: yes.

## 7. What "short screen" means, and what tightens there

- The page's own line: `max-height: 500px` (lines 542 to 550), a phone on its side. No new breakpoint.
- There: the Send row takes 8px of padding (today 12px) and Send is 44px high (today 48px), as beside an ask receipt
  today (line 548). The receipts take their short form (no stamp, items beside Undo) with any receipt, not only beside an
  ask receipt (lines 558 to 569).
- The cap's floor, 9.5rem (152px), replaces today's `max(40dvh, 14rem)` beside an ask receipt (line 547). At 667x375
  the bar is 40.5%. At 568x320 it is 47.5% (today 62.8%), and the newest send receipt's headline and Undo are in sight.
  8.5rem cut that Undo at 568x320, so 9.5rem is the measured value.
- With an ask receipt and three send receipts at 568x320, the newest send receipt's Undo is cut. Today it is cut there too.
  The bar's Send and the ask's Undo stay in sight.
- Departs from: the stamp shows at 667x375 today whenever no ask receipt shows. Not blocking.

## 8. Add and Send never scroll

- States `queue`, `askrcpt`. The form no longer scrolls as one. A new wrapper, `.askfields`, holds the About choices, the
  label and the box, and scrolls on its own. The button row sits under it in no scroll box. The list sits under the
  buttons, as ruled (waiting-page item 218, "Stack, then send"; `page-ask-queue-notes` item 1), and scrolls in its own
  box (`.stack`).
- Today's sticky row (line 1139) cannot stop the row leaving at the top when the list is scrolled to. Its short-screen
  release beside an ask receipt (lines 1153 to 1157) put the row below the visible part. Both go.
- What gives way, in order: the list, down to its floor (9.5rem, or 6rem on a short screen: its head and about one ask),
  then the About choices, the label and the box. The row never gives way. The tray's large shrink weight
  (`flex: 0 1000 auto`) makes it give way first. `.askfields` has no floor, so on a very short sheet the box is cut, never
  the buttons. On a short screen the box is 66px high (two lines, the height the page gives a list ask's edit box).
  When the list grows, `.askfields` scrolls to its end, so the box stays in sight.
- Checks: Add and Send in sight in every New frame, at five sizes, both themes, every state. The box is in sight at the
  brief's four sizes. At 568x320 the box is cut by up to 49px (six asks) and 24px (beside an ask receipt). Today fails
  Add and Send in `queue` at every size, and in `askrcpt` at 667x375 and 568x320.
- Loss: the list shows little. Asks whole in sight, of six: 1 at 390x700, 1 at 390x844, 2 at 1280x800. At 667x375 none
  is whole: the box shows the newest ask's first line with its Edit and Remove. Item 10 says how many sit above.

## 9. On a short, wide screen the hint sits beside the buttons

- At `max-height: 500px` and 521px wide or more, the hint shares the row with Add and Send (today it takes a row of its
  own, line 1142). The row is 48px high, not 76px. Copy ask, when it shows, takes a row under them.
- Gain: 28px for the box and the list on the most crowded screen. Loss: a long hint (an error) wraps beside the buttons
  and makes the row taller.
- Departs from: line 1142, the hint on its own row. Not blocking.

## 10. The list's head counts what sits above

- "Not sent yet" gains "5 earlier" at its right, in the send receipts' own words and type (`.sent-earlier`). It counts
  the asks whose top is above the box's top, not counting the newest. The newest ask lands as `landSent` lands a
  receipt: at the box's foot, or at its own top when it is taller than the box.
- Gain: the owner sees that the list holds more than the box shows. Loss: one more thing for `renderStack` to keep
  right on scroll.

## 11. fitSheet reads the new scroll parts

- `fitSheet` sends the receipts behind the sheet when `.askfields`, `.stack` or the form overflows. Today it reads the
  form alone. So while the list scrolls, the receipts give way, and the head line carries the Undo.

## For the builder

- Markup: wrap `#askAbout`, the "Your ask" label and `#askText` in `<div class="askfields" id="askFields">`. Add the head
  line, hidden by default, between the sheet's `h2` and `#askClose`. Add the count span to the list head in `renderStack`.
- In the mockup, `:root #bar:not(#n)` only outweighs today's `:has()` rules. In page.html, change lines 541 and 547 in
  place, and drop the extra weight.
- The mockup's harness, its tags and its checks are not for the page.

## Input Needed

- Item 6: Owner grant: yes. The cap holds at every size, not only on short screens.
- Item 8: at 667x375 the list box shows one line of one ask. Is that enough, or should the open sheet on a short screen
  also cover the bar's Send row, to give the list about 60px more? Not drawn.
