# Waiting page filter and order bar, lucidity Q7 ruling 7a: design notes

Mockup: `docs/design/page-filter-bar.html`. Screen: `skills/waiting-page/page.html` at 943055b329: `renderList`, `repoPlan`, `renderRail` and `renderBar`. Decision: `lucidity-design`, the section on sorting and filtering by lane, concept and session. The Q7 ruling (14:14 CST Dec 6) picks filters on `owner`, `lane` and `repo` now, and `concept` later. No concept filter is drawn. Q7 changed (owner, 18:07 CST Dec 6, "ok works", `lucidity-design`, option a): the page draws Step and Repo selects only. Below, the Asked by and Lane selects, the Order select and the By session and By lane heads are dropped; the built page follows the corrections marked "Q7 changed".
Deep links: `#s=bar|filtered|empty|cleared|bylane|onerepo|nodata|chips`, `&w=all|390|800|1280`, `&t=light|dark`, `&lab=off`, `&hide=chips,bylane`.
Sizes: 390, 800 and 1280. `layout.py devices` prints `unknown`, so these are page.html's own bands. Themes: light and dark. Tokens: page.html's `:root` block, word for word.

## 1. One row of native selects at the top of the list column, state `bar` (pick), focus `#fbBar` (each focus is an outer section id)

- Q7 changed: the row has two selects, "Step" (the item's `home`; an item with none shows as "No step") and "Repo" (`repo`). The mockup still draws "Asked by", "Lane" and "Order".
- Each option shows its count over all open items, so a count never moves when another filter changes.
- A set filter gets a thicker accent edge and a bold value, so the cue is a shape as well as a colour.
- The row sits beside the list it changes (ux-control-beside-area).
- Gain: native selects, 44 px tall, work on a phone with no new widget. Loss: you need two taps to see a value list.

## 2. Count and Clear, states `filtered` and `empty`, focus `#fbFiltered` and `#fbEmpty`

- "Showing 4 of 11." and one "Clear filters" button.
- A filter that empties the list keeps the filters and shows one sentence and one control: "No open item matches these filters." and "Clear filters" (ux-unknown-is-not-empty).
- The overview shows only the tiers that still hold a match, with matching counts. The sent count stays whole-page.

## 3. A group is never split, state `filtered`

- A group with one matching member shows whole. The other member is drawn dashed and muted, with "Outside your filter: step <step>" (Q7 changed; the mockup says asked by).
- This follows `repoPlan`, which never splits a group. Gain: the owner answers a group in one sitting. Loss: the list shows a card the filter did not ask for.

## 4. The send bar counts hidden answers, state `filtered`

- "2 ready, 1 of them hidden by your filters." Send still sends every staged answer, as it does today.

## 5. Just cleared, state `cleared`, focus `#fbCleared`

- "Filters cleared. Showing all 11." shows where the Clear button was (ux-answer-at-press).

## 6. Order by lane or session (hide: "order by lane or session"), state `bylane`, focus `#fbByLane`

- Q7 changed: dropped. The page has no Order select and no By lane or By session head; the order stays triage's.

- Inside each tier, one head per lane, then "No lane" last. "By session" works the same way. Tiers still lead, and the writer's order holds inside each head.
- Under a lane head, a card drops its own "waits on lane" mark (ux-label-once).
- There is no "By repo" option. Page order already splits a tier by repo (`repoPlan`).
- Gain: the owner can answer everything for one lane together. Loss: one more control.

## 7. No repo filter on a one-repo page, state `onerepo`

- A filter that would change nothing is absent, not disabled (ux-control-earns-place). The same rule hides "Step" when the open items share one step (Q7 changed; the mockup says "Lane" and "Asked by").
- The rule is read as the page loads. A select once drawn stays until reload, even when a Send leaves one value, so no card moves under the owner (as the repo heads stay). Session pick, undoable, pending the owner.

## 8. No open items, state `nodata`

- The bar is hidden. Today's empty sentence stays.

## 9. Filters as chips (hide: "filters as chips"), state `chips`, focus `#fbChips`

- Each value is a toggle chip, one row per filter.
- Gain: one press, and every value is in view. Loss: on a phone the chips take about 300 px before the first card.

## Builder must know

- Filters and order live in page state for the visit only, and in no store. The owner's ruling names no persistence.
- The filter does not apply to parked lines, which carry no `owner`, `lane` or `repo`. It does not apply to the Arbiter rulings section either. It does apply to the Answered section, by the same test.
- Q7 changed: the "Step" values are the raw `home` strings. A no-value choice ("No step", this repo) is a filter of its own: it narrows the list and keeps its choice, and only "All" turns the filter off.
