# Handoff of lane page-ask-takes-images

Old session: session_017No8sduBvoSJvcURFSUq2h (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:23:58.760101Z)

# Handoff, written 2026-12-28 10:23 CST

Lane page-ask-takes-images (files on an ask), `session_017No8sduBvoSJvcURFSUq2h`. Done. The session-board plugin asked for a safe stop.

## Waiting on the owner in this session
none

## Goal
- "I should be allowed to send screenshots here in this blurb (like take images/fiels not just text)" (owner, Dec 27 20:58 CST, quoted in the triage brief).
- "I get \"that answers it\" option for questoins i've never heard back from you yet on" (owner, Dec 27 21:06 CST, same brief).

## Working premises
- P1 [notes] Triage publishes the live page, declaring `assets` first. Source: triage brief. Checked never.
- P2 [notes] "You may pre-emptively set a check in now for 4:35AM when usage will come back (you can cancel it if your work finishes before usage gets hit)" (relayed by triage, 00:34 CST Dec 28). Source: mail 6ca64a8b9114. Done: it fired.

## Where things stand
- Pull request 6068 (files on an ask) is merged as 04e0135e3, and the after-merge steps ran.
- Both steps are done in code: `page-ask-takes-images` and `that-answers-it-needs-a-reply`.
- Branch `lane/page-ask-takes-images` is at 940c0e1033, with nothing uncommitted or unpushed (read 10:22 CST).

## Work in flight
- None: no agent, check-in or mail listener.
- Report mail 99dc71cdc96f to triage was still not taken at 10:22 CST. A direct message to triage was delivered.
- Feedback log: fb-0026-1 (files on asks), fb-0026-2 (close button needs a reply), fb-0026-3 (note, not a grant).

## Next steps
Nothing for this lane.

## Files
`skills/waiting-page/page.html`, `docs/design/page-ask-files-notes.md`.

---

# Notes

## What was built
- The Ask box takes images, PDFs, video and text files up to 32 MB, by picking, pasting or dropping.
- A file uploads when picked. An ask's record lists its files, and a session reads them with `read_asset`.
- "That answers it" shows on an ask only once it has a reply.
- The hosted page shows no attach control. It would need new server code and a deploy under your grant.

## Commits, in order
| Commit | What it did |
|---|---|
| f658617f64 | design mockup |
| 9accdacc53 | tests for the close button |
| 12ea45211f | tests for files |
| 39bc4a01ec | the build |
| e58f51ba13 | merge of main |
| 56a213659e | tests for review round 1 |
| 6db86003e1 | round 1 fixes |
| f37b3e9d24, edb7628e7f, ac9e741921 | debt and note records |
| 939694533f | design fixes |
| 940c0e1033 | fix for the merge queue failure |
| 04e0135e3 | merge to main |

## Reviews
- **Code round 1 failed.** A blank ask could be sent, a sent file could be deleted, and a paste lost its text.
- **Design round 1 failed.** A files-only ask showed generated words, and a failed upload could sit out of view.
- **Code round 2 passed.**
- **Second design read failed** on three layout points. Its re-check passed.

## Filed
- **Debt `ask-paste-types-file-name`:** a paste of a copied file may type its name into the ask. Not measured.
- **Note `ask-two-tabs-delete-file`:** removing a file in one tab can delete it before another tab sends it.
- **Note `ask-narrow-reason-under-press`:** at 320 px wide, a failed file's reason runs under "Try again".

## Seen but not filed
- Removed rows are not kept across a reload, so their uploaded files are never deleted.
- On very short screens the sheet can open with the text box focused but out of sight.
- At 320x300, the newest file is only 55% visible after good uploads finish.
- At 360 px and narrower, a folded line's file-kind name wraps.
- The last one-line fix, for two lost files, got no test and no design check.
- The merge tool flagged claims with no cited proof in the debt and design notes. I didn't act on that.

## Unchecked
A real upload, Safari and a real phone.

## Mail sent to triage
1. **Early notice (2cf3f6fb80b9):** the claude.ai page can take files, but the hosted page can't without a deploy.
2. **Final report (99dc71cdc96f):** publish by adding `assets` first; close both steps; the same unchecked and filed items as above.

## Things that went off plan
- Usage limits stopped work twice, and the merge queue dropped the pull request once, on a layout test too tight for CI's fonts.
- I made the last design fixes and the test change myself.
- I once rewrote an already-pushed commit's message in my local copy. I reset it, and nothing was force-pushed.
- The tests silently skip when a lint run leaves a `node_modules` folder behind. The builder ran them on Playwright 1.63.0, not the repo's 1.64.1.
