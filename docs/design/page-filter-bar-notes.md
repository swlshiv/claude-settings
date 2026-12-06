# Waiting page filter and order bar, lucidity Q7 ruling 7a: design notes

Mockup: `docs/design/page-filter-bar.html`. Screen: `skills/waiting-page/page.html` at 943055b329: `renderList`, `repoPlan`, `renderRail` and `renderBar`. Decision: `lucidity-design`, the section on sorting and filtering by lane, concept and session. The Q7 ruling (14:14 CST Dec 6) picks filters on `owner`, `lane` and `repo` now, and `concept` later. No concept filter is drawn.
Deep links: `#s=bar|filtered|empty|cleared|bylane|onerepo|nodata|chips`, `&w=all|390|800|1280`, `&t=light|dark`, `&lab=off`, `&hide=chips,bylane`.
Sizes: 390, 800 and 1280. `layout.py devices` prints `unknown`, so these are page.html's own bands. Themes: light and dark. Tokens: page.html's `:root` block, word for word.

## 1. One row of native selects at the top of the list column, state `bar` (pick), focus `#fbBar` (each focus is an outer section id)

- The row has four selects: "Asked by" (`owner`), "Lane" (`lane`; an item with no lane shows as "No lane"), "Repo" (`repo`) and "Order".
- Each option shows its count over all open items, so a count never moves when another filter changes.
- A set filter gets a thicker accent edge and a bold value, so the cue is a shape as well as a colour.
- The row sits beside the list it changes (ux-control-beside-area).
- Gain: native selects, 44 px tall, work on a phone with no new widget. Loss: you need two taps to see a value list.

## 2. Count and Clear, states `filtered` and `empty`, focus `#fbFiltered` and `#fbEmpty`

- "Showing 4 of 11." and one "Clear filters" button.
- A filter that empties the list keeps the filters and shows one sentence and one control: "No open item matches these filters." and "Clear filters" (ux-unknown-is-not-empty).
- The overview shows only the tiers that still hold a match, with matching counts. The sent count stays whole-page.

## 3. A group is never split, state `filtered`

- A group with one matching member shows whole. The other member is drawn dashed and muted, with "Outside your filter: asked by <session>".
- This follows `repoPlan`, which never splits a group. Gain: the owner answers a group in one sitting. Loss: the list shows a card the filter did not ask for.

## 4. The send bar counts hidden answers, state `filtered`

- "2 ready, 1 of them hidden by your filters." Send still sends every staged answer, as it does today.

## 5. Just cleared, state `cleared`, focus `#fbCleared`

- "Filters cleared. Showing all 11." shows where the Clear button was (ux-answer-at-press).

## 6. Order by lane or session (hide: "order by lane or session"), state `bylane`, focus `#fbByLane`

- Inside each tier, one head per lane, then "No lane" last. "By session" works the same way. Tiers still lead, and the writer's order holds inside each head.
- Under a lane head, a card drops its own "waits on lane" mark (ux-label-once).
- There is no "By repo" option. Page order already splits a tier by repo (`repoPlan`).
- Gain: the owner can answer everything for one lane together. Loss: one more control.

## 7. No repo filter on a one-repo page, state `onerepo`

- A filter that would change nothing is absent, not disabled (ux-control-earns-place). The same rule hides "Lane" when no item has a lane, and "Asked by" when one session asked them all.

## 8. No open items, state `nodata`

- The bar is hidden. Today's empty sentence stays.

## 9. Filters as chips (hide: "filters as chips"), state `chips`, focus `#fbChips`

- Each value is a toggle chip, one row per filter.
- Gain: one press, and every value is in view. Loss: on a phone the chips take about 300 px before the first card.

## Builder must know

- Filters and order live in page state for the visit only, and in no store. The owner's ruling names no persistence.
- The filter does not apply to parked lines, which carry no `owner`, `lane` or `repo`. It does not apply to the Arbiter rulings section either. It does apply to the Answered section, by the same test.
- The "Asked by" values are the raw `owner` strings. A builder may map a session tag to a plain name only where the page already has one.
