# Pictures in questions: notes

Designer kind: blind. Designer page-mockup-crop-blind-1. Mockup: `page-mockup-crop-blind-1.html`.

I saw no current screen, spec, tokens or other mockups. Every part is new, and the mockup marks each
one with a dashed "New:" label. No "Today:" label appears, because I cannot know what exists. No
"Departs from:" line appears either: a blind designer cannot cite current behaviour.

Devices: `layout.py devices` printed `unknown` for this repo, so I drew at the brief's sizes. These
are a phone held upright, 390 wide, and a laptop, 1200 wide. The frame heights (844 and 760) are my
own choice. Themes: light and dark. A `prefers-color-scheme` read sets the default, and `t=` sets
`data-theme`.

Deep links (append to the file path): `#c=strip` or `#c=blink` shows one concept, and `#d=phone` or
`#d=laptop` shows one device. The states are `#s=first`, `viewer` (Full view), `compare`, `whole`,
`wide`, `many`, `index` (Questions), `failed` and `empty` (Nothing waiting). `#t=dark` and `#t=light`
set the theme, and `#a=0` hides the New labels. For example, `#c=blink&d=phone&s=compare&t=dark`.
Focus ids for the waiting page: `concept-strip` and `concept-blink`.

Each choice below with more than one option has a Hide control under "Choices to cull" in the
mockup. One press removes one option.

## 1. Concept: Focus strip or Blink stage

- **Focus strip.** A list of questions. Each question shows its options as a row of framed parts.
  On a phone a swipe moves along the row. On a laptop an index of questions sits beside the open
  question, and its options sit side by side.
  - Gain: the owner sees many questions and many options at once, in a list he already knows how to
    work. A text-only question fits in it with no special case.
  - Loss: on a phone, one question with pictures takes most of a screen, so a dozen questions
    means a long scroll. Side by side on a phone needs its own view.
- **Blink stage (the bold one).** One question fills the screen. Its options are takes of one
  picture on a single stage. A finger that slides along the option names flips the stage under it,
  so the eye stays on one spot and sees only what changes. A zoom ladder on the stage's edge goes
  from the part, to the area around it, to the whole picture. A Wipe control splits the stage
  between two options with a line that he drags. Questions sit in a contact sheet, a grid of their
  pictures, and not in a list. On a laptop, hovering a name flips the stage, and a held Space key
  shows "Leave as is".
  - Gain: this is the strongest way to see what differs, because nothing moves except the change.
    Zoom and compare stay in one place, and the main act stays in thumb reach.
  - Loss: he sees one question at a time. Gains and losses show for one option at a time. A
    text-only question has no stage to flip.
- Pick: **Focus strip** as the page, with **Blink stage** as its Full view. The list keeps the busy
  day scannable. The stage is the better place to judge one question once he opens it. The
  mockup does not draw this mix: the strip's Full view (`#c=strip&s=viewer`) is a simpler viewer.
  To see the mix, open the Blink stage states.
- Owner grant: yes. Either concept changes how the page lays out a question.

## 2. Show the part the question decides, framed in place

- What: each option shows a crop of its picture around the element that carries the choice (its
  focus), not the whole picture scaled down. Crop marks show the focus. "Whole picture" sits one
  press away and keeps the focus marked on the whole picture.
- Gain: he sees the one row, chip or dialog being decided at a size he can read, with no scroll
  inside a picture to find it.
- Loss: he sees less context by default. The page needs each option's focus box, not only its id.
- Pick: yes.
- Owner grant: yes. The data on each option grows: the box of the focus element, measured from
  the render at the size of the shot, in picture pixels. This is builder work (report item).

## 3. One frame shared by all options of a question

- What: the crop window is the union of the options' focus boxes, so every option of a question is
  cropped to the same region at the same scale. Flipping or swiping between options keeps every
  unchanged pixel still.
- Gain: the difference between options is the only thing that moves, as in a blink comparison.
- Loss: this needs the pictures of one question at one size. When sizes differ, each option falls
  back to its own crop, and the page must say so beside the question.
- Pick: yes.

## 4. The layout follows the shape of the part (laptop)

- What: a tall or narrow part puts the options side by side in columns. A wide part, such as a
  table row or a reply box across two screens, stacks the options in rows, with the gain and the
  loss beside each one. A column is never narrower than the width at which its part stays readable.
- Gain: each part gets the space its shape needs, so wide parts stay legible.
- Loss: the layout differs from question to question.
- Pick: yes.

## 5. A wide picture on a phone

