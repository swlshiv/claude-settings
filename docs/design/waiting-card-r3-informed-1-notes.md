# waiting-card-r3-informed-1: notes

Designer kind: informed. Base: the merged card, `docs/design/waiting-card-final.html` at commit 7553e9e2e3 (version 8), and its tokens.

The idea: the card reads top to bottom like the comments board (page.html `.askc .thread`): the question, its background and facts, the talk with triage, then one answer zone at the bottom. A "Your turn" or "Triage's turn" mark ends the talk, so the owner sees who holds the ball.

Deep links (add `&t=dark` or `&t=light`; add `&place=below` for the other talk place):
`#s=open`, `#s=reply` (reply typed, no pick), `#s=picked` (C picked), `#s=none` (None of these, no note), `#s=park`, `#s=asked` (reply sent), `#s=whole` (whole talk shown).
Sizes: 1456 px and 390 px, light and dark (brief sizes; `layout.py devices` printed "unknown").

1. Order: head, background and facts, talk, answer zone. Gain: the talk is the context for the pick, and the latest triage message ("Pick an option below") sits right above the choices. On a phone the choices, the reply box and Send sit in thumb reach. Loss: a long talk pushes the choices down; the fold (item 6) caps it at two messages. Departs from: waiting-card-final `rowBlock` (talk under None of these and Park). The other order stays one press away: the "Talk place" control, or `&place=below`. Pick: above.
2. One answer zone: the choices, then "Or None of these / Park" on one small line, then the one reply box, then the ready line, all in one frame. Gain: every way to answer lives in one place; the ready line sits under the box it reads. Loss: None of these and Park are smaller than the choices. Pick: keep.
3. Choices as rows, not columns. Wide card: key, label with how and the recommended reason, then gain, then loss, so gains line up and losses line up. Phone: the same row stacked. Gain: about a third less height than three columns, no empty column bottoms. Loss: the label column is narrower than a full column. Departs from: waiting-card-final `.og.text[data-n="3"]` (three ruled columns at 42rem). Pick: rows.
4. Recommended: the star chip "Recommended" beside the label, and the reason as one gold line under the how line. Nothing is preselected; the key circle fills only on a pick. Gain: mark and reason visible with no click, and not mistaken for a pick. Loss: none. Pick: keep.
5. Whose turn (owner: "the ball is in AI's court"). The last row of the talk is a pill: "Your turn" (filled) when triage spoke last, "Triage's turn" (outline, the due colour) when the owner did. Gain: one glance says whether the card waits on the owner. Loss: one more row. Pick: keep.
6. Talk: each message is a row with who and when over the text; triage's on the chip ground, the owner's on the card ground with a hairline, as on the comments board. More than 3 messages shows the last 2 and "Show N earlier". Gain: no who-lane of empty space (the round 3 complaint). Loss: none. Pick: keep.
7. A reply with no pick is a question, not an answer. The ready line reads "Ready to send as a question. The card stays open, and it is triage's turn." The Send bar chip reads "No. 912: question". After Send the message shows dashed with "Sent 4:02 PM", the turn flips to triage, and the card stays in its tier with the choices still open (`#s=asked`). Departs from: skills/waiting-page/SKILL.md "The database", `answers/<id>`: "A note typed with no option picked is the same answer: `choice: "none"` plus the note." Owner grant: yes.
8. Head: line 1 number and question; line 2 the stake in the tier colour, New reply, and "asked 1 day ago". Gain: two lines on both devices; the age no longer floats at the far right. Loss: none. Pick: keep.
9. Background and facts: the first paragraph, with "3 more paragraphs" at the end of it, then the four facts in a ruled two-by-two grid on a wide card (one column on a phone). Gain: facts always visible in two lines, not behind Details. Loss: four short lines more on a phone. Departs from: waiting-card-final `rowBlock` (facts hidden until Details). Pick: keep.
10. Fact label "Changes" for what the answer changes. Departs from: waiting-card-final `fact("dep", "Departs from", ...)`. Gain: plain word for the reader. Loss: the label no longer matches the `Departs from:` context line the writer checks. Owner grant: yes.
11. New reply uses the page's one "new" mark (page.html `.newmark`, green outline), not the filled accent pill of waiting-card-final. Pick: keep.
12. Before and after: 912 is first in its tier, so the tier band is what sits before it; 921 sits after it, cut by a fade. Each unlinked card keeps its own edge and bar, 8 px apart.
13. Kept from today's page: the sticky Send bar with one Send for every ready answer, Undo after Send, the tier bar and shapes, None of these needing a note, Park, keys by position (SKILL "option-letter-keys").

## Self-review (impeccable audit, then critique; no impeccable script run, per the brief)

Fixed:
- Audit: the disabled Send gave no reason on focus or hover. It now says "Pick an option or write a reply first." beside it and on the button (`aria-describedby`, `title`).
- Audit: the "Your turn" pill was a background only, which forced-colours mode removes. It now has a border.
- Critique: on the Mac the "Recommended" chip wrapped under its label and the C row grew to four lines, leaving gain and loss cells half empty. The label column is wider (1.7fr), so the chip sits beside the label.
- Critique: "Waiting on" wrapped to two lines in the fact grid. Its column is wider (1.5fr).

Open (Input Needed):
- Should a reply with no pick also leave the card's tier order alone, or move it below cards the owner still owes? Drawn: it keeps its place.
- On a phone the choices start about 1050 px down. Is a closed talk ("Show 2 messages") the better default when the owner has already read them?
