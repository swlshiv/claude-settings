# Waiting page Find box for the question list: design notes

Mockup: `docs/design/page-list-search.html`. Designer kind: informed. Screen: `skills/waiting-page/page.html` at 19d5431626: `renderRail`, `fitRail`, `filterBar`, `matchesFilter`, `passesFilter`, `renderList`, `renderBar`, and the Status tab's `matching` and `#ofq`.
Ask (owner, 19:11 CST Dec 23, 2026): "can you add some sorta searach bar here given how hard it is to look through this list".
Deep links: `#s=empty|scrolled|matches|one|number|none|filter|filternone|sentonly|cleared|listonly`, `&w=all|1280|800|844|390`, `&t=light|dark`, `&lab=off`, `&hide=listonly`.
Sizes: 390x844, 844x390, 800x1000 and 1280x800. The brief gives 844x390; the other heights are this mockup's. Tokens and rules are copied from page.html. The page's web font does not load from disk, so the system font shows.
Focus ids: `#frame-1280`, `#frame-800`, `#frame-844`, `#frame-390`.

No item needs an owner grant. Each pick below is the designer's.

## 1. Where the box sits, state `empty`

- Pick: in the overview card at every size, under the progress and above the tiers. It is one element with one parent, so no resize or turn of the phone moves it.
- Under 961 px the card is above the filters and the cards, so the box is there too. The count sits beside it where there is room, and under it at 390.
- The look is the Status tab's: the word "Find", then the field, 44 px tall, with 16 px text. The hint is "Number or words".
- The box is absent on a page with fewer than 8 questions. At 1280x800 the left list shows 7 whole rows at rest. Once drawn, it stays until reload, as `stays` does for the filters.
- Gain: the box is where he pointed, and beside the rows it narrows. Loss: on a phone the card grows by one row. Item 3 takes one row back.

## 2. In view while the left list scrolls, state `scrolled`

- Pick: from 961 px up, the box and its count stay at the top of the left list. The progress scrolls away and the rows pass under the box.
- Under 961 px the box scrolls away with the page.
- Gain: he can search from any depth. Loss: about 60 px of rows, or 100 px while a search is on. On a phone he goes back to the top to search again, because 844x390 has no height to spare.

## 3. What typing narrows, state `matches`

- Pick: the rows and the cards together. The words join Step and Repo in the one test (`matchesFilter`), and a question must pass all three.
- One count and one Clear, right under the box: "Showing 6 of 47, and 1 sent." and "Clear". Clear empties the words, Step and Repo. Then the line says "Cleared. Showing all 47." where the button was.
- Departs from: `filterBar` in page.html and `page-filter-bar-notes.md` items 2 and 5, which put the count and "Clear filters" in the filter bar. That bar scrolls away, and is absent on a page with one step and one repo.
- Departs from: the same bar's "Showing all 47." at rest. The line takes no room until a search or a filter is on. That pays for the box on a phone.
- The browser's own cross in the field is off, so there is one Clear.
- Gain: one rule for the page, and it works on a phone, where the rows are hidden. Loss: the cards around a match are out of sight until he clears.
- Not picked: narrow the left list only (state `listonly`, with a control that hides it). Gain: no card moves. Loss: on a phone the rows must open under the box, and he has one more press to reach a card.

## 4. What it searches, states `one` and `number`

- Pick: number, title, short name, text, option labels, his note, his sent answer, step and repo. Sent questions too.
- All the words must be there, in any order and in any of those places. Capitals and accents do not matter.
- Departs from: the Status tab's `matching`, which needs the exact phrase. Here he knows roughly what a question was about.
- "41" finds numbers that start with 41, and text with 41 in it. "#41" and "No. 41" find numbers only.
- While a search is on, the Sent part is open. After Clear it goes back to how he left it.
- Gain: rough words are enough. Loss: a short word such as "one" matches many texts.
- Parked lines and Arbiter rulings are not searched, as the filters skip them today. Loss: a parked question is not found.

## 5. How a match shows, state `matches`

- Pick: while a search is on, a row shows its whole title in place of the short name, and wraps. The words he typed are bold and underlined, never a colour alone.
- When the title does not hold them, a second line names the place and shows the words around the match: "Your note: …same one as on the receipt, please."
- Under 961 px the rows are hidden, so that line is on the card, under its title.
- Gain: he sees why each row is there. Loss: rows are taller, so fewer fit.

## 6. No match, Clear, Escape and Enter, states `none`, `filternone`, `sentonly` and `cleared`

- No match: the count says 0, and one sentence says "No question matches hamster. Clear shows every question again."
- When a filter hides the match, the sentence says so: "No question matches braille in repo sample-kiosk. Without the filter, 1 does."
- When only a sent question matches: "No open question matches. One that you sent does, below."
- Escape empties the words only, keeps Step and Repo, and leaves the cursor in the box.
- Enter goes to the question with that exact number, else to the first match. With one match, that is its card. On a phone, Enter also closes the keyboard.
- After Clear or Escape, the card he went to stays where it is in the window. If he went to none, the page goes back to where he began.
- Gain: a search never costs him his place. Loss: with several matches, Enter picks the top one. On a phone the keyboard covers the first card while he types, so he sees the count first and the card after Enter.

## 7. Ready answers that the search hides, state `matches`

- Pick: as the filters do today. The send bar says "2 ready, 1 of them hidden by your search." With a filter too: "by your search and filters". Send still sends both.
- Gain: no answer goes out unseen. Loss: a longer line on a phone.

## 8. A group stays whole, state `matches`

- Pick: as the filters do today. The mate that does not match is dashed and muted in the row and on the card, with "Outside search". The count leaves it out.
- Gain: he answers a group in one sitting. Loss: one row he did not ask for.

## Builder must know

- No inline handler and no `javascript:` link: the hosted page's policy blocks both. The mockup uses listeners only.
- The search filters what is already drawn. It makes no store read or write of its own. The words live in page state for the visit only.
- `renderRail` replaces every child once a second. Keep the box and its count outside the part that is replaced. Giving focus back by id loses the caret, and closes a phone's keyboard.
- Take the set of matches when the words, Step or Repo change, and hold it. A new question is tested when it arrives. Otherwise a card can vanish while he edits the note that matched.
- Do not narrow in the middle of a composed character (`isComposing`).
- On a wide screen, typing while deep in the page shortens it. Bring the list's top under the header, and keep the list at least one window tall while a search is on. Without both, the box jumps.
- Move the rail's 16 px top padding to its first part. A stuck box stops at the padding, so rows show above it. Set `scroll-padding-top` to the box's height, so a focused row is not under it.
- Mark words in the cards with the CSS Custom Highlight API behind a feature test, so no card's content changes. Without it, the cards show no marks.
- Tests on "Clear filters", "Filters cleared." and the count in the filter bar need new expectations.
- Checked in Chromium at 1280, 844 and 390: the box keeps its focus, caret and place through two redraws, and Enter, Escape and Clear do what item 6 says. Safari and Firefox: unchecked.
