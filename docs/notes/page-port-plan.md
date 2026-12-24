# Plan: the page port, and its refuter's verdict

Word for word, from two agents of lane off-artifacts. Port steps 1 to 5 and 7 are on main.

## The plan

# Plan: slice 2 page port

**Seven PRs. The first is Undo on the capture side, not the page.** Undo and Withdraw have no way to work once an answer is captured, so that must land before any page write. PRs 1 to 5 and the code of PR 7 can start now. PR 6 (the key screen) waits for a mockup pick.

Read at origin/main `6a83456d02d`. I found no open PR or branch for this port. The closest are open PR 3270 (each Send wakes the page writer, on the artifact) and `origin/page-move-mockup` (Dec 6). The guard's listed hits do not cover the task.

## Premises

| Premise | Kind | Verdict |
|---|---|---|
| The page sends `answer`, `ask` and `read` | brief | **Fails today.** It writes through the artifact database (`page.html:5367`). The Worker and capture accept the three kinds (`core.mjs:17`, `bin/mail:28`). |
| "The Worker merges both by id on read" (record, "Store") | read | **Fails.** `readRoute` (`core.mjs:383`) returns `view` and `mail` side by side. The page must merge. |
| Undo is a Worker delete of the open mail | read | **Holds only before capture.** Afterwards `/undo` gives 409. Re-sending the earlier answer writes nothing, because capture ignores an answer that is not newer (`captured_write`, `store_write.py:312`). No kind deletes an answer or ask. |
| Capture is safe against Undo | assumed | **Fails.** `take` (`bin/mail:94`) pushes the store first, then moves the mail. An Undo between the two gets 200, but the answer stays in the store. |
| Capture must hold the 10 s wait | brief | **Not needed.** `SKILL.md:412` says to wait before *routing*. Capture can run at once. The writer waits as today, then re-reads the store and the open mail. No new number. |
| The view can lag after a push | measured | **Holds.** The raw file answers `cache-control: max-age=300` (Dec 22). |
| The key is pasted, with no passkey | read | **Holds.** Today's page has no key field, so it needs new UI and a mockup first. |
| `/status` has a file to read | read | **Fails.** `origin/roadmap:waiting/` holds `view.json` but no `status.json`. The record says who commits it is unpinned. |
| The page can work out the last Send | read | **Fails on the view.** `freezeSeen` (`page.html:1706`) reads closed items, which the view drops. The view gives `meta.lastSend`, but the page never reads it. |

## PRs in order

Each PR also updates the decision record.

**1. Undo reaches the store.** Files: `store_write.py`, `bin/mail`, `test_store_write.py`.
- Add mail kind `undo`, body `{coll, id, of, back, at}`:
  - `of` is the time of the record taken back, or null if there is none.
  - `back` is the mail id to reverse, or null for a Withdraw.
- Capture acts only if the stored record still matches `of`.
- With `back`, it reads the old record from the parent of the `Mail: &lt;id&gt;` commit and restores it, or deletes if there was none. This reads the old answer before replacing it. It also drops the stale receipt, as `undoSend` does.
- In `take`: if the mail vanished after the store push, reverse that capture.
- Red cases:
  - Undo of a first answer, of a changed answer, and of an ask.
  - Withdraw, then Undo of the Withdraw.
  - Undo landing between the store push and the mail move.
  - Undo after a newer answer, or after routing, writes nothing and says so.
  - A rerun commits once.

**2. The Worker accepts `undo`.** Files: `core.mjs` (`SEND_KINDS`, a body check beside `isMark`), its README and `core.test.mjs`.
- It must follow PR 1: today `mail take` takes an unknown kind with exit 0 and stores nothing.
- Red cases: a good body is written; a bad `coll`, `id` or time gets 400 with no GitHub call.

**3. `hostDb` reads.** Files: `page.html` (the start block at 5367, `freezeSeen`), `page.test.mjs`, and a new shared case file.
- `hostDb` runs only when the Worker injects a config block with the address. Never infer it from a missing `window.claude`; that case must keep its "cannot reach the page's store" text.
- It polls `/state` every 30 s and on focus, with `If-None-Match`.
- It lays open page mail over the view, using capture's rules. That is a second copy of the logic, so one case file runs against both.
- Fire `meta/page` before `answers`. `keepRouted` (`page.html:2099`) needs the old answer when a parked line goes. I propose meta, items, answers, then the rest; the first case must prove it.
- Red cases:
  - A routed parked line stays on screen.
  - Mail from a sender other than `page/` is ignored.
  - An older mail loses to `lastAnswer`.
  - The last Send comes from `meta.lastSend`.
  - A failed poll keeps the last good state.

