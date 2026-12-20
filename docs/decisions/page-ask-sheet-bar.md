# The waiting page's Ask sheet and send bar

## The ruling

- Owner, 2026-12-13 21:49 CST, "ya agreed": three fixes on the waiting page. An Undo inside the Ask box, a tighter bar, and a queued list that scrolls on its own.
- Owner, 2026-12-13 22:39 CST, "Every size": the 40% limit on the receipts and the Send row holds on every screen size.
- Owner, 2026-12-17 11:47 CST, answer a on the question card about the 14rem exception, "a) Drop the exception. Gain: the 40% limit holds on every size. Lose: under 340px high the newest send's Undo can be cut. approved": the 14rem exception for screens under 340px high is dropped, in every state, an ask receipt and a send receipt showing too. Under 340px high the newest send receipt's Undo can be cut; the receipts scroll inside the bar.
- Owner, 2026-12-19 13:56 CST, "a) Keep the floor (my pick). Gain: your ask stays readable and the newest send still shows. Lose: under 380px high the bar takes more than 40%." and "ok": on a screen 500px high or less the bar keeps its 9.5rem floor, so under 380px high it takes more than 40%. The 40% limit holds elsewhere. There the ask receipt's first line stays whole, the newest send receipt still shows, and its Undo can be cut.

- Overflowing sheet (lane direction, no owner words): `.tight` applies wherever the sheet's form overflows, at any screen height. The whole form then scrolls as one, with Add and Send stuck to the foot and the queued list above the button row, so Add and Send stay in sight and the list stays reachable. This departs from the owner's 21:49 "queued list that scrolls on its own".
- Accepted cuts (lane picks; refuters agreed). A cut hides the end of a receipt's text until it scrolls, because the receipt scrolls inside itself. The send receipt's Undo and the ask receipt's first line stay whole where the page cases pin them. No number was added to fix a cut. The page cases, the design read and the fix checks measure the cuts, so this record keeps no pixel counts.
  - Sheet shut, bar at its 40% limit: the ask receipt's not-told note is cut at the sizes where the bar is full, such as 667 by 375, 360 by 480 and a phone. This is the cost of the owner's 22:39 "Every size" limit.
  - Sheet open at 568 by 320, and at 360 by 480 and 375 by 480 beside a send receipt: the not-told note is cut.
  - Sheet shut, two or more send receipts: the told ask receipt's second line is cut at 360 to 390 wide and 501 to 520 high.
  - Sheet shut, two or three send receipts, at 568 by 320, 480 by 320, 320 by 300 and 360 by 300: about half of the ask receipt's Undo shows at rest, and scrolling never shows it whole. Page cases at 568 by 320, 320 by 300 and 360 by 300 tap the centre of the shown part and reach the button. This is a lane pick, refuter agreed; the owner's words do not cover it.
  - Sheet shut, two or three send receipts, at 360 by 400: the ask receipt's second line is cut.
  - Sheet shut, two or more send receipts, on a short phone over 500px high: the ask receipt's first line can be cut. At 500px high or less it is no accepted cut (the 13:56 CST ruling above).
- Known gap, not an accepted cut: after a failed Send the Send row grows, can run off a screen 500px high or less, and the ask receipt's first line is mostly cut (note `failed-send-runs-off-short`).
- Headline before the items (lane pick, measured; no owner words). Sheet shut, 500px high or less, beside an ask receipt: the newest send receipt's headline leads its item chips, so the chips can be cut and show on scrolling. With the chips first, the headline is cut at 320 and 640 wide.
- Short sheet form to 600px high (lane pick, measured; no owner words). On a phone width (520px or less), the open sheet takes its short form at up to 600px high, not 500px, so the Ask box and the first queued row keep 25% in view beside an ask receipt. The long form fell short at 520 to 560 high and held from 580. Cost: from 501 to 600 high the sheet leaves 12px at the top of the screen, not 80px, so it covers the repo bar that showed above it. Wider screens keep the long form.
- On-screen numbers in `skills/waiting-page/page.html`: 600px high for the sheet's short form, 17dvh and 35dvh (the ask receipt's height cap, with and without a send receipt), 6rem (the list floor on short sheets), 9.5rem (the bar floor above), `max(5rem, 25dvh)`, 40dvh, the send box's floor `calc(16px + 44px)` (the receipt's padding plus the Undo button's height), at 500px high or less the 18px "earlier" row, the 4px receipt padding and the Send row's 4px, on a short screen 521px wide or more the Ask row's 8px gaps and button sides, and the ask receipt's shrink ratio of 1000. They only change what a person sees. Decision `outsider-fixed-numbers` approves such a number when a comment by it says what it keeps in view and how it was chosen (owner, 2026-12-13 12:15 CST). A number whose comment does not say so falls under the fixed-numbers rule.

`docs/design/page-sheet-bar-fixes-notes.md` holds the design. On a screen 500px high or less, the 40% limit has a floor of 9.5rem.

Kind: process
Home: skills/waiting-page/page.html
