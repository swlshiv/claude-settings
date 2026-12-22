# Undo after "Message added" replaces words typed since the send

- **What.** Undo on a sent "Message added" puts the sent text back into the add box. That replaces any words typed after the send. The loss is silent. Main has this too. Harm: the owner loses words he typed and sees no warning.
- **Where.** `skills/waiting-page/page.html`, `undoSend`: the line `if (w.added) state.add[w.it.id] = w.added;` (line 4119 at origin/main 6d5e45435ce; line 4243 at 5e4351723ec).
- **Decision.** `page-ask-sheet-bar` (the waiting page's Ask sheet and send bar, which added the Undo inside the Ask box). It names the Undo, not this overwrite.
- **Retire.** A case in `skills/waiting-page/tests/page.test.mjs` that sends a message, types more words in the add box, then Undoes. It expects the typed words to stay in the box. Red on the current code first.