- **Keep reading size and slide sideways.** The crop keeps picture text at a readable size and
  opens on the focus element's left edge. A fade on the right edge shows that more is there, and a
  sideways drag reveals it.
  - Gain: the part being decided is readable at once.
  - Loss: the full width of the part needs a drag.
- **Shrink to fit.** The whole width of the part fits the tile.
  - Gain: the full width shows in one view.
  - Loss: on a wide dashboard the text gets too small to read, which is the squint the brief rules
    out.
- Pick: keep reading size and slide sideways.

## 6. Focus mark

- **Crop marks**, in the corners, in one accent colour that means only "the part that matters".
  - Gain: no mark covers the content, and the mark reads as a proofing tool, not as part of the
    design under review.
  - Loss: thin, so it is less visible on a busy picture.
- **Outline**, a solid ring around the focus.
  - Gain: easier to see.
  - Loss: it can pass for a focus ring or a border inside the design.
- Pick: crop marks.

## 7. Picture theme

- **Follow the page theme.** When a mockup ships a dark state, the page loads that state for a
  viewer in dark mode, by the mockup's own `t=dark` link.
  - Gain: no white glare in a dark page. He judges the theme he is using.
  - Loss: he does not see the light picture unless he switches theme.
- **As drawn.** He always sees the shot as captured.
  - Gain: one shot per option, so there is nothing to sync.
  - Loss: a bright block glares in a dark page.
- Pick: follow the page theme, where the mockup has a dark state, and as drawn where it has none.

## 8. One Pick button per question, which names the option

- What: one button under the options reads "Pick <option name>". On a phone it follows the option
  in view. On a laptop it follows the selected tile.
- Gain: the button says exactly what he picks, so a swipe cannot lead to a wrong pick by surprise.
  The answer shows at the press.
- Loss: the text of the button changes as he swipes.
- Pick: yes.

## 9. View mode per question, not per option

- What: "The part" and "Whole picture" switch every option of the question at once.
- Gain: a flip keeps the same view, so options stay comparable.
- Loss: he cannot see one option whole beside another option's part.
- Pick: yes.

## 10. Gain and loss as + and −

- What: each option shows its gain after a + and its loss after a −. The words "Gain" and "Loss"
  are for screen readers only.
- Gain: the words do not repeat on every option (house rule ux-label-once, one label per screen).
- Loss: a new reader must learn the two signs.
- Pick: yes.

## 11. An option with no picture, and a picture that fails

- What: an option with no picture keeps its slot, at the height of its siblings, with the sentence
  "No picture: this option changes no screen." A picture that is loading or failed keeps the size it
  will take. A failed picture says so and offers "Try again".
- Gain: no slot jumps. A failure never reads as "no picture".
- Loss: none seen.
- Pick: yes.

## 12. Side by side

- What: on a laptop, every option opens in a column at one zoom. Rows replace the columns for a wide
  part. On a phone, two halves of the screen each show one option, and a menu above each half picks
  its option. The Pick button names the chosen half.
- Gain: he compares any two options in place, at the same scale, with no files open.
- Loss: on a phone, two at a time.
- Pick: yes.

## 13. Many options and many questions

- What: the name chips wrap. The blink rail wraps to a second row, and a slide still flips across
  both rows. The laptop index and the contact sheet show each question with small parts of its
  options, and a text-only question says so in words.
- Gain: eight options stay in reach with no hidden overflow. A dozen questions stay findable by
  their pictures.
- Loss: small parts of wide pictures in the index are recognisable shapes, not readable text.
- Pick: yes.

## 14. Keyboard on a laptop

- What: in the strip, the up and down keys change question, the left and right keys change option,
  and Enter picks. In the stage, up and down flip options, and a held Space shows "Leave as is".
- Gain: he answers a day of questions without the mouse.
- Loss: one line of hint text on screen.
- Pick: yes.

## 15. Nothing waiting

- What: "Nothing waits on you." and one control, "See answered questions".
- Gain: the empty state is clearly not a load failure, and it leads on.
- Loss: none seen.
- Pick: yes.

## Checks run

- `shoot` renders, read after the last layout change: every state in light, on both frames. In dark:
  First screen, Full view, Whole picture, Many options, Picture failed and Nothing waiting. Compare,
  Wide picture and Questions were seen in light only. The page itself has no sideways scroll at
  375 wide, because the device frames scale to fit.
- `label_once.py`: the only hits are text inside the sample pictures (data) and the screen-reader
  words Gain and Loss. Each device frame repeats the labels of the other frame, as expected.
- Impeccable detector: clean after the fix (it flagged the striped failed-picture fill, now a plain
  dashed edge).
