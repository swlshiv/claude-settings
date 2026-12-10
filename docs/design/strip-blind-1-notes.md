# Question strip, blind designer 1: notes

Designer kind: blind. Designer: strip-blind-1. Mockup: `strip-blind-1.html`, beside this file.
I saw no current screen, spec, token file or other mockup. So no item can cite today's behaviour by
file and symbol: each "Departs from" is unknown (blind). Every figure on the mockup is sample data.

Devices: `layout.py devices` reads `unknown` for this repo, and the house device list has no
written sizes. The mockup draws the brief's sizes: phone 390 px, desktop 1020 px and 1440 px.

## Deep links

Add the hash to the file's address. Keys: `c` concept, `s` state, `t` theme, `v` frames, `w`
desktop width, `f` filter (Tally list), `q` the question shown as pressed, `hide` hidden concepts.

- Tally list: `#c=list`. Focus id: `concept-tally-list`.
- Court: `#c=court`. Focus id: `concept-court`.
- One concept at full window width, for a real phone or a wide window: add `&v=live`.
- Dark: `&t=dark`. Light: `&t=light`. With no `t`, the system setting picks.
- States: `&s=loading`, `&s=error`, `&s=empty`, `&s=unknown` (two turns not known), `&s=clear`
  (nothing waits on him), `&s=filtered` (Tally list: a kept filter matches none).
- Filters (Tally list): `&f=yours`, `&f=blocking`, `&f=helpers`, `&f=answered`, `&f=bundles`.
- Pressed question: `&q=1092`.

## Choices

1. **Two concepts.** Tally list puts a counted sentence over a list split by tier. Court splits the
   set by whose turn it is, with a net between the two sides.
   Gain: the owner compares a familiar structure with one no question inbox uses.
   Loss: two designs to judge.
   Pick: Court. It answers "whose turn" by place, before he reads a word.
   Owner grant: yes (picks the structure of the screen).
   Hide control: "Hide Tally list" or "Hide Court" in the mockup bar.

2. **Tally list: the tally is one sentence.** "13 wait on you, 4 of them block work. 9 wait on a
   helper, 8 answered. 3 bundles." Each count is a filter button, and its shape is the legend.
   On a phone the sentence sits in a bar at the bottom, in reach of the thumb. On desktop it sits
   under the title.
   Gain: the glance question gets a plain answer; one press filters; the legend shows once.
   Loss: a sentence is slower to scan than a row of figures when the counts grow.
   Pick: keep, for Tally list.

3. **Tally list: tiers are columns on desktop, sections on a phone.** Inside a tier, his rows come
   first, then a helper's turn, then answered.
   Gain: all 30 fit in one desktop screen.
   Loss: on a phone the list runs about 1830 px, a little over two screens of 844 px. The sentence
   gives the counts at once, but the set itself does not fit. Court is no shorter (about 1960 px);
   its phone gain is that the score stays on screen and the page opens on his side.
   Pick: keep.

4. **Court: the side shows whose turn it is.** His side holds every question with a part on his
   turn. The helpers' side holds a helper's turn and answered. The net holds the score: "13 your
   turn", "17 with helpers", the bundle count and "Sent 8 of 30". The score buttons go to each side.
   Gain: "whose turn" is the page's layout, not a label; his count is never off screen.
   Loss: a new structure to learn; answered and a helper's turn share one side.
   Pick: keep.

5. **Court: phone and desktop take different shapes.** On a phone the court is a table seen from
   his end: the helpers' side on top, the net across the middle and sticky, his side at the bottom
   with Blocking nearest the thumb. The page opens scrolled to his end. On desktop the net runs down
   the middle, his side on the left.
   Gain: on a phone his work and the score are the first screen, in thumb reach.
   Loss: the order on his side reads bottom up on a phone and top down on desktop. Opening at the
   bottom is unusual outside chat.
   Pick: keep.
   Owner grant: yes (a page that opens scrolled to the bottom).

6. **Turn shows by shape and fill, and its word shows once.** His turn: a filled dot, or a filled
   token. A helper's turn: a ring, or an outlined token. Answered: a check and a dashed outline.
   Turn not known: a dashed ring in its own colour.
   Gain: meets ux-label-once (a label once per screen); it scans without reading.
   Loss: a first look needs the legend, which is the tally (Tally list) or the net (Court).
   Pick: keep.

7. **Tier shows by place and by an edge mark.** Blocking: a solid red edge. Upcoming: a solid grey
   edge. Whenever: a dotted grey edge. In Court the tier word shows only on his side; the helpers'
   side shows the same marks and no word.
   Gain: one word per tier on the screen; the marks still work with forced colours.
   Loss: on desktop the two sides do not line up by tier, so reading a mark on the helpers' side
   needs recall. Lining the sides up as rows would fix it, at the cost of empty space.
   Pick: keep; the critique flags it.

8. **A bundle stays one unit.** Its parts sit in one frame, with a bracket shape and the part count.
   It sorts by its most urgent part. In Court it sits on his side when any part is his turn, so a
   bundle never splits across the net. Each part keeps its own turn shape inside the frame.
   Gain: a bundle reads as one decision, and his part of it shows.
   Loss: the mockup assumes all parts of a bundle share a tier. A bundle with parts in two tiers
   would split today.
   Pick: keep. See Input Needed.

9. **"Sent 8 of 30" shows as given.** The brief names the count but not what "sent" counts. The
   mockup does not compute it from the answered count.
   Gain: no claim the data does not make.
   Loss: none in the design; the meaning is open.
   Pick: show the data's own count. See Input Needed.

10. **Nothing on him reads "Nothing waits on you."** In the `clear` state the tally sentence and
    the Court score say it in place of his count. The helpers' counts still show, since the brief
    asks to see everything that waits. The house phrase "All is well." is kept out: ux-all-is-well
    (a status summary names only what is not normal) lets it stand only alone, and questions still
    wait on helpers.
    Gain: a true sentence; his part reads as done at a glance.
    Loss: a second phrase beside the house one.
    Pick: keep.

11. **A turn not known is its own state.** In Tally list it has its own shape and count. In Court it
    sits on the net, on neither side.
    Gain: meets ux-unknown-is-not-empty (unknown never shows as empty or done).
    Pick: keep.

12. **States.** Loading shows row-sized placeholders; a failed read says so, with Try again and a closed
    "What the server said"; an empty set has one sentence and one control; a filter that matches
    none keeps the filters and offers "Show every question".
    Pick: keep.

13. **A press goes to the question.** Each row and token is a link. The mockup shows the press as a
    ring and writes `q=` in the hash. What the question page holds is outside this brief.
    Pick: keep.

14. **Colours are this designer's own.** `tokens.md` gives roles, the 4 px step, the 8 px radius
    and the system font, but no colour values. Roles: surface, surface raised, text, text muted,
    line, yours, theirs, block, unknown, focus. Each has a light and a dark value.
    Pick: keep; the repo's tokens replace them at build.

## Not done

- No "Today:" or "New:" labels. A blind designer cannot know which parts exist today.
- The two-frame view draws each screen twice, so `label_once.py` counts each tier word twice there.
  Each single screen (`v=live`) passes.
