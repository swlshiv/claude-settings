# Waiting page tier key and placing time, lucidity slice 2: design notes

Mockup: `docs/design/page-rank-key.html`. Screen: `skills/waiting-page/page.html` at 943055b329: `TIER_KEY`, `tierKey`, `repoFirst` and `renderList`. Decision: `lucidity-design`, design point 4. This work absorbs the roadmap step that says the key names triage's order only when the tier holds a ranked item (folded into `lucidity-design`).
Deep links: `#s=arrived|current|currentline|never|rail|today`, `&w=all|390|800|1280`, `&t=light|dark`, `&lab=off`, `&hide=currentline,rail`.
Sizes: 390, 800 and 1280. `layout.py devices` prints `unknown`, so these are page.html's own bands. Themes: light and dark. Tokens: page.html's `:root` block, word for word.

## 1. The key names triage's order only for a tier that holds a ranked item, all states (pick), focus `#keyArrived` (each focus below is an outer section id)

- A tier with a ranked item keeps today's `TIER_KEY` words.
- A tier with no ranked item uses one of these:
  - Blocking: "Most stopped work first, then newest."
  - Upcoming: "Nearest deadline first, then newest."
  - Whenever: "Decisions first, then newest."
- `repoFirst` still heads either form ("This repo first.").
- Gain: the key never claims an order that does not exist (ux-statements-are-true). Loss: three more strings.

## 2. Arrivals since placing, one line above the tiers, state `arrived` (pick), focus `#keyArrived`

- One line for the whole page, never one per tier. It reads: "3 items arrived after the page writer placed this list at 13:40. Their place is not yet weighed against the rest:", then a link to each item, which jumps to its card.
- What counts: each open item whose `added` is after `meta/page.placed`, ranked or not. An item ranked by its own write was still not weighed against the others. An item the line has named stays on it until reload, answered or not, so a Send moves no card. Session pick, undoable, pending the owner.
- Under a Step or Repo filter the line counts and links only the arrived items the filter shows (Q7 changed, owner 18:07 CST Dec 6; the filter bar is Step and Repo, not Asked by and Lane).
- Gain: the owner sees how fresh the order is, and which cards to read with care. Loss: one line at the top of the list.

## 3. Nothing arrived: no line, state `current` (pick), focus `#keyCurrent`

- When nothing arrived, the page says nothing (ux-all-is-well: a normal state is not news).

## 4. Nothing arrived: a quiet line (hide: "a quiet line"), state `currentline`, focus `#keyCurrentLine`

- "The page writer placed this list at 13:40. Nothing arrived since."
- Gain: the placing time always shows. Loss: one line that changes nothing on most visits.

## 5. Never placed, state `never`, focus `#keyNever`

- With no `meta/page.placed`, the line says the page cannot tell. It never says "0 arrived" (ux-unknown-is-not-empty).

## 6. Arrivals in the overview (hide: "in the overview"), state `rail`, focus `#keyRail`

- The same words, in the overview under the sent count.
- Gain: the list column stays as it is today. Loss: on a wide screen the line sits away from the cards it names.

## Builder must know

- `tierKey(k, plan)` needs to know whether the tier holds an item with a finite `rank`. It can read `K(x).rank` over the tier's items.
- The line reads `state.meta.placed` (an ISO time) and each item's `added`. An item with no valid `added` does not count as arrived.
- Link targets are `item-<id>`. Use `jump`, as the rail chips do.
