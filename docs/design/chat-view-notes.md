# Chat view: design notes

Mockup: `docs/design/chat-view.html`. Designer kind: informed. Reading mail is built (`skills/waiting-page/host/chat.html`)
and is labelled "Today". Sending is labelled "New" (items 12 to 23).
Drawn at 390 and 1280, light and dark. `lint/layout.py devices` gives no size for this repo, so both sizes come from
`docs/design/waiting-page-notes.md`. Also checked at 320 for sideways scroll: none.
Links: `#s=threads|thread|unreadable|key|refused|loading|refreshing|empty|gap|gapagain|error|stale|olderreading|olderfailed|end`,
with `&t=light|dark`.
Sending: `#s=rest|write|writelong|chatthread|reply|sendkey|sendkeyrefused|sending|sent|sentreply|failed|stopped|busy|rejected|toolong|notsent`.
`&n=0` hides the New labels. `&x=mark.lit.keys` leaves out the parts of items 20, 15 and 22. "Controls" in the Sample bar
does the same.
The script's "Mockup only" block holds stand-ins that the rest of the script calls. The builder replaces `NOW`, `PAGE`,
`CURSOR`, `OLDER_PAGE`, `loaded`, `none`, `params`, `threadHref`, `listHref`, `pending` and `pretend` with the real clock, fetch and hash
helpers, and deletes the Sample bar, the state switch and each `.newtag`. For sending it also replaces `CHAT_PAGE`, `pretendSend`,
`S.noSendKey` and the body of `arrived` with the real POST, the stored send key and the read after a send.
In the product, `#a=<address>` opens a thread.

## Reading

1. **Two panes, one thread open.** Wide: addresses on the left, the open thread on the right. Phone: the list, then the
   thread, with "All threads" and the phone's own Back to return. Gain: many addresses stay easy to scan. Loss: the
   phone needs one press to reach a message. Not picked: every thread stacked in one column, which gets very long.
2. **The address is the title.** Its whole text shows, and the repo or session part is bold. It breaks after `/`, `-`
   and `_`. Gain: a long address still reads at a glance. Loss: a very long one takes six lines in the list.
3. **Neutral slate, not a repo colour.** The tokens are the neutral values in `skills/waiting-page/page.html`, except
   `--edge`, which is this view's own. This view
   reads the mail of every repo, so no repo's colour leads it. No web font: the contract bans one.
4. **Open is a ring and taken is a tick, each with its word.** The list counts only open messages.
5. **Refresh turns into Stop while it reads** (`ux-long-run-stops`), and so does Older. On a phone, Refresh sits in a
   bottom bar. The time of the last read shows beside it. A failure takes its own line above
   Refresh, and so does the time in a thread at 26em or less.
6. **Forget key sits behind "Key", at the top.** Two presses, away from the thumb, because a mistake costs a new paste.
   After a forget, the mail leaves the screen too.
7. **A long message shows ten lines, then "Show more".** The button is there only when text is cut.
8. **An unreadable message says so in one sentence.** Its raw text is in a closed disclosure. It keeps its time and state.
9. **Older covers every address, not only the open thread.** So its line says how many messages it added, and says when
    none is in this thread.
10. **`gap`: no message on the newest page, but older pages exist.** One page of history can hold only takes. The screen
    must not say that the mailbox is empty. `gapagain` is the same after an Older press that found none.
11. **Kind names.** `answer`, `ask` and `undo` show as "Page answer", "Page ask" and "Page undo". `read` shows as
    "Dismissal", because "Read" would look like a read mark. A kind with no name shows as it is.

## Sending

12. **One send box, stuck to the bottom of the open thread.** It is the last part of the thread card, outside `#msgs`, so a
    render never touches a draft. A reply's box shows the message he answers, in a quote a few lines high that scrolls by
    itself and stays at the top of the box, so nothing moves the page under him. Gain: on a phone the box is at the thumb.
    Loss: it covers the lower part of a long thread. Not picked: a box above the newest message, which is out of the
    thumb's reach and takes him away from the message he answers.
13. **The box is closed until "Write a message".** Gain: reading, the main job, keeps the room. Loss: one more press. On a
    phone the open box takes the place of the bottom bar, and "Close" brings the bar back. The buttons stay in view when
    the box is taller than the room (checked at 390 by 480).
14. **The box names its whole target.** "Message to" the thread's address, or "Reply to" the sender. Gain: a reply inside
    another address's thread cannot be mistaken for a message to that thread. Loss: up to five lines for a long address.
15. **Reply is on each message from a session address, in every thread.** The box then quotes the message it
    answers, and that message is tinted. While its box is open, its Reply is absent. `repo/` and `chat/` threads
    have no box of their own, so the count line says to press Reply. That line is there only when a Reply is.
16. **One draft for each target.** A thread's message and each reply keep their own words and id. So Close, a refresh or a
    change of thread loses nothing, and one draft never goes to another address. The button then says "Continue".
    Pick for the build: keep drafts with their ids in `localStorage` until sent or forgotten (`ux-keep-what-was-made`).
    Gain: a retry after the phone drops the tab uses the same id, so nothing arrives twice. Loss: unsent text stays in
    this browser. The mockup keeps drafts in memory only.
17. **The box asks for the send key at the first send.** The draft stays above it. "Save key and send" does both. A
    refused key empties only the send key. If the pasted key is the stored chat key, say so with no request:
    `KEYFAULTS.chatkey`.
18. **"Forget both keys".** The Key menu says which keys this browser keeps. With only the chat key it still says "Forget
    key". It also deletes unsent messages, and says so.
19. **What each send says.** Sending: the text is locked and the button is "Stop". Sent: the box closes and the line gives
    the time. It gives the place only when the read after the send found the message. A reply's line links to the thread
    it went to. 502, a lost reply and Stop: "The send was not confirmed" or "You stopped the send", and a retry with the
    same id is safe. 503: busy, not sent. 400, 413 and 500: refused, not sent, and the text points to the
    disclosure that holds the server's words.
    Once one try is not confirmed, no later refusal says "not sent" (`d.unsure`). Changed text gets a new id, and the
    words say that it goes as a new message.
    Focus: a send from the key field moves it to the text. A send that arrives moves it to "Write a message", or to the
    thread's title, but never out of another open draft.
    Gap: 502 "the id is taken by a different file" has the same status as an unsure one, so a retry of it never ends.
    The builder can give that draft a new id when the error text says so. With 12 random hex digits it is very rare.
20. **The thread list marks a send that did not end well.** "Not sent" or "Not confirmed", because he can leave the thread
    before the answer comes.
21. **A `chat/` thread shows no Open or Taken and no open count.** No session takes that mail.
22. **Enter makes a new line. Ctrl or Command with Enter sends.** The hint shows only with a mouse on a wide screen.
23. **No choice of kind.** A message is a request, and an answer is a reply. The box has no field for an address.

For the builder: `fitMore` now finds the body through `.words`, because "Show more" and Reply share a row. `holdFocus` in
`chat.html` must know `.reply` and the box. The viewport tag gains `interactive-widget=resizes-content`, so an Android
keyboard does not cover the box. The scroll padding gains `--send-h`.

Left out: a link from a reply to the message it answers, read receipts, and undo of a send.

Not checked for sending: a real phone keyboard, above all on an iPhone, where `dvh` does not shrink for it.

Not checked: axe (not installed here), forced colours, 200% zoom and a screen reader. Contrast was computed from the
tokens: text 5.6:1 or more, except the hovered or open Key label (about 4.98:1 in light), and edges 3.3:1 or more.
