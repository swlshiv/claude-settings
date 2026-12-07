# Page question cards, round 2, directed designer 2: design notes

Mockup: `docs/design/waiting-card-r2-directed-2.html`. Screen: the page's Questions tab, `skills/waiting-page/page.html` on origin/main (`buildCard`, `optCard`, `recLine`, `lastAnswerEl`, `threadEl`, `sorted`, the `.bar` block).
Designer kind: directed. Direction: compact stacks that open in place; the closed form shows the title, a problem line and option chips with gain and loss; the open form shows the full text.
Deep links: `#s=sheet|open|allopen|picked|none|ranked|look|task|sent|empty`, `&opts=grid|rows`, `&open=many|one`, `&prior=line|mark`, `&lead=two|one`, `&w=both|mac|390`, `&t=both|light|dark`, `&h=full`, `&lab=off`, `&hide=opts-rows,open-one,prior-mark,lead-one` (any of the eight `<choice>-<value>` keys).
Sizes: Mac at 1280 wide, 900 high; phone at 390 wide, 844 high. `layout.py devices` prints `unknown` for this repo, so the Mac width is taken from page.html's wide band (961 px and up) and the phone width from the brief. Themes: light and dark. Each frame scrolls on its own; `&h=full` draws every frame at full height.
Tokens: page.html's `:root`, dark and `[data-theme]` blocks, word for word, also set on `.screen[data-theme]` so one file draws a light and a dark frame. New: the house 4 px space steps `--space-1` to `--space-8` (tokens.md). The font link is dropped, so the file opens with no network and the faces fall back to the system face.
Samples: round 1's items, from `waiting-card-informed-1` (912, 921, 924) and `waiting-card-directed-1` (412, 399 and 401 as a group, 405, 408, 377, 352), plus 923. No round 1 item had several paragraphs of background, so this mockup lengthens 912 to four paragraphs and 412 to three. Field names follow SKILL.md "The database".

## 1. The stack: question over answers, closed by default (pick), state `sheet`, focus `#readAll`

- Each item is one stack in its tier's panel, with a 1 px rule between stacks. Top to bottom: the meta line (tier shape, No., stops N or by date, New reply, repo, minutes, age), the title, the problem line with Read all, the earlier answer line, the option chips, then None of these and Add note.
- Every part sits full width under the one above it, at every width. Nothing sits beside the question.
- Gain: the owner reads the question, sees what is at stake for each option and picks, with no press to open. Loss: a stack with three options is about 345 to 400 px on the Mac and 640 to 730 px on the phone.
- Departs from: page.html `buildCard`. The stakes, Waiting on and Departs from lines, option `how`, ref and Park move into the open form. Owner grant: yes, because the Waiting on line was made visible on the owner's ask (design `page-recommend-waiting-on`); here it folds. Not blocking.

## 2. The problem line is the opening of the background (pick), focus `#problemLine`

- Closed, the stack shows the first paragraph of `context`, cut at two lines. The Departs from and Waiting on lines never feed it. On a task it shows the "Why yours:" line.
- Read all, beside it, names the paragraph count: "Read all (4 paragraphs)". Open, the cut lets go and the rest follows in place, in a 68-character column at 16 px with 1.65 line height. A second Close sits at the foot of a long open stack.
- Gain: one plain way to read all of a long background, at the place the owner already reads. Loss: the cut can fall mid-sentence.
- Departs from: page.html `buildCard` `.ctx`, which draws all of `context` today. Not blocking.

## 3. Problem line: one line (hide: "One line"), `&lead=one`, focus `#problemLine`

- The same, cut at one line. Gain: about 24 px less per stack. Loss: on the phone one line holds about six words. Pick: no.

## 4. Option chips side by side (pick), focus `#optsGrid`

- A chip is the option's letter, its label, then "+ gain" and "− loss" on their own lines, in full. Gain and loss are never cut.
- The chips fill a grid whose column count comes from the space: three on the Mac list, one on the phone.
- A press anywhere on a chip picks it; a second press on a picked chip clears it, as `optCard` does today. Nothing is picked on load in any state (decision `page-never-preselects`).
- Gain: the options read as a row of a sheet, and three options take one band on the Mac. Loss: a two-option item leaves the third column empty.
- Departs from: page.html `optCard`, which draws the same parts in a card with `how` on top. `how` moves to the open form. Not blocking.

