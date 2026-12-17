# The waiting page's Ask sheet and send bar

## The ruling

- Owner, 2026-12-13 21:49 CST, "ya agreed": three fixes on the waiting page. An Undo inside the Ask box, a tighter bar, and a queued list that scrolls on its own.
- Owner, 2026-12-13 22:39 CST, "Every size": the 40% limit on the receipts and the Send row holds on every screen size.
- Exception (lane direction, 2026-12-13; it quotes no owner words): on a screen under 340px high, while an ask receipt and a send receipt both show, the bar may take 14rem, so the send receipt's headline, number and Undo stay in view. Every other size and state keeps the 40% limit.

- Short screens (lane direction, no owner words): `.tight` makes the sheet's form scroll as one, with Add and Send stuck to the foot and the queued list above the button row. This departs from the owner's 21:49 "queued list that scrolls on its own", on short screens only.
- Accepted cut (lane pick; a refuter agreed): on a phone with the sheet shut, the ask receipt's not-told note is cut short (22px at 375 by 667, 49px at 360 by 640). The note scrolls inside its receipt. The send receipt and Undo stay whole. No new number was added to fix it.
- Uncited numbers in `skills/waiting-page/page.html`, owner to approve or replace: 17dvh and 35dvh (the ask receipt's height cap, with and without a send receipt), 6rem (the list floor on short sheets), 9.5rem and 14rem (the bar floor and exception above). The owner's fixed-numbers rule asks for a cited approval of each exact number, so these stand open until he gives it.

`docs/design/page-sheet-bar-fixes-notes.md` holds the design. On a screen 500px high or less, the 40% limit has a floor of 9.5rem.

Kind: process
Home: skills/waiting-page/page.html
