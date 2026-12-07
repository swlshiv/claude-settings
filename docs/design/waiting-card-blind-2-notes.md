# waiting-card-blind-2: notes

Designer kind: blind. Mockup: `waiting-card-blind-2.html` (opens from disk, no network).
Every name, stream, figure and time in the mockup is sample data.

## How to open each state

Add the hash to the file's address. Keys: `c` concept, `s` state, `t` theme, `d` device,
`i` item, `v` view, `r` the moment right after Send, `hide` hidden concepts.

| State | Hash |
|---|---|
| Focus deck, normal day (10 open) | `#c=deck` |
| Focus deck, busy day (30 open) | `#c=deck&s=busy` |
| Picture per option | `#c=deck&i=emptysearch` |
| Earlier note and reply | `#c=deck&i=theme` |
| Chore with a command | `#c=deck&i=stagingkey` |
| Right after Send | `#c=deck&r=export` |
| Answered list | `#c=deck&v=answered` |
| Change an answer | `#c=deck&v=answered&i=beta` |
| Weight map, normal day | `#c=map` |
| Weight map, busy day | `#c=map&s=busy` |
| Weight map, item open | `#c=map&i=uploads` |
| Weight map, right after Send (gap left) | `#c=map&r=export` |
| Nothing open | `#c=map&s=empty` |
| Loading | `#c=deck&s=loading` |
| Failed read | `#c=deck&s=error` |
| Dark, phone | add `&t=dark`, `&d=phone` to any row |
| One concept hidden | `#c=map&hide=deck` |

Sizes: Mac desktop, drawn fluid (the brief gives no width; reviewed at 1280 px). Phone at 390 px
wide (the brief gives no height; reviewed at 844 px). Themes: light and dark, default from the
device. The repo's device list reads "unknown", so the brief's two devices govern.

## Design choices

1. **Two concepts, each with its own structure.**
   - Focus deck: one item fills the page. A weight bar on top shows every open item, with each
     segment's width set by how much waits on it. You move with J and K or by pressing a segment.
     The first screen is the most pressing item, open and ready to answer.
   - Weight map (the bold one): every open item at once, as a treemap. A block's area is how much
     waits on it. The first screen is the whole map: the biggest block, top left, is the one to
     take first. Pressing a block opens it in a side panel, or in a full sheet on a phone.
   - Gain: the deck is the fastest path to answer and move on. The map shows the whole day at a
     glance and makes priority something you see, not something you read.
   - Loss: the deck hides the shape of the day behind a thin bar. The map spends space on items
     you are not answering, and small items get small targets.
   - Pick: Focus deck as the daily screen. Keep the map as a second view if the owner wants the
     day at a glance. Each concept has a × in the mockup bar that hides it.
2. **Ranking by weight.** Weight is 20 + 8 per stopped piece for an item that blocks work; 30
   when due within a day, 18 within three days, 10 later; 4 for an item that can wait. Ties go
   to the nearer date. Both concepts use the same order.
   - Gain: what matters most comes first. The rule is short enough to explain on the page.
   - Loss: the numbers are a guess. A due-today chore outranks a one-piece block.
   - Pick: this formula, tuned after a week of use. Owner grant: yes.
3. **A reason line on every item.** For example "Stops 6 pieces of work in Reports.", plus "1 of 10".
   - Gain: the person sees why the item is first, so the rank is trusted.
   - Loss: one more line above the title.
   - Pick: keep.
4. **The recommended option is chosen by default.** One press of Send, or Enter, sends it.
   - Gain: most answers take one key.
   - Loss: a tired person may rubber-stamp it.
   - Pick: default to the recommended option. The other options sit beside it at equal size.
     The "Recommended" mark sits at the foot of its card, with its reason, so the option names
     line up across the cards. Owner grant: yes.
5. **Options as columns, with gain and loss on aligned rows.** On a wide screen, each option's
   +gain and −loss line up across the columns, so the eye compares by reading across. On a phone
   they stack.
   - Gain: you compare without reading each option in full.
   - Loss: four options with pictures get narrow.
   - Pick: keep. Above 40rem the item shows columns; below it, rows.
6. **One fixed reading order.** Reason, then title, problem sentence, "Rests on" facts, "If you
   answer" and "Stopped until then", the earlier note and reply, options, note, then More
   background (closed).
   - Gain: the person learns where each part lives, and reads only the top half most days.
   - Loss: a long background stays one press away.
   - Pick: keep.
7. **Urgency words show once, in the key.** "Blocks work", "Due" and "Can wait" appear only in
   the key at the top. Everywhere else, urgency is shape and colour: a filled square, a
   quarter-filled ring and an empty ring. The shape works without colour.
   - Gain: no word repeats down the page, so the page reads as calm.
   - Loss: a new user reads the key once.
   - Pick: keep. The label-once check passes on the rendered pages.
