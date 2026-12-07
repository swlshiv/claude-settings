# Page move, slice 1: the states of a Send on the phone

Mockup: `docs/design/page-move-send.html`. Screen: `skills/waiting-page/page.html` at 79d4413a (`renderBar`, `sendAll`, `openSent`, `renderSent`, `undoSend`). Its CSS (lines 10–407) is copied whole. Only `#newcss` is new. It is the same in `page-move-key.html`.
Plan: decision `page-moves-off-claude-artifacts` (the page moves off Claude artifacts), slice 1: "a send-only page with a token box, a PUT with a 409 retry".
Deep links: `#s=today|sending|retrying|sent|failed|partial|offline|nokey|refused`, `&t=both|light|dark`, `&lab=off`.
Size: iPhone 390 by 844, as a home-screen app, light and dark (see `page-move-key-notes.md`). Sample: No. 41 and No. 43 are picked. No. 44 stays open.
Designer kind: informed.

## What differs from today's page

- Sending, Retrying and Offline are new states. Today `state.sending` only turns Send off.
- The Sent panel keeps its stamp, list, Undo send (8 seconds) and Close (20 seconds). Only its status words change.
- Failed keeps today's words and Copy answers, and Send's label becomes Retry.
- No key and Key refused are new.
- Everything above the bar is drawn as today.

## 1. Sending (`sending`), focus `#barStatus`

- The status row says "Sending 2 answers…" with a busy mark. Send says "Sending…" in its own box: both labels share one grid cell, so nothing moves.
- Departs from: `renderBar`, which keeps the label and says nothing while a send runs. Gain: on a phone network a PUT can take seconds, and the owner sees that it runs. Loss: one more label.

## 2. Retrying after a 409 (`retrying`)

- A 409 means the mailbox branch moved under the write. It is re-read and written again with no press.
- Who retries depends on the host. If the phone writes with its own token (the slice list's "PUT with a 409 retry"), the page retries and can show this line. If the Worker writes (round 3), so the retry runs on the server, and the phone sees this line only if the Worker reports it. Otherwise the phone sees a longer Sending (Input Needed). The line adds: "The mailbox was busy, so the page is trying again." It uses no failure colour and needs no press.
- No try count is drawn. The plan says the retry count is unmeasured and set in slice 2. When the retries run out, the state becomes Failed.

## 3. Sent, with Undo (`sent`)

- Today's panel (`openSent`, `renderSent`): stamp, "2 answers sent.", the blocking sentence, the No. list, "Undo send (6)", Close.
- Changed: today shows "Telling Claude…", then "A wake was sent." (`TOLD`, from `notifyClaude`, a comment). The move retires the comment. The page knows only that the mail file was written, so the words are "They are in the mailbox." (ux-statements-are-true). It does not claim a session woke.
- The Read and Filed chips (`dstate`) come from receipts, which the plan reads in slice 2. In slice 1 a chip shows the number only, as today before a receipt lands.
- Undo is now a delete of the open mail. If a session took the mail within the 8 seconds, the delete finds nothing. Today's words then apply: "Too late to undo No. 41." (`undoSend`). Not drawn: Undo's own states are today's.

## 4. Failed (`failed`) and failed in part (`partial`)

- Kept from `sendAll`: "Not saved (502)", the code inline, the "from No. 43" form, Copy answers (`copyOffer`), and the Sent panel for what was saved.
- Changed: the words say the answers are kept, and Send's label becomes "Retry 2 answers" in the same box.
- Dropped option: a second Retry button beside Send. It would do what Send does (ux-control-earns-place).
- Gain: the way on is the button the owner already pressed. Loss: Send has three labels now.

## 5. Offline (`offline`)

- "No connection. Your 2 answers are kept here. Send turns on when the phone is back online." Send is off and says why in words, since a touch screen has no hover. The `online` event turns it on.
- Departs from: today, which has no offline state: the write just fails.
- No queue is drawn. A queued answer could land after the owner's view changed, and iOS stops a page that is not on screen.

## 6. No key (`nokey`) and Key refused at Send (`refused`)

- No key: the calm line and Add key, as in `page-move-key.html` state `missing`.
- Refused (401 at the PUT): the key panel opens at the press with the field empty: "The server refused this phone's key (401). Your 2 answers are kept. Paste the key again." The status row says "Send turns on once a key is saved."
- Neither uses the Blocking red.

## 7. Layout rule added

- A status row that carries a sentence, not counts, takes its own row on a phone (`.bar .brow.note > .st`). Today's rule does the same when Copy answers shows (`.bar .brow:has(> #copy:not([hidden])) > .st`).

## 8. Not drawn here, and why

- Withdraw, parked lines and filters are today's or the lucidity lane's.
- The Ask box and replies: the plan has not placed them in slice 1.
- The Status tab: slice 2.
- Open: where slice 1 gets its items. The plan reads items in slice 2, but slice 1 draws the list as today.
