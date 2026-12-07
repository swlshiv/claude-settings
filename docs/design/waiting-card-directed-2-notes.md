# Page question cards and order, directed designer 2: design notes

Mockup: `docs/design/waiting-card-directed-2.html`. Screen: `skills/waiting-page/page.html` at main 72849ccfeb, `buildCard`, `optCard`, `recLine`, `threadEl` and `sorted`.
Designer kind: directed. Direction: dense triage list, answerable in place, phone first.
Deep links: `#s=list|picked|none|open|sent|empty|writer|tiers|whyfold`, `&w=all|1280|390`, `&t=both|light|dark`, `&lab=off`, `&hide=writer,tiers,whyfold`.
Sizes: 1280 for the Mac (the brief names no Mac size; 1280 sits in page.html's wide band, 961 px and up) and 390 for the phone, from the brief. `layout.py devices` prints `unknown`. Themes: light and dark, side by side by default.
Tokens: page.html's `:root`, dark and `[data-theme]` blocks, word for word; the font link is dropped so the file opens with no network. Space on the 4 px step.
Content: sample items, marked Sample on the page. Field names are the database's (SKILL.md "The database").
Owner approved (18:40 CST Dec 6): the answer first, options early, details folded, an earlier note in one line, the recommended mark on the option card only, a plain title. Each item below that carries one of those cites it.

## 1. A row, not a card (pick), state `list`, focus `#orderStake`

- Each item is one row in one surface panel, with a 1 px rule between rows. The tier keeps its 4 px left edge and its shape (square, triangle, circle).
- Row, top to bottom: a meta line (shape, No., stops N or due day, New reply, minutes, age, other repo), the plain title, the earlier line, the answer, then None of these, Add note and Details.
- At 720 px of list width and up, the answer sits in a right column (300 to 400 px) beside the title. Below that, the row is one column. The row reads its own box with a container query (ux-component-reads-its-box).
- Gain: a phone screen shows the whole first item and its options; the desktop list shows four to five answerable items per screen against about two today. Loss: the reasoning (context, gain, lose) is one press away.
- Departs from: page.html `buildCard` — the order of parts, and the stakes, context and ref lines move into Details. Owner approved (18:40 CST Dec 6). Not blocking.

## 2. Options as compact rows, star and reason on the option (pick), state `list`, focus `#whyOnOption`

- An option is one 44 px row: letter chip, label, and on the recommended option a gold star chip. The word "Recommended" shows on the first starred option of the page only; each later star carries it for a screen reader (ux-label-once).
- `why` prints once, as a muted line under the first starred option. No card-level Recommended panel.
- `how`, `gain` and `lose` move into Details, "The options compared". The `≠` marks of `differs` go with them.
- A tap anywhere on the row picks; a second tap on a picked radio clears it, as today. No option is checked on load in any state (decision `page-never-preselects`).
- Gain: the star and its reason sit on the thing they recommend, with no repeat. Loss: gain and lose are no longer read beside each option on the first look.
- Departs from: page.html `recLine` — drawn no more; `optCard` `.pick` — the star becomes an inline chip on the label line; `optCard` `.how`/`.tr` — folded into Details. Owner approved (18:40 CST Dec 6). Not blocking.

## 3. The reason in Details instead (hide: "Why in Details"), state `whyfold`, focus `#whyFolded`

- The star stays on the option; `why` moves into Details as "Why the starred option". The state opens No. 912's Details to show it.
- Gain: every option row is one line high. Loss: a star with no reason on the first look. Pick: no (item 2).

## 4. The earlier answer and reply in one line (pick), states `list`, `open`

- One chip line: "Reply: <reply> You, <time>: <choice>, “<note>”". The reply leads, since it is the new part. One line, cut with an ellipsis; a press opens it in place to full text.
- Gain: a returning item costs one line, not a grey block of three to six. Loss: a long reply needs a press.
- Departs from: page.html `threadEl` and `lastAnswerEl` — one line instead of the "Your last answer" block and the "Reply:" paragraph; the reply comes first. Owner approved (18:40 CST Dec 6), except the reply-first order, which is this design's call. Not blocking.

## 5. Details holds the rest (pick), state `open`, focus `#detailsOpen`

- Order inside: stops sentence (`holds`), answer-by time (`by`), Waiting on line, context, the options compared, Why here (`rankWhy`) with ref, Lands in and Added, then Park.
- Gain: one place for every field the answer does not need. Loss: Waiting on was promoted to its own visible line recently (design `page-recommend-waiting-on`); here it folds again. The meta line keeps the stops count and the due day.
- Departs from: page.html `buildCard` `.waitline` — folded. Owner approved "details folded" (18:40 CST Dec 6), but the line was made visible after the owner asked what an item waits on (design `page-recommend-waiting-on`, item 8). Folding it reverses that. Owner grant: yes. Not blocking.

## 6. Park moves into Details (pick)

- The acts row keeps None of these, Add note and Details. Park sits at the foot of Details with one line on what it does.
- Gain: the acts row fits 390 px on one line. Loss: Park takes two presses.
- Departs from: page.html `parkBtn` in `.alts` — moved. Owner grant: no. Not blocking.

## 7. The note box opens on demand (pick), state `none`, focus `#noneRow`

- "Add note" opens the note box under the acts row. None of these opens it too, with the label "What do you want instead? (needed)", as today.
- A typed note keeps the box open. Gain: about 90 px less per row. Loss: the box is one press away.
- Departs from: page.html `buildCard` `.note` — always drawn today. Owner grant: no. Not blocking.

## 8. Order: most at stake first, the page orders (pick), state `list`, focus `#orderStake`. Owner grant: yes

- Who sets priority: the page, from fields the writer already sets. What it ranks by, in order:
  1. Tier: stops work (`holds`), then due (`by`), then whenever.
  2. Inside stops work: more `stops` first.
  3. Inside due: the nearest `by` first.
  4. Then the writer's `rank`, lower first.
  5. Then the oldest `added` first, since an old ask has waited longest.
- One list, one key line above it. A thin divider names each tier once ("Stops work", "Due soon", "Whenever"). No repo sub-groups: an item of another repo carries an "about <repo>" chip and sorts by the same key. New or seen does not reorder; New reply marks it.
- Gain: the top row is always what stops the most work, and a deadline is never under a ranked item with none. The writer's rank only breaks ties, so a stale rank cannot bury a stop. Loss: the writer cannot lift a one-stop item over a two-stop one.
- Departs from: page.html `sorted` keys — today `due` and `calm` put `rank` before deadline and kind, every tier puts new before seen, the newest comes first (ruling page-newest-first, 2026-11-12 21:37 CST), and each tier splits by repo (`repoPlan`). `TIER_KEY` words change to one key line. Owner grant: yes, since it changes ruling page-newest-first. Not blocking.

## 9. Order: the writer's one rank (hide: "Writer's order"), state `writer`, focus `#orderWriter`

- The page writer sets one `rank` across the whole list; the page draws that order and adds nothing. No dividers: each row's shape carries the tier.
- Gain: judgement beats counts (a quick task that unblocks three lanes can lead). Loss: the order is as fresh as the writer's last placing; every arrival is unplaced until the writer's next wake. Pick: no.
- Departs from: SKILL.md `rank` ("It never moves an item to another tier"). Owner grant: yes. Not blocking.

## 10. Order: today's tiers (hide: "Today's tiers"), state `tiers`, focus `#orderTiers`

- Today's three tier heads, keys and order, with the new row form inside. "Asked before" splits seen rows, as today.
- Gain: no ruling changes. Loss: three heads, three keys and a seen split before the owner reads one question. Pick: no; it is drawn so the row form can be judged apart from the order.

## 11. After Send and empty, states `sent` and `empty`

- `sent`: a sent row sinks to Answered as one line (No., title, choice, filing state, Change); the next open row takes its slot (`SENT_MOVE` "sink", as today).
- `empty`: "Nothing waits on you. A session adds an item here when it needs your word." and one control (ux-unknown-is-not-empty). The control's target (the Ask tab) is this design's call.

## 12. Every field stays reachable (the `itemFields` block)

- Row, visible: `n`, `title`, `kind` (options or steps), `stops` (count), `by` (day), `minutes`, `added` (age), `repo` (chip when not this repo), `replied` (New reply), `reply` and `lastAnswer` (earlier line), `options` labels, `recommended` and `pick` (star), `why` (under the star), `multi` (ticks), `steps`, `command` (copy buttons), `lane` and `waits` (meta, as today; not drawn in the sample).
- On the option row, visible, not drawn in the sample: an option `note` ("Now means: …"), the `widens` warning, and `ranked` Up and Down. A ruling warning must not fold.
- Details: `holds`, `by` (full time), `context` with its Waiting on and Departs from lines, option `how`, `gain`, `lose`, `differs`, option `links`, task `links`, command text, `rankWhy`, `alone`, `ref`, `home`, `added` (full time), `owner` (an older item only).
- As today, outside the row: `short` (overview rail), `group` (one frame, "goes with No."), `arbiter` and `ruled` (Arbiter rulings), `closed` and `dismissed` (Answered).
- Not drawn, as today: `id`, `status`, `holdsLane`, `stands`, `port`, `checked_with`, `shown`.
- Not drawn here, needs a pass: `look` and `designs`. A picture option keeps today's option-card picture, full width above the option row, and `MIN_PIC` and `check_designs.mjs` (decision `page-item-design`) still measure `.opic .dfitwrap` at 390 px. The builder must keep that selector or move the check with it.

## 13. Measured on the renders

- 390 px, light and dark: the first item, its earlier line, three options and the acts row fit in 560 px under the tabs. The acts row fits one line.
- 1280 px: rows run about 150 to 290 px high (1 sample render); the list shows four to five items per 1000 px screen.
- `label_once.py` on one frame: no hit. `impeccable detect`: 0 findings.
