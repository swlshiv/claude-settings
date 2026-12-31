# Status tab, session states: design notes

Mockup: `status-session-states.html`. Screen: the hosted waiting page's Status tab, the Work in progress card.
Designer kind: informed (the brief names no kind). Owner's words: "the statuses will actually load the live litems".

The code the mockup started from is `skills/waiting-page/page.html` at f3dcc74992: `sessionPart`, `sessionRow`, `sessionAge` and
`liveWork`. The record drawn is decision `session-state-ref`, which is on main. It is newer than the "blocked" and "state file" words
in the plan's first draft.

**The page at f3dcc74992 already drew a first version of every state in the brief.** It showed "Sessions not read". The Worker did not serve the list yet,
and that page could not read it: its `sessionRows` needs `sessions.entries`, a file tree, but the Worker returns the refs as
`pageInfo` and `nodes`. The Worker serves the list now (commit 6b120ae4f2, on main), and the page on lane/session-list-page
(PR 6235) reads it. So this mockup changed only what read wrong with the writer's real records. The control screen, Today, shows the
page at f3dcc74992 with the same records. The frame is a copy of what that page drew in a browser.

Status: the picks of items 1 to 9 are in `skills/waiting-page/page.html` on lane/session-list-page (PR 6235). Item 10 is unchanged.
Each pick's pixels are unchecked here. In the items, "today" means the page at f3dcc74992.

Sizes: 390 and 1100, the brief's sizes. This repo's device list reads "unknown". Themes: light and dark.
Deep links: `#s=full|unread|none|loading`, `&v=new|today`, `&p=fold|open|all`, `&f=list|view`, `&k=page|saved`, `&a=top|live`,
`&l=on|off`, `&u=top|in`, `&w=all|1100|390`, `&t=light|dark`, `&lab=off`, `&hide=<group>-<option>`.

No item changes the spec or a ruling.

## Where each state shows

| State | Where |
|---|---|
| Asking | Its row stands above the steps, in view on load. The count is in the Live work line. |
| Working, in review, stopped | A count in the Live work line, and a row under Sessions. |
| Failed | A count in the Live work line. Its row is the first under Sessions, with the reason. |
| Silent for 2 hours | "was working" in the Live work line, not counted as working. Its row says since when. |
| No word for 24 hours | A closed fold under Sessions. |
| Other repos | One closed fold under Sessions. Its name counts the sessions that ask, like "3 in other repos, 1 asking". |
| Sessions not read, none reported yet | Said on load, with no press. |
| Named by a lease or a pull, no saved state | One line under the folds. |

## Items

1. **A silent session is not drawn as working.** Today the row keeps the "working" pill beside "no word since". New: the page's dashed
   ring and "was working". The Live work line adds "1 was working". Focus: `pick-silent`.
   Gain: the row no longer says two opposite things, and a session that went quiet shows on load.
   Loss: one more mark in the Live work line. Pick: yes.

2. **A failure gives its reason in plain words, on its own line.** The writer saves `failed: rate_limit`. Today the row prints that in
   grey, in the middle of the list. Focus: `pick-failed`.
   - **First in the list** (`f=list`). Gain: the smallest change; the count is in view on load. Loss: the reason needs one press on
     Live work. Pick: yes.
   - **Above the steps** (`f=view`). Gain: the reason is in view on load. Loss: one usage limit can fail every session of an account at
     once, and those rows would push the steps off the screen.

3. **Words in a row.** Focus: `pick-words`.
   - **The page's words** (`k=page`). Each code gives a short phrase to the reader: "needs you to act", "has a question", "you said
     wait". The code letters leave the title, since the pill says the state. Gain: no row says "stopped until the owner acts" beside
     "asking", and no row shows `rate_limit`. Loss: the page holds a word for each code, so a test must keep its codes equal to `CODES`
     in `hooks/title_status.py`. A code or reason with no phrase shows as saved. Pick: yes.
   - **The words as saved** (`k=saved`). Gain: no second list. Loss: the rows speak of "the owner", and repeat the pill.

4. **A question's age counts from when it was asked.** `sessionRow` uses the last write (`at`), and a waiting session writes again at
   each Stop. So a question 50 hours old reads "1 day". New: it counts from `since`, as the record says. Pick: yes.

5. **A question older than 7 days gets its own fold**, with the record's words: "1 waiting on you for more than 7 days". Today it sits
   with the dead sessions. Focus: `pick-old-ask`.
   - **Under the asking rows** (`a=top`). Gain: every question to him stays in one place, in view on load. Loss: one 44 px line above the
     steps. Pick: yes.
   - **In Live work** (`a=live`). Gain: nothing new above the steps. Loss: an old question hides behind a press.

6. **An asking or failed cloud session has a link to its chat.** It is the link that a pull request group already has (`.gopen`). A
   local session has no address, so its row names its computer. Focus: `pick-open`.
   Gain: "asking in its chat" leads to that chat. Loss: 52 px of the row's width. Control: Open its chat. Pick: yes.

7. **Sessions not read.** Focus: `pick-unread`, in the case Sessions not read.
   - **Above the steps too** (`u=top`). One line stands where the asking rows go: "Sessions not read. One may be asking you." It
     replaces the line inside Live work. Gain: a blank top no longer reads as "nobody asks". Loss: the fact shows twice, at the top and
     in the Live work line, as it does today with Live work open. Pick: yes.
   - **In Live work only** (`u=in`). Today's place.

8. **"No session has reported yet" stands in the Live work line.** Today it needs a press, so the first opening after the deploy can look as if
   nothing changed. Focus: `pick-none`, in the case None reported yet. Gain: said on load. Loss: none seen. Pick: yes.

9. **Smaller words.** "2 asking" in the counts, not "2 asking in its chat". "In review", the record's state, not "ready for review". "2
   with no word for a day", not "for a long time". "sample-gadgets", not "repo/sample-gadgets". "no repo", not "no-checkout".
   "2 sessions named by a lease or a pull request have no saved state", not "have reported no state": the sweep deletes a state after 7
   days, so such a session may have reported one. Pick: yes.

10. **Reading now stays as it is.** Case Reading now shows it. Pick: no change.

## For the builder

- New CSS is the block `newcss` in the mockup. It adds no token.
- The page reads the refs' commit messages, not files: `sessionRecord` and `liveSessions` in `page.html`. The plan's part 3, step 6 holds that work, and lane/session-list-page builds it.
- Test words: the line reads "have no saved state" (test "one line counts the sessions that a live lease or an open pull names and that have no saved state" in `tests/page.test.mjs`). "No word since" and "Sessions not read" keep their tests.
- "Usage or rate limit reached" is a guess at what `rate_limit` means here. Probe 3's result is not recorded in the plan, so check it against a real failure.

## Seen, not drawn

A step whose session failed still reads "In progress", since its lease is live. The step's row names the session but not its state. That
is a change to the steps list, so it is outside this mockup.
