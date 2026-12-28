# Waiting page Ask sheet: files on an ask, and where "That answers it" shows (design notes)

Mockup: `docs/design/page-ask-files.html`. Each frame runs `skills/waiting-page/page.html` (main 69362e657d) with a store in memory.
The change is in three blocks of the mockup: `#newcss` (rules), `#newjs` (functions) and `#edits` (each changed line of the page, old and new).
Deep links: `#s=empty|files|only|uploading|failed|refused|drop|list|edit|full|off|sent|run|answers`, `&w=main|every|<size>`,
`&t=light|dark|both`, `&v=today|new` (states `empty` and `answers`), `&lab=off`, `&hide=editadd,foldfiles`.
Sizes: 390x844, 320x568, 667x375 and 1280x800, and with `w=every` also 360x480, 568x320, 320x300 and 800x1000.
States `sent` and `answers` keep the width and use a taller frame. `layout.py devices` prints `unknown` for this repo.
Owner's words, from the brief: "I should be allowed to send screenshots here in this blurb (like take images/files not just text)".

## 1. The attach press starts the button row

- A paperclip, 44 px wide, at the left end of the row that holds Add to list and Send ask. The hint takes the line above, at every width.
- Gain: `.askrow` never gives way, so the press is in reach on every screen. It adds no row on a phone. On a desktop the hint no longer
  wraps to seven short lines beside the buttons, so the empty sheet is 56 px shorter (375 to 319).
- Loss: at 667x375 the empty sheet is 31 px taller (264 to 295), since the hint no longer sits beside the buttons. On a phone the two buttons have 8 px sides.
- Not drawn: in the hint's row (a narrower hint, one more line at 320), or beside "Your ask" (it scrolls away on a short screen).
- In a wide font Add to list wraps inside its box on a phone, so nothing runs off. Checked with DejaVu Sans at all eight sizes.
- Where uploads are unavailable the press is absent, and the row is today's to the pixel (state `off`). Every new rule for the row hangs on `:has(> .attach)`.

## 2. The files sit under the box, inside the part that scrolls

- A picture is a 44 px thumbnail with its cross. Any other file is its name, type and size with its cross. Each cross is 44 px.
- They are in `#askFields`, so they give way before the buttons do. After a pick the newest file scrolls into view (`showFile`).
- Loss: on a short screen the files push the typed words up out of sight until he scrolls.
- Not drawn: a press on an unsent thumbnail that opens it large.

## 3. Uploading

- A dashed edge (the page's sign for "not yet"), and a bar along the foot. The hint says it once: "Send waits for 2 files to upload."
- Send is off until they are in. Add to list stays on, and the upload goes on in the list.
- The bar moves in place. A redraw at each step would take the focus from the cross.
- If the upload call reports no progress, draw the bar full width and still. Do not invent a figure.

## 4. A failed upload holds Send. A refused file does not

- Failed: the reason on the file, with Try again and a cross. Send stays off, so no ask leaves without a file he believes is in it.
- Refused type, or over 32 MB: "Not added", with the reason. It was never part of the ask, so Send stays on. The note goes with its cross, or at the next Add or Send.
- Not drawn: Send goes without the failed file, and says so after. Loss: he learns it too late.

## 5. A paste or a drop goes to the ask it lands on

- The whole sheet takes a drop, so a near miss does not open the file in the tab. The box takes a dashed edge, and the hint says "Drop the files to attach them."
- On an ask open for edit, a paste or a drop joins that ask, not the box.

## 6. An ask in the list keeps its files (hide: "Paperclip on an ask in edit")

- At rest: the files under the words, with no crosses. With no words, the files take the words' place.
- In edit: each file gets its cross, and a paperclip follows them. Gain: a file can join a listed ask by a press. Loss: a second paperclip in view.
- Undo puts the files back with the words.

## 7. An ask with no words

- Add to list and Send ask turn on with one file. The hint says "Words are optional with a file."
- Where the page needs a name for it (a folded line, a removed row, a screen reader), it says "2 images, 1 PDF" (`askName`).

## 8. A sent ask

- Pictures show whole, 96 px high, each a link to the full file. Other files are named links with the size. Each opens a new tab.
- A picture that will not load falls back to its named link.
- A folded line is one press, and a link cannot sit inside it. So it shows small pictures and names, and the open card links them (hide: "Files on a folded line").

## 9. "That answers it" needs a reply. Owner grant: yes

- `askReplyEnd` draws it only where the thread holds an answer (`askLatest`). An ask with no answer ends at its state line, with no empty row.
  A thread with an answer and his later reply still waiting keeps the press.
- Gain: no press says "answered" on an ask nobody answered. Loss: he cannot clear an ask he no longer wants before a session answers it.
- This changes `skills/waiting-page/SKILL.md`, "The database", which says the press is on every ask, "with or without a reply", and cites him
  at 14:34 CST Dec 26, 2026. It also changes `asks-can-be-closed-notes.md`. The builder cites his newer words there.

## 10. For the builder, outside this folder

- `askState.files`, each `{ id, name, type, size, url, st }`, and the same `files` on each list row. `saveAskDraft` and `saveAskStack` keep the
  uploaded ones. Today's load drops a row with no words (`x.text.trim()`), so it must keep one with files. The mockup does not draw a reload.
- An upload cut off by a reload has no file to go on with: show it as failed, "Not uploaded: the page was reloaded", with only its cross.
- The record gains `files`, and `text` may be empty. The wake comment names the files. SKILL.md needs both, so the writer opens the files.
- Every other reader of an ask's `text` needs `askName`: the "New replies" strip, the line on an item's card (`paintAskLines`),
  the Marked read line, and the sent and undone comments. The mockup changes only the Ask area and the sheet.
- Take the type from the file name too: some browsers give `.md` and `.csv` no type.
- An iPhone picture can be HEIC, which many browsers do not draw. The fallback in item 8 covers it.
- Replies under an answer get no paperclip, and a paste there stays text.

## 11. Measured verdicts

Headless Chrome, all 14 states at 8 sizes in light and dark. Checks: Send ask, Add to list, the paperclip and Close in view, no press under 44 px,
no sideways scroll, the newest file or its presses in view, and "That answers it" shown only with a reply. All pass.
State `run` picks, adds, edits, pastes, drops, sends and undoes in the frame. Each step holds at every size.
The checks went red on real faults while this was drawn: a failed file cut at 320x300, and a wide font that ran off at 390.
Not measured: Safari, a real phone, and a real upload.
