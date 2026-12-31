# reply-row-buttons: notes

Designer kind: informed. Mockup: `reply-row-buttons.html`. Screen: the buttons at the foot of an opened row in the
"New replies" strip. Today's page was read from `skills/waiting-page/page.html` at a1b935eae6 (`replyRow`, `replyForm`,
`askReplyEnd`).

Owner, 00:13 CST Dec 31, 2026: "this barrage of buttons could be cleaner too on the page", and "sometimes the close
button shows in like a color sometimes its like plain text color".

## Frame

- Sizes: phone 390 and desktop 1100, light and dark. `layout.py devices` prints `unknown` for this repo, so these are the
  sizes of the design `strip-reply`.
- Colours: what the page's `derive` gives for this repo's brand.
- Links: `#s=<state>`, with `kept-filed`, `kept`, `filed`, `plain`, `box`, `off` or `card`. No `s` shows all. Add
  `&t=light|dark`, `&w=1100|390`, `&labels=off`, `&chrome=off`, or `&v=today` for today's buttons.
- Focus ids: `f-<state>-1100` and `f-<state>-390`.

## Design choices

1. **The foot holds the same three buttons in every row: Reply, Mark unread, Close.** Reply and Mark unread sit at the
   left and Close at the right edge. Gain: one line at both sizes, and each button is always in the same place. Loss:
   Close is farther from Reply on a desktop. Departs from: `.rs-acts`, which packs the buttons to the right and wraps.
   The left side and the order are those of `askReplyEnd` on a card.
2. **Close is always outlined, in the page's colour.** The reply box's Close (`replyForm`, class `rx`) is outlined too,
   on a card as well, so a press on Reply does not turn Close grey. Gain: one look. Loss: a plain row has no solid
   button. Solid is left for Send reply, the one act that sends. Departs from: `replyRow`, where Close is solid, or quiet
   on a kept pick, and choice 8 of `strip-reply-notes.md`.
3. **"Go to its card" is a link in the "You picked" box.** The card holds the pick, so the way there sits with it. It uses
   the page's `.linkbtn`. A kept pick always has that box (`keptOf` needs a pick, and `pickLine` words it). Gain: the foot never
   grows. Loss: at the end of a long reply the link is above, not beside the buttons. Departs from: `replyRow`, where it
   is an outlined button at the foot.
4. **"Filed in" has its own line above the buttons, at every size.** So do "Goes to cs triage to act on now." and "Cannot
   be sent." Gain: a long tag never pushes a button down. Loss: one short line more on a desktop. Departs from: `.rs-acts`,
   which puts it beside the buttons on a desktop.
5. **Mark unread stays quiet, as today.** It is quiet at a thread's end too (`restoreBtn`). Gain: two outlined buttons, not
   three. Loss: it reads less like a button.

No act goes. Every act of today's row stays.

## For the builder

- `skills/waiting-page/page.html`: `replyRow`, `replyForm`, and the `.rs-acts` and `.rs-where` rules with their phone rule.
- The two tests on the presses' weights in `skills/waiting-page/tests/page.test.mjs` (names start "strip reply: the
  presses' weights") pin the old weights of Close and of Go to its card.
- Keep the ids `rsreply-`, `rsgo-`, `rsu-` and `rsx-`. The focus code reads them.
- With no "Filed in" line, draw no empty line.

## Critique pass

Run in one context: this designer has no agent tool. The repo has no PRODUCT.md or DESIGN.md. The detector found nothing.

- Fixed: the mockup's own control labels ran into each other.
- Kept: after a long reply, Go to its card can be out of view above (choice 3).
- Kept as today: Close in the reply box shuts the box, and Close in the row takes the row away. One word, two results.