**4. `hostDb` writes.** Files: `page.html` (`sendAll`, `writeAdd`, `withdrawAll`, `undoSend`, `writeRead`, `sendAsk`, `undoAsk`), `page.test.mjs`.
- Undo calls `/undo` first, and sends `undo` mail on a 409. Undo removes only its own mail. Withdraw removes every open mail for that item, plus the stored answer.
- Keep each local send and undo in browser storage until the view shows it, shows something newer, or the item is gone. Use no timer.
- After an uncertain 502, retry with the same id and the same text.
- Red cases:
  - An answered card stays answered while the view is old.
  - An undone answer does not come back.
  - A lost reply makes one ask, not two.
  - Undo and Withdraw work both before and after capture.

**5. The Worker serves the page.** Files: `core.mjs` (`route`, `formPage`), its README and tests.
- `GET /` serves `page.html` from `stable`, with a doctype wrapper, the config block and a content-security policy. The bare form moves to `/form`.
- Add the nonce only to the two real script tags. `page.html` lines 5109, 5126 and 5128 hold script tags inside strings.
- Allow Google Fonts and inline styles.
- Red cases:
  - Item text `&lt;img onerror&gt;` does not run (unknown U6 in the record).
  - A failed page read gives 502, not a blank page.
  - A browser run against the real `route` with a fake GitHub: load, send, capture, Undo.

**6. Key screen**, after the mockup pick. Files: `page.html`, `page.test.mjs`.
- Start a fresh mockup now. The Dec 6 one predates later page changes, so use it as input only.
- The mockup also needs new sent words. "No session was told" is false when the mail itself is the wake.
- Red cases: no key, refused key, saved key, forgotten key. Picks survive each one.
- Until this lands, tests inject the key.

**7. Status tab reads `/status`.** Files: `page.html` (`page.html:5394` reads its data once at load), `page.test.mjs`.
- It fetches when the tab first opens.
- Red case: a 502 shows "not read", never zero steps.

**Proof for every PR**
- A recorded red on a named old commit, then a mutant that turns the case red (`test-practices` P2, P3).
- Extend existing cases before adding new ones (P12).
- Merge only on a clean head with its own green run (`merge-practices` M3).
- PRs 3, 4, 6 and 7: run the whole page suite before the queue, because it otherwise first runs there (debt `page-suite-first-runs-in-queue`). The existing artifact cases must pass unchanged. That proves the artifact page still works.

## Risks

- **A second device sees the lag.** The local hold covers only the device that sent. Another device can show an answered card as open for about 5 minutes.
- **`view.py` breaks easily.** It needs exactly one page line for each prefix in `PAGE_STARTS`, so new page code must not repeat one.
- **Design previews lose their scripts** under the security policy. The Designs tab is empty in this slice, so it matters only when designs return.
- **Not provable locally:** App-token access, Worker CPU time, and iOS key storage.

## Questions for the owner

1. **Key screen (blocks PR 6 only):** which mockup, once redrawn? Dec 6 compared a panel in the bottom bar with a box above the list. I recommend the bar panel, if the iOS keyboard does not hide it.
2. **View lag (Q2 in the record, blocks nothing here):** accept up to about 5 minutes on a second device? I recommend yes.
3. **`status.json` (blocks only live use of PR 7):** who commits it? I recommend the page writer, in the same step as the roadmap build.

## The refuter's verdict

**Verdict: `revise`**

The plan reaches the outcome, and most of its premises hold. One premise fails, two simpler routes change PRs 1 and 4, and two gaps need new acts. I read origin/main at `6a83456d02d`, the SHA the plan names. The input held no extra parts.

## Premises

