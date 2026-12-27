# Status tab, open pull requests by session: design notes

Mockup: `status-pulls-grouped.html`. Screen: the waiting page's Status tab, the Live work box, its "Open pull requests" list.
Ruling drawn: page card 964, option c (owner, 2026-11-18 11:04 CST), "Every open pull request, grouped by owner".
This is a change to a live list. Today's code is the default: `skills/waiting-page/page.html`, `prActs` and `liveWork`, read at 8a98e627d1.
Departs from: the flat list. It adds groups. Every row fact, unknown word, tag and token stays.

Deep links: `#s=normal|unread|lanes|empty|today`, `&nos=rise|last`, `&w=all|390|800|1280`, `&t=both|light|dark`, `&lab=off`, `&hide=acts,openall`.
Sizes: phone 390, mid 800 and wide 1280, light and dark, as in `waiting-page-notes.md`. The device list reads unknown for this repo.

Data: a frozen copy of the real list, 79 pull requests, with 76 ledger rows. 36 sessions own 58 of them, and 21 name no session.
The copy holds no check results and no
live lanes, so no row shows "checks" or "no live lane". The built page still shows both, as today.

Measured on the phone, Live work box, fallback fonts: today's flat list is 9,386 px tall, and the grouped list is 3,530 px.

## Items

1. **One heading per session, folded.** Each group is a disclosure. A folded heading is one or two short lines: the name, the count,
   and a muted line with its next acts and longest wait. A group of one also shows its pull request number.
   Gain: 37 groups read as one list, and a folded group still says what happens next and how long it has waited.
   Loss: a pull request's title and branch are one press away. Hide control: `hide=acts` drops the muted line.
   Pick: as drawn.

2. **Marked groups come first, open.** A pull request is marked when it is red, or when its act's owner role is `owner`. A marked group
   opens to its marked rows only. "Show the other N" shows the rest, in the words Recently landed uses.
   Gain: the rows that need him are on the first screens, and nothing else is.
   Loss: a marked group shows part of itself, so its count is larger than the rows in view. The button says by how much.
   Pick: as drawn.

3. **The other groups keep the feed's order.** A group stands where its first pull request in the feed stands. The build sorts
   pulls by number (`live_work`), so on the built page the group with the oldest pull is on top. The drawn copy is newest first.
   Rows in a group: red, then waits on him, then the rest, each newest first.
   Gain: the order holds still, and it also works when every act is unknown.
   Loss: the longest wait is near the bottom. Its age shows on the folded line.
   Pick: as drawn.

4. **The group with no session.** It is named "No session named" and has no link. In the real data it holds one of the two red pull
   requests and all three that wait on him, so "marked first" and "no session last" disagree. Focus id: `pick-nosession`.
   - *Rises when it holds a marked pull:* it comes after the marked sessions and before every other group. With nothing marked, it is last.
     Gain: what waits on him is on the first screens. Loss: the group is not always in one place.
   - *Always last, with a jump line:* a line under the list head says what the last group holds. A press opens it and goes there.
     Gain: one fixed place. Loss: what waits on him is at the end of 37 groups, and costs a press.
   Pick: Rises when it holds a marked pull.

5. **Names.** The session's title, in bold, less its status code and repo mark. A session with no title read is named by the
   branch of the group's first row shown, without a leading `lane/`. Then "Cloud session" or "Local session" with the last four
   characters of its id, in a quiet style. With neither title nor branch, the quiet part stands alone. Titles may be public
   (owner, 2026-12-24 15:20 CST: "names/etc are totally okay"). The mockup's frozen copy holds no titles, so it shows branches.
   Gain: he knows a session by its title, and nothing is guessed.
   Loss: a branch name stands for one pull of the group, not the whole session, and it changes when another pull turns red.
   Pick: one heading per owning session, by title (page card 964, option c).

6. **Session link.** A cloud group has a 44 px link at the right edge to its page on claude.ai. It is outside the heading's press area,
   so a press on the name always folds. In the source it follows the group, so Tab reaches the heading first. A local session has no page, so it has no link.
   Gain: no wrong press on a phone. Loss: one new glyph. Pick: as drawn.

7. **"You" for the owner role `owner`.** Today's row reads "owner owner", and the head reads "owner 3". The new row reads "owner you", the
   head reads "you 3", and the group's tag reads "3 wait on you". The row gets an edge in the accent colour, as a red row has a red one.
   Gain: he finds his own rows by shape and by word. Loss: the head uses a word that the ledger does not.
   Departs from: `prActs`, which prints the role as it is. Pick: as drawn.

8. **Open all groups.** One control beside the list head opens every group and every row. It then reads "Fold all groups".
   Gain: he can read the whole list in one press. Loss: one more control. Hide control: `hide=openall`. Pick: keep it.

9. **Every act unknown** (`s=unread`). The reason shows once under the head, in today's words. Each heading has the dashed ring in place of
   its acts, no group is marked, and every group is folded. Nothing reads as fine or as zero. Pick: as drawn.

10. **Lanes not read** (`s=lanes`) and **no open pull requests** (`s=empty`) keep today's words. The empty list has no groups and no
    control. A pull list that was not read keeps today's one line, and is not drawn here.

11. **Sessions not read.** No pull row has a `session` key: one group headed "Sessions not read", with the unknown ring in its
    heading. It is open with every row shown, and has no "Show the other". It is not "No session named", which says a session
    was looked for. This state is not drawn.

## For the builder

- Each pull may hold `session`. `live_file.py` writes it. `live_work` (`skills/roadmap/build.py`) adds `sessionTitle` from the
  live file's `sessions` row of that id, and `status_build` copies both to the hosted page.
- Match a whole id: `session_`, a digit, then at least 19 letters or digits, or `local_` and a UUID. A looser match reads
  the word `session_queue` in one body as a session.
- `renderWip` keeps Live work and each group's open state over a rebuild, by session id.
- "Open all groups" reads "Fold all groups" only when every group is open and no row is hidden.
- A press on "Show fewer" keeps that button on the screen. No other press scrolls.
- `skills/roadmap/page/index.html` holds the same list code, so it changes too.
