# Waiting page dated parked lines, lucidity slice 4: design notes

Mockup: `docs/design/page-parked-dated.html`. Screen: `skills/waiting-page/page.html` at 943055b329: `parkedEl`, `pkLine` and `pkToggle`. Decision: `lucidity-design`, design point 5. That point quotes the owner at 13:44 CST: "a line doesn't go stale from age it goes stale if other items kinda swallowed it".
Deep links: `#s=lines|pressfirst|tags|nudge|clean|today`, `&w=all|390|800|1280`, `&t=light|dark`, `&lab=off`, `&hide=pressfirst,tags,nudge`.
Sizes: 390, 800 and 1280. `layout.py devices` prints `unknown`, so these are page.html's own bands. Themes: light and dark. Tokens: page.html's `:root` block, word for word.

## 1. Age and signal on a second row, state `lines` (pick), focus `#pkLines` (each focus is an outer section id)

- Under the line's text, in column 1, one muted row. First the age: "Parked 12 days (since Nov 24)". Then the writer's signal, if there is one:
  - `parked-pressing`: a due triangle, "Pressing: its step, sync-step, changed on Dec 4, after you parked this."
  - `parked-swallowed`: a done tick, "Covered: other work covers this. Its step, group-plans-to-record-branch, is done."
  - `parked-undated`: "No date: parked before the page kept dates." This line shows no age.
- The page draws the signal and judges nothing. Age alone never makes a line stale, and no line says "stale". "Covered" is the plain word for the owner's "swallowed".
- The acts column stays 19rem, so the 600 px container layout holds.
- Each signal has a shape (triangle or tick) and ink words, so it never rests on colour alone.
- Gain: the owner sees which parked lines need him. Loss: one row per line.

## 2. Pressing lines first (hide: "pressing first"), state `pressfirst`, focus `#pkPressFirst`. Owner grant: yes

- The page sorts the lines: pressing, then covered, then the rest.
- Departs from: `parkedEl`, which keeps the writer's order, and the decision's "the page … judges nothing".
- Gain: what needs you is on top. Loss: the order changes between visits (ux-order-holds-still).

## 3. Signal as a short tag (hide: "short tag"), state `tags`, focus `#pkTags`

- A pill, "Pressing" or "Covered", with the reason in a title and in screen-reader text.
- Gain: shorter rows. Loss: on a phone, with no hover, the reason is hidden.

## 4. The signal marks the act it suggests (hide: "marks the act"), state `nudge`, focus `#pkNudge`. Owner grant: yes

- A covered line's Drop and a pressing line's Unpark get a solid ink edge.
- Departs from: `pkToggle`, which draws both acts alike, and the decision's "judges nothing".
- Gain: the next act is plain. Loss: the page leans on a choice that is the owner's.

## 5. No signal, state `clean`

- Each line shows its age only. The page adds no "all is well" line, because the block is not a status summary.

## Builder must know

- SKILL.md documents a parked entry as `{id, ref, note}` only. The new fields `at` (ISO time), `step` (slug) and `signal` (`parked-pressing`, `parked-swallowed` or `parked-undated`) need a line in SKILL.md (`meta/page`). They need a write path in `parked_mode` too (`skills/waiting-page/stale_pages.py`).
- The pressing sentence needs the date the step changed. Add a field such as `changed`, or drop the date from the words.
- The signal words have one home on the page. The writer's code is never shown.
- The age is "Parked N days". It sits under the "Parked by you" heading, and the strings differ. A `label_once.py` hit is unmeasured: the check read the harness page, and the screen sits in iframe srcdoc.