## 5. Option chips one per row (hide: "One per row"), `&opts=rows`, focus `#optsRows`

- On a list 40 rem wide and up, each option is one row: label and star in the first column, gain in the second, loss in the third. Below that width it is the same as item 4.
- Gain: gains and losses line up down the page, so the owner compares down a column. Loss: measured about 10 per cent taller than side by side on the Mac sample. Pick: no.

## 6. The star and its reason sit on the recommended chip (pick), focus `#starOnChip`

- The recommended chip ends in a gold strip with the star and `why`. The word "Recommended" shows on the first star of the screen only; each later star names itself to a screen reader through its icon (ux-label-once).
- A ranked item stars each recommended key with its place ("1st", "2nd"); `why` sits on the first.
- The star is gold and never fills the chip; a pick fills it in the accent colour and fills the letter.
- Departs from: page.html `recLine`, the card-level "Recommended:" panel, which is not drawn. Not blocking.

## 7. Earlier answer in one line (pick), state `sheet`, focus `#priorLine`

- Closed: "Reply: <reply> You, <time>: <choice>, “<note>”", cut to one line. Open: "Your last answer" and "Reply" in full, under the background.
- Gain: a returning item costs one line. Loss: a long reply needs Read all.
- Departs from: page.html `lastAnswerEl` and `threadEl`, drawn in full today. Not blocking.

## 8. Earlier answer as a mark only (hide: "Mark only"), `&prior=mark`, focus `#priorMark`

- Closed, only the "New reply" mark in the meta line. Gain: one line less. Loss: the owner opens the stack to learn what changed. Pick: no.

## 9. Any number open, with Open all (pick), state `allopen`, focus `#openMany`

- Each stack opens and closes on its own. Open all, at the head of the list, opens every stack; it reads Close all when every stack is open.
- Gain: the owner can read two related items side by side in the flow. Loss: an open stack pushes the rest down.

## 10. One open at a time (hide: "One at a time"), `&open=one`, focus `#openOne`

- Opening a stack closes the one open before it. No Open all. Gain: the list never grows past one open stack. Loss: two items cannot be read together. Pick: no.

## 11. None of these and the note stay in reach (pick), state `none`, focus `#noneBtn`

- Each decision's foot holds None of these and Add note. None of these opens the note box with "What do you want instead? (needed)", as today; the bar says which item still needs its note.
- A task's foot holds Mark done and Add note. Park and the record line ("Lands in …. Asked by …") show in the open form.
- Departs from: page.html `buildCard` `.note`, always drawn today, and `parkBtn`, in the acts row today. Not blocking.

## 12. Ranked multi (pick), state `ranked`, focus `#rankedStack`

- Each chip has a tick box. On a ranked item the tick shows the owner's place as a number, in the order ticked. Under the chips, "Your order" lists the ticked options with Up and Down, in the closed form too, so the owner orders without opening.
- Gain: ticking and ordering both happen in the closed form. Loss: the owner's numbers (in the tick) and the star's places ("1st") sit on the same chip; the star uses words and gold, the tick uses digits and the accent colour.
- Departs from: page.html `optCard` ranked, where Up and Down sit on each card. Not blocking.

## 13. Pictures per option (pick), state `look`, focus `#lookStack`

- A picture option keeps its picture at the top of its chip, at chip width, in the closed form too. The chip keeps today's `.opic .dfitwrap` classes.
- Measured (1 sample each): 290 by 181 px on the Mac list and 284 by 178 px at 390, so not the strip that `MIN_PIC` (120) refuses.
- Builder note: `check_designs.mjs` (decision `page-item-design`) measures `.opic .dfitwrap` at 390 px. Keep that selector, or move the check with it.

## 14. A task with a command (pick), state `task`, focus `#taskStack`