8. **The answer shows at Send.** After Send, the bar under the options turns into "Sent: <answer>",
   with Undo and a "Next: <title>" button that takes focus. Enter moves on.
   - Gain: the person sees it landed, can undo, and sees what comes next, all where they pressed.
   - Loss: one more key per item than an auto-advance.
   - Other option: move on by itself after 1.5 s. It is faster, but Undo slips away.
   - Pick: the one-key Next.
9. **What leaves the list, and when.** In the deck, a sent item stays as an empty dashed segment
   until Next. Then it leaves, and the next item takes its slot. In the map, a sent block becomes
   an empty dashed gap, with a check and its title struck through. Nothing else moves until the person presses "Close gaps".
   - Gain: no block jumps while you work.
   - Loss: on a busy day the map holds gaps, and the gaps take space.
   - Pick: keep both.
10. **"None of these" needs a note.** Send stays pressable but marked off, and it says why:
    "Write a note first. It tells the stream what you want instead." A press moves focus to the
    note.
    - Gain: the stream never gets a bare "no".
    - Loss: one more step for a plain "no".
    - Pick: keep.
11. **Note drafts survive leaving.** Each item's note is kept in the browser until it is sent.
    - Gain: a half-written note is not lost.
    - Loss: the draft is per browser, so it does not follow the person to the phone.
    - Pick: keep for now. A server-side draft is better if the backend can hold one.
12. **A chore's command shows in the open.** The command sits in a box with a Copy button, and
    "Copied" shows beside the button.
    - Gain: the command is the task, so hiding it adds a press.
    - Loss: this breaks the house guidance that machine text sits behind a disclosure.
    - Pick: show it. The guidance is advice, not a house rule.
13. **Busy day (30 open).**
    - Deck: the weight bar keeps every item, and small items become thin segments.
    - Map: items under 3% of the area (6% on a phone) fold into one "N smaller items" block. That
      block is never bigger than the smallest shown block, so its size does not overstate it. It
      opens a list.
    - Gain: the big items stay readable.
    - Loss: up to 25 items sit behind one press on a phone.
    - Pick: keep.
14. **Answered list.** Newest first. Each row shows the mark, title, the answer sent and the time.
    The whole row opens the item to change the answer. The item says "You answered X at 10:03. A
    new answer replaces it, and the stream is told."
    - Gain: one press changes an answer, and no button text repeats on every row.
    - Loss: a row does not look like a button until hover or focus.
    - Pick: keep.
15. **Phone.**
    - A bottom tab bar holds Open and Answered.
    - The Send bar sits just above it, in thumb reach.
    - In the map, an item opens as a full sheet with Close at the top.
    - The mockup controls fold into "Mockup controls".
    - Pick: keep.
16. **Keys on desktop.** 1 to 4 pick an option, 0 picks "None of these", Enter sends or moves on,
    J and K move in the deck, Esc closes the map panel, and Cmd+Enter sends from the note.
    - Gain: the whole loop works without the pointer.
    - Loss: the keys need learning; a one-line hint sits in the Send bar.
    - Pick: keep.
17. **States.**
    - Loading keeps the shape of the page.
    - A failed read says the list may not be empty. It offers Try again, with "What the server
      said" closed.
    - Nothing open is one sentence and one control.
    - The key shows only when items are listed.
    - Pick: keep.
18. **Colour.** I chose these values; `tokens.md` gives roles but no values:
    - Blocks work: crimson. Due: amber. Can wait: grey-green.
    - Send and the recommended option: cobalt.
    - Each colour has a role name, with a light and a dark set.
    - Space is on the 4 px step, and the radius is 8 px.
    - Pick: keep, open to a repo palette.

19. **Back and Skip in the deck.** Two buttons, each at least 44 px, sit at the top of the item,
    beside "1 of 10". Back is absent on the first item and Skip is absent on the last. Skip moves
    on without answering, and the skipped item keeps its place.
    - Gain: on a phone, the weight bar is an overview. Its thin segments for low-ranked items are
      too small to tap, so the buttons are how you move.
    - Loss: one more row above the title.
    - Pick: keep.

## Not done here

- The brief's ask, "what matters most comes first, not a flat list", is met by the ranking in
  item 2 and the reason line in item 3. The page does not learn from what the person skips.
  That would be an optional extra.
- The after-Send deep link (`r=`) stays in the address, so a reload shows the same moment.
- There are no "Today:" or "New:" labels. A blind designer does not see the current screen, so
  every part is new.