| Premise | Mark | Source |
|---|---|---|
| The page writes through the artifact database; Worker and capture accept `answer`, `ask`, `read` | holds | `page.html:5367`, `core.mjs:17`, `bin/mail:28` |
| The Worker does not merge view and mail | holds | `core.mjs:410` returns them side by side |
| After capture, `/undo` gives 409, a re-send of the earlier answer writes nothing, and no kind deletes | holds | `core.mjs` `deleteOpenMail`, `store_write.py:325` |
| An Undo between the store push and the mail move leaves the answer in the store | holds | `take`, `bin/mail:94` |
| **Capture can run at once, because "the writer waits as today, then re-reads the store and the open mail"** | **fails** | `SKILL.md:412` sets the wait. No step there re-reads open mail after it, and no PR in the plan edits `SKILL.md`. |
| The view lags after a push | holds | Raw file at 13:01 CST: `max-age=300`, `source-age: 256` |
| `status.json` is not on the record branch | holds | `git ls-tree origin/roadmap waiting/` |
| The last Send cannot be worked out from the view, and the page does not read `lastSend` | holds | `page.html:1706`; no `lastSend` in the page |
| `meta/page` must fire before `answers` | holds | `keepRouted`, `page.html:2099`, reads `state.answers` |
| No open PR for this port; PR 3270 is the closest | unknown | My brief names no `gh` call |

## Simpler routes

**1. PR 4: put the writes in `hostDb`, not in seven page functions.**
- The record says "the data layer is the only boundary", and that it is replaced "by the same calls over Worker GET and POST".
- The page's writes all go through `state.db.collection(c).doc(id)` with `set`, `update` or `delete`. The sites are lines 2804, 3019, 3930, 4268, 4277, 4846, 5019 and 5065. Two of them also call `get`.
- `hostDb` can map those calls to `/send` and `/undo`. `sendAll`, `writeAdd`, `withdrawAll`, `undoSend`, `writeRead`, `sendAsk` and `undoAsk` then stay as they are. The live artifact page runs that same code until cutover.
- **Gives up:** `hostDb` must remember each doc's last mail id and earlier record, to tell an Undo from a new Send or a Withdraw. If one call cannot be mapped, the plan should name it as the only page edit.

**2. PR 1: carry the earlier record in the `undo` mail, not a pointer into git history.**
- Use `{coll, id, of, prior, at}`. When the stored record matches `of`, capture writes `prior`, or deletes when it is null.
- `undoSend` already holds `w.prior` (`page.html:4268`). This covers Undo, Withdraw and Undo of a Withdraw, for answers and asks. It drops `back` and the read of the parent commit.
- It also avoids a wrong restore. Say he sends A, then changes it to B, and the writer takes B's mail first. A then writes nothing, because it is older. The parent of B's commit does not hold A, so the plan's Undo would lose A.
- **Gives up:** the restored text comes from the phone, not from git. The device key can already send answers.

**3. Take the mail after the existing wait.**
- The page offers Undo for 8 s (`UNDO_S`, `page.html:3854`). `SKILL.md:412` already has the writer wait 10 s. If the writer waits before `mail take`, a normal Undo finds the mail still open.
- PR 1's step "if the mail vanished after the store push, reverse that capture" can then go. This needs no new number and no refusal in code.
- **Gives up:** the wait is prose, so an early take or a late Undo can still meet a capture. Keep the `undo` mail for that case, and for a Withdraw made long after capture.

## Gaps

**Acts the plan omits**
- **`SKILL.md`.** The brief names its 10 s wait. The skill also never tells the writer to run `mail take --store-branch` on page mail. Add both to PR 1: when to take, and what to re-read before routing.
- **What `of` compares.** "The time of the record" is ambiguous. `writeAdd` keeps `at` and only adds to `messages[]` (`page.html:2802`). A match on `at` alone cannot tell an added message from the record before it. Use `newest_time` (`store_write.py`), and add a red case for Undo of an added message.
- **If the reversal in `take` stays,** it must tell an undone mail from one "taken by another" (`bin/mail:101-103`). Reversing the second would delete a good answer. A crash between the push and the move is also not covered.
- **The sent words.** With no `comments` capability, `notifyClaude` returns false (`page.html:3889`), so each Send says "No session was told". The plan leaves this to PR 6, behind the mockup. A host stand-in for `comments` that reports success would show the existing words "A wake was sent." (`page.html:3848`), with no new wording. Settle this in PR 4.

**Acts or questions the task does not need**
- Question 3 (who commits `status.json`) is not only the owner's to answer. The record already plans that whoever runs the build commits it, and only triage may push that branch. The session can take that pick after a consult.
- Question 2 repeats the record's open Q2 and blocks nothing, as the plan says.

## What stands

The PR order holds: capture first, then the Worker, page reads, page writes and serving. PRs 3, 5, 6 and 7 need no change from this review. The key screen does need a mockup first.