- Closed: the "Why yours:" line, the steps, a closed "Mac command" and "PowerShell command", each with Copy that works while closed, the links, then Mark done and Add note. Open: the rest of the background, Park and the record line.
- On Windows the PowerShell row goes first, as today (`buildCard` command block). The mockup draws the Mac order.

## 15. One order line, shown by default (pick), focus `#orderLine`. Owner grant: yes

- One line above the list: "Order: what stops work first, the most stopped first; then the nearest deadline; then the writer's rank; then newest." Tier heads keep their shape and name once each.
- A group sits at its best member. Inside Blocking, 921 (rank 1) comes before the group 399 and 401 (rank 3): both stop one thing.
- The other repo's items keep their sub-head ("About other/home"), as `repoPlan` does today.
- Departs from: page.html `sorted`. Today `keys.due` and `keys.calm` put `rank` before the deadline and the kind; this order puts the deadline before `rank`, as the brief's page rule says. Today `part` puts an arrival first and new items before seen ones in every tier; this order has no new or seen split. `TIER_KEY` becomes one line. Owner grant: yes, since it changes how a seen item sorts (SKILL.md `rank`, "new items come first, then seen ones"). Not blocking.

## 16. One Send for many answers, with Undo (pick), states `picked` and `sent`, focus `#barStatus`, `#undoBtn`

- The bar at the foot lists what is ready ("Ready: No. 412 B, No. 921 A, No. 405 done.") and sends all of it with one press. Send is off, with its reason on hover and focus, until one answer is ready.
- After Send: "Sent 3: No. 412, 921, 405." with Undo send and an 8-second count, as today. The sent stacks leave their tiers for Answered, one folded line each, and the next stack takes the slot (`SENT_MOVE` "sink").

## 17. Empty, state `empty`, focus `#emptyState`

- "Nothing waits on you. A session adds an item here when it needs your word." and one control, Write an ask (ux-unknown-is-not-empty).

## 18. Measured density (1 sample render each, state `sheet`)

- Mac, list about 1000 px wide: stacks run 248 to 511 px, 369 px on average. A 900 px window, less the header, tabs and bar, shows about two closed stacks.
- Phone, 390 px: stacks run 317 to 844 px, 575 px on average. A screen shows about one stack.
- The floor on height is the rule that gain and loss stay visible: three options at 390 px are about 330 px of chips.
- Not drawn: two columns of stacks on the Mac. It would show about three stacks per window, at the cost of a reading order that runs down one column and then the next.

## 19. Every field stays reachable

- Closed: `n`, `title`, `kind`, `stops` (count), `by` (day), `minutes`, `added` (age), `repo`, `replied` (New reply), `reply` and `lastAnswer` (one line), `context` (first paragraph), `options` (label, gain, lose, `design`), `recommended` and `why` (star), `multi` and `ranked`, `steps`, `command`, task `links`.
- Open: all of `context`, `holds`, `by` (full time), the Waiting on and Departs from lines, option `how`, option `links`, `ref`, `home`, `owner`, `added` (full time), Park.
- Not drawn here, as today: an option `note`, the `widens` warning and `differs` marks. Each goes on the chip in the closed form; a ruling warning must not fold. `short` stays on the rail; `group` stays as one frame.

## Critique (impeccable, single context: no sub-agent tool in a designer agent)

- Detector: 0 findings. `label_once.py`: one hit, "designer's pick", in the mockup's own controls, not the screen.
- Fixed: "Show details" and "Read all" named one act two ways; now "Read all" everywhere. The hidden tier name on each stack and in the rail repeated the tier heads; the rail list now carries it as its accessible name. Later stars repeated a hidden "Recommended"; the icon now names itself.
- Open: density is about two stacks per Mac window (item 18). The owner's numbers and the star's places share a ranked chip (item 12).

## Input Needed

- Owner grant: yes, item 1: the Waiting on line folds into the open form.
- Owner grant: yes, item 15: the order drops the new-before-seen split and puts the deadline before the writer's rank.
- Question: is about two closed stacks per Mac window dense enough, or should the next round draw two columns of stacks (item 18)?
