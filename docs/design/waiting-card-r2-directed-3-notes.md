# Waiting sheet: notes (waiting-card-r2-directed-3)

Designer kind: directed. Direction: one continuous document-style sheet. Each question is a full-width section, with its long text above its options. A thin map of all questions sits at the edge, and one Send sits at the foot.

Mockup: `docs/design/waiting-card-r2-directed-3.html`. Sample figures only. Tokens: the page's own `:root` (`skills/waiting-page/page.html` on main, after #4439, the last change to the page).

## Deep links

Hash keys, any order:

- State `s=`: `main` (default, nothing picked), `picked` (four answers ready, the ranked multi ordered), `none` (None of these, note needed), `expanded` (all background open), `sent` (after Send: Undo at the foot, four cards in Answered), `empty`.
- Theme `t=light|dark`. With no `t`, `prefers-color-scheme` decides.
- Choices: `opts=rows|cols`, `bg=lead|all`, `side=margin|inline`, `map=num|names`, `send=foot|bar`. The first value of each is my pick.
- `at=<id>` opens scrolled to one part, such as `at=q-408`, `at=foot` or `at=opts-merge-queue-shape`.
- `lab=off` hides the dashed Today and New labels. `kit=off` hides the mockup frame. `hide=opts-cols,map-names` hides options from the choice panel.

Sizes: Mac desktop at 1440 x 900, and phone at 390 x 844, each in light and dark. The device list read `unknown` (`layout.py devices`), so both sizes come from the brief. The phone is a real 390 px viewport, not a frame inside a desktop page.

Density, measured on the default render (`#kit=off&lab=off`, 1440 wide): the whole page is 5,983 px tall, down from 6,681 px before the critique fixes. The 8 questions take about 5,000 px, so about 600 px per question, or about 1.5 questions per 900 px viewport. These figures come from 1 sample.

## Choices

Each item: what it is, the gain, the loss, my pick. Each choice has a Hide control in the panel. The focus element is named after each choice.

1. **Options: one row per option, gain and loss in columns** (`opts=rows`, focus `opts-merge-queue-shape`).
   - What: each option is one full-width row under the question. Its key and label sit on the left, its gain in the middle column and its loss in the right column. The eye reads gains down one column and losses down the next. Below 640 px of sheet width, the row stacks.
   - Gain: you compare options down the columns, and every gain and loss stays visible. No row is clipped, even on a phone.
   - Loss: a long label wraps in a narrower column.
   - Alternative, `opts=cols`: today's option cards side by side, under the question.
   - Picture questions (No. 918) always use cards side by side. A row would shrink the picture toward the strip that `MIN_PIC` exists to stop (decision `page-item-design`).
   - Pick: rows.
   - Departs from: `page.html` `.opts` (an auto-fit grid of cards) — rows for options with no picture.

2. **Background: the first paragraph, then Read all** (`bg=lead`, focus `bg-merge-queue-shape`).
   - What: the first paragraph shows at reading width, 68 characters at most. One button reads "Read all background (3 more paragraphs)" and opens the rest in place. `s=expanded` shows every one open.
   - Gain: a plain way to read all of it, which names how much is left. The sheet stays dense.
   - Loss: one press per long item.
   - Alternative, `bg=all`: every paragraph always shown.
   - Pick: lead.
   - Departs from: `page.html` `.ctx.clamp` with the 220-character "More context" button. Paragraphs replace a three-line clamp, and the button says how much it opens.

3. **Side notes in the margin** (`side=margin`, focus `lede-merge-queue-shape`).
   - What: on a sheet 760 px wide or more, "Waiting on" and "Departs from" sit in a 250 px margin beside the background. Below that width they sit in line.
   - Gain: the options start higher on desktop (the amount was not measured). The reading column holds only the thread and the background.
   - Loss: on a short background, the margin can run longer than the text beside it.
   - Alternative, `side=inline`: today's order, where Waiting on sits above the background and Departs from sits under it.
   - Each label shows in words once on the page. Later sections carry its glyph and hidden words, as `placeFirst` does today.
   - Pick: margin.
   - Departs from: `page.html` `.waitline`, which is drawn in line above the context.

4. **Map: numbers only** (`map=num`, focus `map`).
   - What: a 76 px column at the left edge, sticky. It shows a tier shape where each tier starts, then one line per question with its number, and a dot once an answer is ready. At its foot it shows "N ready" and a jump to the foot. On a phone it becomes a thin strip at the bottom edge, in thumb reach. It holds no Send.
   - Gain: every question stays in view at once, at little width.
   - Loss: a number does not say what the question is. Its title shows on hover.
   - Alternative, `map=names`: 200 px wide, with the item's `short` name.
   - Pick: numbers.
   - Departs from: `page.html` `.rail` (a 240 px sticky overview with progress and tier chips).

5. **Send: one Send at the foot** (`send=foot`, focus `foot`).
   - What: after the last question, the foot lists each ready answer by number and pick. One button reads "Send 4 answers". After Send, the same place shows "Undo send (8)". The sent sections sink, folded, to Answered below the foot (`SENT_MOVE` "sink", kept). The map jumps to the foot.
   - Gain: you read what will be sent before you send it. The document ends where the act is.
   - Loss: after one answer near the top, you jump or scroll to send it.
   - Alternative, `send=bar`: the foot lists what is ready, and Send stays in today's fixed bar.
   - Pick: foot.
   - Departs from: `page.html` `.bar` and `renderBar` (a fixed bar at the viewport's foot). **Owner grant: yes.**

## Fixed parts (no choice)

6. **The star and its reason sit on the recommended option only.**
   - "Recommended" shows in words once on the page. Each later star is gold, with hidden words. The star has gold text on no fill, so it never reads as picked; a pick is the accent border and tint.
   - On No. 408, the ranked multi, both stars carry an ordinal (1st, 2nd), and the reason sits on the first.
   - Nothing is preselected (decision `page-never-preselects`).
   - Departs from: `page.html` `recLine` (a recommendation line above the options). It is dropped. **Owner grant: yes.**

7. **Ranked multi.** You tick the options, then a ticked row shows "Your 2nd" with Up and Down. A move that cannot happen is off, and says why. The sample in `s=picked` orders Unit tests before Lint, against the recommended order, so the two marks differ on purpose.

8. **Order.** The page rule, said once under the sheet title: what stops work first, most stopped first, then the nearest deadline, then the writer's rank. A group sits at its best member's place. Each tier word shows once, on its chapter head; the map carries the tier as a shape only.

9. **Kept as today.**
   - The top row: number, stops N, New reply, waited.
   - The holds and due stake bands.
   - Your last answer and the reply, above the background.
   - None of these, Park and the note.
   - The task's steps, its two command blocks with Copy, and its links.
   - Lands in, from and added, under each question.
   - On a wide sheet the note sits beside None of these and Park, one row less per question. On a phone it sits under them.

## Checks

- `label_once.py` on shoot's HTML: "Waiting on" and "Departs from" each count once visible and the rest as screen-reader words (`.sr`). The check reads clipped `.sr` text as shown, so these are possible false hits. The page's `placeFirst` text likely hits the same way; that was not run.
- impeccable detect: one hit, `cramped-padding` on `.hdr`. It is a false hit: the header's `.in` child insets its text by 16 px.
- impeccable critique ran in one context, because this agent has no sub-agent tool. It ran without the overlay, because the built-in browser does not open `file:` pages.
- Full-page phone shots draw the fixed map strip at the first viewport's foot. That is a full-page capture effect: on the phone it stays at the bottom edge.
