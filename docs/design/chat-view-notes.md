# Chat view: design notes

Mockup: `docs/design/chat-view.html`. Designer kind: informed. The screen is new, so nothing is labelled "Today".
Drawn at 390 and 1280, light and dark. `lint/layout.py devices` gives no size for this repo, so both sizes come from
`docs/design/waiting-page-notes.md`. Also checked at 320 for sideways scroll: none.
Links: `#s=threads|thread|unreadable|key|refused|loading|refreshing|empty|gap|gapagain|error|stale|olderreading|olderfailed|end`,
with `&t=light|dark`. The script's "Mockup only" block holds stand-ins that the rest of the script calls. The builder replaces `NOW`, `PAGE`,
`CURSOR`, `OLDER_PAGE`, `loaded`, `none`, `params`, `threadHref`, `listHref`, `pending` and `pretend` with the real clock, fetch and hash
helpers, and deletes the Sample bar and the state switch. In the product, `#a=<address>` opens a thread.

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

Left out: a link from a reply to the message it answers. The reply data carries `re`, but the contract does not show it.

Not checked: axe (not installed here), forced colours, 200% zoom and a screen reader. Contrast was computed from the
tokens: text 5.6:1 or more, except the hovered or open Key label (about 4.98:1 in light), and edges 3.3:1 or more.
