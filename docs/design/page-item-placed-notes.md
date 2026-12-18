# Waiting page item placement, lucidity slice 2: design notes

Mockup: `docs/design/page-item-placed.html`. Screen: `skills/waiting-page/page.html` at 943055b329, `buildCard` and `bundleEl`. Decision: `lucidity-design`, design point 3 and the Q1 ruling (owner, 13:47 CST Dec 6).
Each focus below is an outer section id, so it resolves in the mockup document (`reference/designs.md`, `focus`).
Deep links: `#s=unplaced|askplace|noreason|placed|group|grouplab|toprow|today`, `&w=all|390|800|1280`, `&t=light|dark`, `&lab=off`, `&hide=grouplab,toprow,askplace`.
Sizes: 390, 800 and 1280. `layout.py devices` prints `unknown`, so these are page.html's own bands (`max-width: 520px`, `960px`), as `page-none-key` drew them. Themes: light and dark.
Tokens: page.html's `:root` block, copied word for word. The repo has no `tokens/tokens.json`.

## 1. "Not placed" warning, states `unplaced` and `noreason`, focus `#placeUnplaced` and `#placeNoReason` (pick)

- Under the title, a dashed due-coloured box: "Not placed. Its place in this list is a guess until the page writer adds:" and one bullet for each missing part ("a rank, with a one-line reason"; 'a group, or "stands alone"').
- It names only what is missing, as `placementProblem` will report it. A rank with no `rankWhy` shows only the reason bullet (`noreason`).
- Dashed edge and no fill, not `.status.broken` (solid ring, fill, `role="alert"`), which today means "cannot be answered". This item can still be answered, and Send is not blocked.
- An old item from before the guard's cutoff (No. 12 in `unplaced`) draws the same way. The page does not know the cutoff.
- Gain: the owner sees which items the page writer has not judged. Loss: one more box on unplaced cards.

## 2. "Ask to place" (hide: "Ask to place"), state `askplace`, focus `#placeAskPlace`. Owner grant: yes (ruled out, item 1037: not built)

- A button in the warning puts a placement request to the page writer in the Ask box. It does not send.
- Gain: the warning leads on (ux-no-dead-end). Loss: a control inside a warning; on a phone the card grows by about 90 px.
- Departs from: `buildCard`, whose status lines hold no controls. Same question as `page-none-key` item 3.

## 3. Why here, under the title, state `placed` (pick), focus `#placePlaced`

- One muted line under the title: an order glyph and `rankWhy`. The words "Why here:" show on the first card of the page only. Later cards show the glyph, and the words stay for a screen reader. This copies `seenHead` (`SEEN_WORDS`). Whether `label_once.py` stays clean is unmeasured: the check read the harness page, and the screen sits in iframe srcdoc.
- Gain: the owner sees why the item sits where it does. Loss: one line per card.

## 4. Stands alone, state `placed` (pick)

- In the top row, a broken-link glyph. The words "Stands alone" show on the first such card only, by the same rule as item 3.
- Gain: you see that the page writer judged the item's relations. Without the mark, "alone" and "never judged" look the same. Loss: one more mark in the top row.

## 5. Group rank in the group head, state `group` (pick), focus `#placeGroup`

- The group head gets a third row: "Ranks as a group:" and the group's own reason.
- A member whose `rankWhy` only shares the group's priority draws no line of its own.
- A member with its own rank shows its own line, such as "Ahead of its group: …". That fits the Q1 ruling: some members of a group can be answered first.
- The group's order is not changed. `sorted` still places a group at its best member's rank (`rk`).

## 6. Each member says it (hide: "each member says it"), state `grouplab`, focus `#placeGroupLab`

- Every member shows "Shares this group's priority."
- Gain: each card reads alone. Loss: the same words repeat in every member (ux-label-once).

## 7. Reason in the top row (hide: "reason in the top row"), state `toprow`, focus `#placeTopRow`

- The reason joins "waited" and "goes with" in the top row, on a line of its own.
- Gain: no new row under the title. Loss: the top row of metadata turns into prose, and a long reason pushes the title down anyway.

## Builder must know

- `rankWhy` and `alone` are not in `itemFields` (`page.html`, the `itemFields` block). Until they are added, every placed item draws "This item carries a field the page does not draw", and the guard refuses the write. Add both in the same change.
- The group's own rank has no data home: `groups/<slug>` holds `title` and `why` only. Item 5 needs a field such as `rank` and `rankWhy` on `groups/<slug>`, set by the writer. Owner grant: yes (decision `lucidity-design` says "A group can carry a rank of its own" but names no field).
- `placementProblem` returns the list of missing parts; the card draws one bullet per part. One home for the words.
- Kept: the card's top row, title and context, `bundleEl`'s title and why, and Send.
