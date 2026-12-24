# The page moves off Claude artifacts

## The ruling

Status: accepted for host, as of 16:46 CST Dec 10, 2026. A Cloudflare Worker hosts the page (the host ruling, 16:16 CST Dec 10, 2026, in the ruled store). The build and any deploy each need their own grant. No Face ID or passkey check on the page (`own-1079-no-face-id`, 11:17 CST Dec 10). Design: a tap sends. Slice 0, the page address and the status file (PR 4649) have landed. The Worker's send and read routes (PR 4667 for the reads), the raw-commit guard (PR 4652) and the view builder (PR 4668) are on main too, so slice 2 is partly landed. The store writer (`skills/waiting-page/store_write.py`) refuses the record branch and the default branch. Ruling own-1164-a (every page write reaches git, 19:04 CST Dec 11, 2026) is filed under The ruling. No deploy is granted.

Owner, 2026-12-06 12:52 CST, relayed in the lane brief (13:23 CST Dec 6): "is it time to graduate off of claude artifacts then for the page itself and move somewehre more durable (it would kill the need for all this account swapping bullshit too frankly, i lean strongly towards having it, especially now that i've learned about stuff like agentaiton that can wake a claude session -- go send a full two rounds of plan and refute on how to move off claude artifact pages)". At 13:23 CST he moved the work to the lane `off-artifacts`. Owner, 2026-12-06 14:17 CST, typed in the lane's chat: "sure conceptually this is fine ... if we pick github/render/cloudflare/home-assistant it wont really matter in terms of the conceptual". The host stayed open until the 16:16 CST Dec 10 ruling.

Scope. Owner, typed in the lane's chat, 11:12 CST Dec 10 (not in the ruled store): "I plan on becoming code platform agnostic ie using codex/antigravity/opencode". The local-first plan is his 11:17 CST typed line, recorded in `own-1079-no-face-id`: he intends to work largely on local, so cloud is an afterthought. Design: the answer path stays a plain mail file that any tool's waker can read. Design: each such waker is a loop of ours, and it needs its own cost record.

Why: each Claude account sees only its own artifacts, so a switch of account breaks the page links (decision `waiting-data-in-repo`, the data-in-repo decision; ruling `own-page-urls-list-per-repo`, the per-repo page links). A 4.7 MB designs block emptied the designs and the Status tab at a republish (step `designs-pruned-at-republish`, the incident step) and broke the read-before-publish rule.

Requirement, owner ruling own-1164-a (the every-write-reaches-git ruling; 19:04 CST Dec 11, 2026; page item 1164, pick a; his note: "A is correct, but it might go under the transition of off-artifacts first"): every page write reaches git, with no export step. Per writer:

- Store writer (slice 2). `store_write` commits each item and group write. Capture commits each page-answer mail it takes in (`mail take`). The store writer builds `waiting/view.json` in the same commit as the write it reflects. Each write is one commit.
- The page, until slice 3. Its own writes still reach git only through `export_page.py`. That script retires at slice 3, with the export check. Until then the requirement does not hold for those writes.
- Status file (roadmap build, PR 4649, merged). It writes `waiting/status.json`. Who commits it is unpinned (see Status tab).
- Transition order (the record's recommendation, not a ruling): the store writer and capture first (slice 2), cutover second (slice 3).

### The design

- Host: one Cloudflare Worker on its own `workers.dev` origin. It serves `skills/waiting-page/page.html`, read from `stable` through `raw.githubusercontent.com` with no token and cached as that host's headers say, so a page edit needs no deploy. A Worker code change does need one. Survey, 14:00 CST Dec 6: Neon is a database and wakes nothing. Home Assistant was rejected for a sync server in mailaudit (`sync-revamp-cloudflare`). Render is a process of ours. GitHub Pages shares the origin `swlshiv.github.io` with mailaudit (debts in the mailaudit repo: `shared-origin-needs-namespace`, `token-sits-on-shared-origin`). The owner asked at 13:50 CST why Pages was picked unsurveyed, and the survey followed.
- Runtime: the Worker core uses web globals only, as mailaudit's Worker core does. Otherwise it needs the `nodejs_compat` flag, and a plain node test would test another runtime. Tests run under plain node, with no miniflare or vitest.
- Send: the phone posts the answer to the Worker. The Worker writes one mail file, `mail/repo/<owner>-<repo>/<id>.md`, on the `mail` branch of the private repo `swlshiv/session-mailbox`, through the Contents API. A 409 retries once after a re-read. A GitHub App installation token does the write. The commit carries the App's `[bot]` name, as author, committer or both (unmeasured, U1), and the file's `from` is `page/<device>`. `bin/mail send` always writes `addrs[0]` as the sender (`pc/` or `cloud/`), so a session never sets the `page/` mark. `page_grant.py` checks both marks (mail mode, not built). Probe 0's mail was written by hand with a `from` the session chose, so a hand-written `from page/` is a real mistake shape. The bot name is what stops it. Both marks stop a session's mistakes. They do not stop a deliberate forgery, because git lets any committer name be set (decision `guard-guards-mistakes-only`, the mistakes-only guard rule).
- Device key: the phone holds only a device key, pasted by hand (a QR scan reaches Safari, not the home-screen app). The Worker keeps only its sha256 hash. A leaked key can post answers, asks, read marks and undo mail to the allow-listed page addresses (`skills/waiting-page/host/core.mjs` `SEND_KINDS` and `send`). That forges grants. It can also delete open page mail (`core.mjs` `undo`), and read, for those addresses, the open mail, the whole view file and the status file (`core.mjs` `readRoute`, `readMail` and `readStoreFile`). The view holds the open items and rulings, the answers and receipts of those and of parked lines, every ask and group, and the page meta (`skills/waiting-page/view.py` `view_of` and its module docstring). claude-settings items are public; child repos' items are not. It cannot write the store directly, but captured mail changes it. Through captured undo mail it can delete a stored answer or ask, delete the receipt of an answer it deletes, and restore a record it wrote. That record is the mail's `prior`, which capture does not compare with any earlier record (`skills/waiting-page/store_write.py` `undo_writes`). The limits on each are in "Capture". It cannot write other mail paths, read the mail of other addresses, or change the code. Revoking a key needs his Cloudflare login.
- Wake: the page address is `repo/<owner>-<repo>`. The page writer (the triage lease holder) adds it to its doorbell with `mail wait --also` and reads it with `mail read --addr`. `own_addrs` is unchanged, and no session reads a lease to find its address. Landed in PR 4484 (commit 0277420653). Known gap: a session whose plain doorbell still runs when it becomes the writer gets exit 2 from `mail wait --also`. Page mail is still read at the next turn start (note `mail-wait-also-nits`).
- Store: the record branch's `waiting/` folder holds the data, and the Stop guards read it. The page writer writes items, groups, meta and receipts there. Owner-written records (answers, asks, park, mark read) go to the mailbox. The Worker merges both by id on read. A write is a commit, so the copy lag (up to 8 h, owner-visible) goes away.
- Mark read: its own mail kind, `read`, with body `{coll, id, dismissed, at}`. Capture accepts it only for `coll` items or asks, updates only `dismissed`, and never writes `waiting/answers/`. Cite: `skills/waiting-page/store_write.py` `capture` (the read branch, `MARKED`) and `captured_writes` (the update holds `dismissed` alone). page_grant mail mode is not built (`skills/waiting-page/page_grant.py` has no `--mail`); when built, it counts only kind `answer`.
- Store finding, measured 2026-12-10 on `origin/roadmap` 731ad80d86: `waiting/items` holds 1052 item files (3.1 MB), and 23 items are open. `waiting/page/` is 15 MB (`designData.json` 9.07 MB, `page.html` 5.97 MB). The Worker cannot find the open items without an index. The store writer (slice 2) writes that index as `waiting/view.json`, in the same commit as the write it reflects. The Worker reads the view file, never the folder.
- Store scope. The owner's comment on page item 1114 asks whether the store must hold the whole record branch. The record's recommendation, not a ruling: no. The store is the record branch's `waiting/` folder only: items, answers, receipts, asks, groups, meta, `view.json` and `status.json`. Measured 2026-12-11 19:21 CST at origin/roadmap a6a115a6b6, that list is 3.52 MB in 2,097 files (items 3.31 MB in 1,096 files; answers 0.09 MB; asks 0.08 MB; receipts 0.04 MB; groups and meta 3.5 KB). `view.json` and `status.json` are not on that commit, so their size is unknown. Measured at origin/roadmap f7d7f3c5c9, 2026-12-11 19:40 CST, the same list is 3.60 MB in 2,171 files. `sightings/` also sits in `waiting/`: 0.02 MB in 1,096 files, written per account by `export_page.py` with `--account`. Its fate after slice 3 is unknown. The `waiting/page/` folder, 15.03 MB (`designData.json` 9.07 MB, `page.html` 5.97 MB), is the export's copy of the published page, not store. It retires with the export at slice 3 (a choice of this record; no ruling names the slice). The rest of the record branch, outside `waiting/`, is 37.10 MB in 4,865 files (same day, same commit): `roadmap/` 14.08 MB, `designs/` 19.47 MB, `artifacts/` 2.04 MB, `plans/` 0.92 MB, `briefs/` 0.37 MB, `handoffs/` 0.23 MB. It stays in git and reaches the page only through `status.json`, or through the Designs read route once it is built. Ruling own-1164-a makes git the place every write lands. So a Durable Object (the option page item 1114 names) could only be a read cache of git, never the store.
- Status tab. `roadmap build --status-json PATH` (PR 4649, merged; `skills/roadmap/build.py`) writes the Status block's data, the same data `ROADMAP_DATA` holds, as canonical JSON to PATH, and under `build` the fields of `ROADMAP_BUILD` that the Status tab draws, taken by name (`status_build`): no chat titles and no session rows, because the file is public. A pull row whose `url` names another address is left out, and `skipped` counts it. A pull row with no `url` stays, and its repo is not checked. The record branch holds it as `waiting/status.json`. Whoever runs the build commits that file (the plan). Today the page writer runs it (`skills/waiting-page/reference/repo-pages.md`, "Update the roadmap block", step 1), and the triage brief runs it before each publish (`skills/project-ops/templates/brief-triage.md`). The page writer is triage, or a session that takes the lease when no triage runs (`skills/waiting-page/SKILL.md`). Who commits the file: unpinned. Only triage may push the record branch (the guard under rule `roadmap-one-writer`), and the repo does not say how a run by another session gets its file committed. The Worker's GET `/status` returns the file. The hosted page's Status tab fetches it when first opened, once; after a failed read it says the status was not read and fetches again at the next opening. It is a data file in git, no longer baked into the published page.
- Designs. Decision `mockup-home` (the design-folder ruling, fb-1458-1, 2026-11-02 14:58 CST, option A) makes each mockup that a waiting item or a roadmap step names a file in the repo's design folder, `docs/design/` by default. Owner, page item 1325, pick a, 01:18 CST Dec 24, 2026 (ruling `own-new-page-designs-tab-built-now`). The option's text: the lane puts each mockup in the design folder and builds the tab before the switch. The grant covers claude-settings, and no deploy. Measured on origin/roadmap 38bf43e440: 54 items are open, one of them (1263) has pictures, and `designData` holds 4 mockups. The two of item 1263 are `docs/design/page-device-key-bar.html` and `docs/design/page-device-key-box.html`. The other two (intercom) have their step's files on main. No closed item's mockup moves, because the page draws no closed item. The hosted page's Designs tab is empty until the parts below are built.
  - Which file a picture is: a design entry on an item names `file` and `commit`. The session that writes the item names the commit; the store writer checks that origin holds that commit and that it holds the file, and refuses the write otherwise. So a redrawn mockup shows the version the question is about. Why not main's version: a question about a redraw would show the old drawing. Why no separate list of designs: `waiting/view.json` already carries each open item's `designs` in the same commit as the item.
  - The Worker: one read route returns one mockup, by item and design id, never by a path in the request. It checks the device key before any read, finds the file and commit in the view, reads the contents API, and replies as `text/plain` with `nosniff`, so a mockup never opens as a page on the origin that holds the key.
  - Mockup scripts: the page puts its own nonce on the script tags of a mockup before it fills the `srcdoc` frame. "Open full size" opens a `blob:` page that holds only a `sandbox="allow-scripts"` frame. A mockup's script never runs in the `blob:` page itself, which shares the origin that holds the device key. A nonce does not cover an outside script or an inline handler. No mockup on main has an outside script. Seven of the 67 hold an inline handler, each `return false`: on a form, whose submit the frame's sandbox blocks anyway, and on one `href="#"` link (measured at 25016106e1). In a `srcdoc` frame a `#` link resolves against the hosting page: a click loads that page into the frame, its `frame-ancestors` rule blocks it, and the mockup is lost (measured in Chromium, 02:05 CST Dec 24, 2026). So the page build must keep every `#` link of a mockup inside its frame: 40 mockup files on main hold one (`git grep`, same day). A new mockup attaches its handlers in script. Unmeasured in a browser: it is the first test. Fallback: a fixed frame page of the Worker with its own policy.
  - The write check: a store write that sets an item's `options` or `designs` refuses a design whose file is missing, then runs the check that `page-item-design` runs today. It runs once per item, outside the push retry, and never on captured mail.
  - The claude.ai page keeps `designData` until the switch. Slice 4 does the other repos (Q8).
- Contract: the phone page builds the message text in JS. A contract test holds it to `mail.HEADER`: Node runs the builder, then `HEADER` must parse the output and `open_messages` must list it. `mail.build_message` (`hooks/mail.py`) is the one Python home of the text.
- The chat view of the mailbox is planned in the section Chat view, at the end of this record. It is one more view of this page, on the same host, with its own second key (see Host and key).

### Parts: kept, replaced, retired

The lucidity lane keeps item placement, parked lines and filters. The interface is the store fields `rank`, `group`/`groups`, `holds`, `stops`, `by`, `meta.parked`, `answers/park.*` and the render functions in `page.html`; the data layer is the only boundary.

- KEPT: the page screen; item guard rules (`question_form.*_hit`), moved to run inside the store writer; `page_link_check`; receipts; `--items`, `--parked`, kept-answer logic (`stale_pages.py`); `page_grant` routing.
- REPLACED: the data layer (`window.claude.use("db")`) by the same calls over Worker GET and POST, polling about every 30 s (ruling `own-565-a-poll-30s`, the 30 s poll rule); the export (`export_page.py`) by a store writer that commits, with a ref-tip check in place of `if_version`; the Send wake by `mail wait --also`; Undo by a Worker delete of the open mail, or by an `undo` mail once it is captured ("Capture"); the inbox page proof and `page_note` capture by `mail take`; `page_grant` by a mail-and-record-branch reader that counts an answer only when the `from` mark and the App's bot name are both present.
- RETIRED at cutover. The first two are owner-ruled checks and need the owner's grant before they go. The others are asked with them (Departs from: `export_check` in `hooks/feedback_guard.py`, ruled in `page-check-at-export`, item 298, 2026-11-06 14:17 CST; the page-built stamp and stale-publish guard, ruled in `page-stale-publish`; the `ArtifactData`/`ArtifactComments` watch; comments and the "Awaiting reply: N" report, where the owner's free text uses the Ask box). Until cutover every one of them stays live. The per-account links registry stays for other artifacts.
- A new guard refuses a hand-made commit to `waiting/`. It is the one home of the ruled guard on `waiting/answers/**` (ruling `own-565-a-poll-30s`), built (decision `waiting-raw-commit`: a hand-made change to the waiting store is refused). Grounds: commit 2c1a483799 was made by hand.
- `DELETE:` commits are ruled and not followed (`origin/roadmap` has none). The store writer applies the rule.

### The store writer

`store_write.py --branch <b> --tip <sha> --writes <file>`, run by the holder of `lease/triage`. Its contract is the header of the script and of its suite.

- Ref-tip check: a write is refused when a doc it touches changed since `--tip`. An integer `if_version` is ignored.
- `update` replaces top-level keys (the depth of the ArtifactData update is not modelled in the repo). `update` of a missing doc is refused. A `set` that leaves out a stored `dismissed` keeps it.
- A session write never names `dismissed` on an item or an ask, and never writes `answers/`. It may delete an answer, to close it. Capture is the exception ("Capture").
- The page creates an ask, and no session write does (capture writes the page's own). The writer refuses (`ask`) every `set` or `delete` on `asks/`, and every `update` or `str_replace` that names a field other than `owner`, `read`, `reply`, `answered`, `home` or `filed` (`ASK_SESSION_FIELDS` and `judge` in `store_write.py`; cases `test_no_session_replaces_an_ask` and `test_no_session_deletes_an_ask`). `dismissed` is refused first, under its own code. The six are the fields a session writes in skill waiting-page, `reference/routing-and-sessions.md`, "Route an ask".
- The record branch and the default branch are refused in code. The cutover removes the record branch check only.
- Runs on a store write: the lease check (in place of rule `page-writer-only`), `item_hit` and `park_id_hit` of `hooks/question_form.py`, and the private-data scan of `export_page.py`. On a session's item writes it also runs `option-labels-match-chat`, `mockup-home`, `page-item-design` and the future-time limit on an item's `added` (part of `message-time-matches-clock`), each by the judge the hook calls, and `design-commit`: a design entry names `file` and `commit`, and origin holds both (`judge_questions` in `store_write.py`). Last comes the model review of item questions, without the reply review (`review_page_writes` in `hooks/call_judge.py`, at most one call for a write; page item 1324, ruling `own-new-page-runs-question-check`, Dec 24, 2026); an owner override lifts one refusal. Before that review, a batch with a question is applied to the branch tip with no push (`batch_commit`), so a refusal the tip already shows costs no model call and no grant. A one-act grant spent on a write that is then refused (a failed or lost push, a doc changed meanwhile) is given back (`override.give_back`). None runs on captured mail.
- Does NOT run on a store write, and is due before cutover. Each is a hook on the ArtifactData call:
  - the model review of page replies, to items and asks (`hooks/call_judge.py`);
  - the page-write detection of `hooks/feedback_guard.py` at Stop, which reads ArtifactData calls only.

### Capture

`bin/mail take --addr <repo/ address> <id> --store-branch <branch>`, run by the holder of `lease/triage` in a checkout of the repo. It writes a page mail into the store, pushes, then takes the mail. `capture` in `store_write.py` is its one home. It and `uncapture` there, both reached through `mail take` alone, are the only paths that write an answer, create an ask or delete an ask. The store writer's command line refuses each of the three. It still deletes an answer, and it updates an ask's session fields (`ASK_SESSION_FIELDS`) by `update` or `str_replace`. The mail kinds `answer`, `ask`, `read` and `undo` are captured; every other kind is taken as before. Cite: `bin/mail` `take` (calls `capture` before the move to `done/`; `CAPTURE_KINDS`); `skills/waiting-page/store_write.py` `capture` (the `addr` check, `check_branch`, and `check_lease`, which gives the lease holder rule), `judge` (called by `main`; its `answers` and `ask` refusals, and `ASK_SESSION_FIELDS`), and the module docstring (the one path).

The bodies, each the JSON text of one object (this section is their one home):

- `answer`: the record `page.html` `answerBody` writes, with `at`. The mail's `re` is the item id, or `park.<id>` for a parked line.
- `ask`: the ask record, with its `id`. Cite: `skills/waiting-page/store_write.py` `capture` (the id is `body.id`, checked by `DOC_ID`).
- `read`: `{coll, id, dismissed, at}`, as `skills/waiting-page/host/README.md` states it for the Worker.
- `undo`: `{coll, id, of, prior, at, act?}`. `coll` is `answers` or `asks`, `of` is the newest time of the record taken back, and `prior` is the record to put back, or null. No `act` is an Undo; `act` is otherwise `withdraw` or `unwithdraw`. An ask takes only an Undo with a null `prior`. `of` may be null for `unwithdraw`. Cite: `skills/waiting-page/store_write.py` `undo_body`.

Rules:

- An answer's time is the newest of `at` and `messages[].at`, compared as times. One that is not newer than the stored answer, or than the item's `lastAnswer`, writes nothing and the mail is taken. Cite: `skills/waiting-page/store_write.py` `newest_time`, `not_newer` and `captured_writes` (the answer branch writes nothing on `not_newer`); `bin/mail` `take` then moves the mail.
- The mail's address must be `repo/` plus the checkout's repo slug (`mail.repo_slug`), so another repo's mail never reaches this store. Cite: `store_write.py` `capture` (the `address` refusal) and `hooks/mail.py` `repo_slug`.
- The phone sends a new mail id per answer; a failed send keeps its id until a 200 (`skills/waiting-page/host/core.mjs` `formPage`; test "a submit after a 200 carries a new id (control)" in `core.test.mjs`). A rerun is told by the id, so a second send under a captured id would write nothing (`store_write.py` `capture`, its `build` checks the `Mail:` line).
- An ask is created only. An existing one is never overwritten, and the mail is taken. Cite: `store_write.py` `captured_writes` (an ask the store holds is not written).
- A read mark changes only `dismissed`, on an item or ask the store holds. Its `at` is not stored, so marks apply in the order they are taken. Cite: `store_write.py` `captured_writes` (a stored doc must exist; the update holds `dismissed` alone).
- An Undo or a Withdraw writes only while the stored record's newest time equals `of`, compared as times. A newer record, or no record, writes nothing and the mail is taken. Cite: `store_write.py` `undo_writes` (the `newest_time` comparison).
- An Undo puts `prior` back, or deletes the record when `prior` is null. A Withdraw always deletes. The behaviour ported is `page.html` `undoSend` and `withdrawAll`. Cite: `store_write.py` `undo_writes`.
- An Undo that deletes an answer also deletes the item's receipt. It keeps the receipt when the answer is a close, or a message added over a kept answer (a message newer than `at`). A Withdraw keeps it. Cite: `store_write.py` `undo_writes` (the `added` and `close` tests).
- A `prior` that is not newer than the item's `lastAnswer` was used by the writer, and it is not stored again: an Undo then deletes the record that matches `of` and keeps the receipt, and `unwithdraw` writes nothing. One exception: an Undo puts it back when `prior` is the kept follow-up, with `followup` true and an `at` equal to `lastAnswer.at`. Cite: `store_write.py` `undo_writes` (`used` and `kept`) and `not_newer`.
- `unwithdraw` puts `prior` back only when no answer is stored and the target is open: an item whose status is not `closed`, a ruling (`arbiter` true) when `prior` has `choice` `overturn`, or a parked line. Else it writes nothing and the mail is taken. Cite: `store_write.py` `undo_writes` (`is_open`) and `parked_line`; `page.html` `isRuling` and `OVERTURN`.
- The commit message holds `Mail: <id>`. A rerun that finds the line only takes the mail. An `answer`, `ask` or `withdraw` that writes nothing because the store already says it (the same answer, an ask of that id, no record to withdraw) still commits, with no doc change and a `Mail-holds:` line. Cite: `store_write.py` `MAIL_LINE`, `HELD_LINE` and `capture`'s `build`.
- A take of a mail in neither `mail/` nor `done/` (the page took it back) takes its capture out of the store, then exits 1, the rerun too. It undoes an `answer` by an Undo whose `prior` is the record before the capture, an `ask` by an Undo with a null `prior`, and a `withdraw` by an `unwithdraw`, so the Undo and `unwithdraw` rules above hold. It writes nothing while an open page `withdraw` mail names the captured record (same target, `of` compared as a time), or once the capture was taken back, or when a later commit's `Mail-holds:` line names the same record. A later commit's `Mail-record:` line that names a withdraw of the same record also stops the take-back of a `withdraw`, unless that later capture was itself taken back. A take of a mail in `done/` writes nothing. The capture's commit names what to take back in a `Mail-record:` line, and the take-back's commit holds `Uncapture: <id>`. Cite: `bin/mail` `take` and `uncapture`; `store_write.py` `uncapture`, `withdraw_named`, `RECORD_LINE`, `HELD_LINE` and `UNDONE_LINE`.
- A refusal prints `refused: <code>`, exits 1, moves no branch and leaves the mail open. Codes: `store-branch` (no flag), `sender` (not from `page/`), `address` (not this repo's), `body`, and the writer's `shape`, `unknown`, `live-branch`, `missing`, `private`, `lease`, `tip`, `view`, `push`, `collision`. Cite: `bin/mail` `capture` prints `refused:`; `store_write.py` `Refused`, with its module docstring listing every code.
- The committer mark is not checked, so a captured answer is never proof of a grant. Cite: `store_write.py` `capture` reads only the `from` sender; no code in `hooks/mail.py` or `store_write.py` reads the committer.
- Cost per captured mail: the store writer's cost, plus one `git log` over the store branch. It runs only at a `mail take`. A take of a mail the page took back costs what that docstring gives for an uncapture. Cite: the store writer's module docstring ("Cost per call"); `bin/mail` calls `capture` only in `take`.

Due before cutover:

- The hosted Status tab does not show the thread list, the thread state counts, or the lane name and pull request on a step in progress, because the status file is public and holds no chat titles. Today's page shows them. Cite: `skills/roadmap/build.py` `STATUS_THREADS_WHY` and `status_build`.
- A flood of `/form`, 404 or 401 requests can use up the Cloudflare account's 100,000 free requests a day, and `/send` and `/state` then stop. No limit on it is built.
- The 10-second wait and the send order of page mail are a line in skill waiting-page (`SKILL.md`) alone. Capture enforces neither: `store_write.py` `capture` takes the one mail it is given. The page's own calls send an Undo or `unwithdraw` mail only for a mail already taken (`undoWrite` and `deleteAsk` in `skills/waiting-page/page.html`).
- A take that stopped between its store write and its mail push, of a mail the page then took back, keeps the record until the take is run again.
- The served page's policy runs no script in a design preview: the `srcdoc` frames (`fitFrame` in `skills/waiting-page/page.html`) and the "Open full size" `blob:` window both inherit it.

### The hosted page's reads

`hostDb` in `skills/waiting-page/page.html` is the data layer of the hosted page. It answers the calls the page makes on `window.claude.use("db")`, so the artifact page takes its old path.

- Config block: `<script type="application/json" id="hostConfig">{"addr":"repo/<owner>-<repo>"}</script>`, before the page's scripts. The Worker's `GET /` adds it (`servePage` in `skills/waiting-page/host/core.mjs`).
- Device key: `localStorage["waiting.key"]`, sent as `Authorization: Bearer <key>`. The page has no screen that stores it yet. Cite: `hostDb` in `skills/waiting-page/page.html` (`localStorage.getItem("waiting.key")`); the file has no `setItem` for that key.
- Read: `GET /state?addr=<addr>` (`readRoute` in `skills/waiting-page/host/core.mjs`) at load, every 30 s while the page is visible, and on focus. `If-None-Match` carries the ETag of the last read the page applied.
- A failed or unreadable read changes nothing on the page. With no good read yet, the page stays on its loading line. Cite: `hostDb` `read` in `skills/waiting-page/page.html`; `renderList` shows the loading line while `state.loaded` is false, and `state.loaded` turns true only on the first items snapshot.
- One read is applied in the order meta, groups, receipts, items, answers, asks. Cite: `ORDER` in `hostDb`, `skills/waiting-page/page.html`.
- The last Send is the view's `meta.lastSend`, or a later answer in the open mail (`freezeSeen`). Cite: `freezeSeen` and `hostDb` in `skills/waiting-page/page.html` (`feed.lastSend = view.meta.lastSend`); `overlayMail` puts open answers into `view.answers`, which `freezeSeen` reads.
- Open mail is laid over the view by `overlayMail`. It is a second copy of `capture` and `captured_writes` in `skills/waiting-page/store_write.py`, because the page cannot import Python. `skills/waiting-page/tests/overlay_cases.json` runs against both and holds them equal for `answer`, `ask`, `read` and `undo` mail. The page does not run capture's private-data scan, address check or lease check.
- Mail that capture refuses as `private` stays open, so the page still shows it as answered. Cite: `skills/waiting-page/store_write.py` `capture` (`private_scan`); `overlayMail` in `skills/waiting-page/page.html` runs no scan.
- Read marks apply in mail file order, not by their `at`. A mail id the page makes sorts by its send time. Cite: `readMail` in `skills/waiting-page/host/core.mjs` (the tree's entry order), and `mailId` and `laid` in `hostDb`, `skills/waiting-page/page.html`.

### The hosted page's writes

`hostDb` maps each database write onto the Worker (`skills/waiting-page/host/README.md`), so the page functions that write are the artifact page's own. Cite for each rule: `hostDb` in `skills/waiting-page/page.html`, and the "hosted writes" cases in `skills/waiting-page/tests/page.test.mjs`.

- A `set` of an answer or an ask sends mail of that kind, and a read mark sends `read` mail. Each send has a new mail id.
- A lost reply (no reply, or a 5xx) is sent once more at once, with the same id and body. Any other refusal is not sent again, and the write rejects. Cite: `post`.
- Undo calls `POST /undo` first. A mail already taken gets `undo` mail. A 404 on the retry counts as done.
- `delete` of an answer is a Withdraw when the record was read first, else an Undo. Withdraw takes the item's open answer mails back oldest first. It sends `withdraw` mail for the answer the store holds before the next take-back, and again when a mail already taken, or another device's open `undo` mail, changes that answer. An open answer mail whose answer the view stores counts as taken, with no `/undo` call. A failed Withdraw takes its own `withdraw` mail back, when that call succeeds. Cite: `docRef` and `withdraw`.
- Undo of a Withdraw first sends a withdrawn answer that was open mail again, as `answer` mail, unless a `withdraw` mail names that same record. It then takes back each open `withdraw` mail, and sends `unwithdraw` mail when one is already taken. Cite: `undoWrite`.
- What the page sent stays laid over the view, over a reload, in `localStorage["waiting.sent.<addr>"]`. A kept send is checked once its mail is no longer open, and is let go as follows. Cite: `settled` and `prune`.
  - `answer`: the view's answer or the item's `lastAnswer` is at least as new, or the view dropped the item.
  - `ask`: the view holds the ask.
  - `read`: the view's record shows the mark or a later value, or the view dropped the item.
  - `undo` of an answer: the view dropped the item. Or, for `unwithdraw`, the view's answer or `lastAnswer` is at least as new as the restored record. Or, for an Undo or a Withdraw, the view's answer is newer than the one taken back. A view that only lacks the record does not let it go.
  - `undo` of an ask: the view never lets it go. Only a `gone` or `taken` mail does (below).
- A kept send whose mail is `gone` is also let go: another device took it back, or this device did and was reloaded before the reply. `/state` lists open mail only (`readMail` in `skills/waiting-page/host/core.mjs`), so after each good `/state` read, a 304 too, the page asks `GET /mail` about each kept send that is off that list and not settled by the view. `open`, a failed reply or a lost one keeps the send. A send read as `taken` is let go by the next good read that began after that reply, a 304 too. A failed `/state` read asks nothing, and stops the asks still to come, because lost GitHub access also reads `gone`. A send confirmed after the read began waits for the next read. A later good read that lists a `gone` mail as open shows it as sent again. Cite: `askGone`.
- The page also keeps each receipt an Undo deleted, which no mail kind carries, until the view has another. Cite: `settled` and `prune`.
- The comment calls are a stand-in: the mail wakes the session, and the page says a wake was sent. Cite: `comments` in `hostDb`.

### Slices

Each slice names the grant it needs. A slice with no grant line is landed.

- Slice 0, landed: PR 4448 (commit bc113357de). `feedback_guard.page_problem` counts an item as filed when the tree holds it or a commit since the owner's message touched it (`touched_since`). A closed item then clears its feedback line with no hand-made `[closed]` mark. Known limit: a closed item the copy never held gets no commit and still loops.
- Page address, landed: PR 4484 (commit 0277420653). `mail.build_message`, `mail wait --also`, skill steps.
- Probe 0, passed (below).
- H0, this record: files the host ruling and the no-Face-ID ruling, the free-tier limits, the mail write path, and this slice order. Grant: none.
- Slice 1, in order:
  1. Message builder and its contract test (the port of `mail.build_message`). Grant: own-1094-a (slice 1 build, no deploy, 16:57 CST Dec 10, 2026).
  2. Worker core with POST `/send` only: a device-key check (a bad key gives 401 and no upstream call), the App-token PUT with the 409 retry, and a bare send form to a test address. The artifact's Send stays live, so one live Send per repo holds. Grant: own-1094-a for the code, no deploy; his deploy grant for the deploy.
  3. His hand acts (below): the GitHub App, the Cloudflare login, the device key. Grant: each is his act, under the deploy grant.
- page_grant mail mode: `page_grant.py --mail`, not built. Rules 3 to 9 still apply. It counts a mail answer only when all of these hold:
  - The store commit that last wrote `waiting/answers/<id>.json` names the mail in its `Mail:` line. When that line names an undo mail, the answer does not count, and he confirms in words.
  - `done/<addr>/<mail id>.md` exists at the tip of the mail branch. An answer the page took back has no such file.
  - No open mail names the item.
  - The mail's `from` starts with `page/`, and the commit that added it carries the App's bot name, in the field that U1 shows. Until U1 the verdict is unknown.
  It follows the App step, because the bot name exists only then. Grant: his build grant. Until the Q3 reword, a mail answer is not a grant. The Relayed Grant entry in `settings.json` (line 109) counts only answers fetched with ArtifactData and checked by `page_grant --fetched`, and it refuses "a change to the Relayed Grant entry itself".
- Slice 2, the store writer. It owns the generated view file `waiting/view.json`, the shared hit list, the raw-commit guard, `mail take` capture, and Worker GET for items and Status. It also ports the page's data layer (`hostDb`, which polls GET `/state` every 30 s and on focus; the 30 s is ruling `own-565-a-poll-30s`). That port is under The hosted page's reads and The hosted page's writes. The store writer takes the ArtifactData batch shape, so it needs no `as_artifact_data`. Each write it makes is one commit (own-1164-a). Grant: own-1097-a (slice 2 build, no deploy, 17:22 CST Dec 11, 2026). A Worker code change needs his deploy grant. A page edit does not. Owner ruling, the answers-and-comments ruling `own-1143-a-answers-comments-slice-two` (2026-12-11 17:05 CST): slice 2 holds answers and comments. It lands later than an answers-only slice would. Landed on main so far: PR 4652 (raw-commit guard), PR 4667 (Worker GET /state and /status), PR 4668 (view builder), as merge commits a59363e71f, 0483c95d07 and 6f54c9004f on origin/main. Cite: `git log origin/main`, which shows each merge commit with its PR number. The store writer is under The store writer, and `mail take` capture under Capture.
  - The Worker also has GET `/mail` (`readMailState` in `skills/waiting-page/host/core.mjs`): one mail is `open`, `taken` or `gone`. The hosted page's writes says when the page asks.
  - The Worker's `GET /` serves the page from branch `stable` under a nonce policy (`servePage`), and the bare send form is at `GET /form`. `GET /` takes no key, so it reads the raw host with no token and spends none of the App installation's API quota. The page can lag `stable` by about 5 minutes per cache (the raw host's, then the Worker's). Rules: `skills/waiting-page/host/README.md`, "Page rules". Not deployed.
- Slice 3, cutover of claude-settings. Freeze the artifact's Send, empty its answers once, rewrite `SKILL.md` "Read the answers", and apply the retirements. It also retires `export_page.py`, with the export check (Q4). One live Send per repo at any time. Grant: the Q3 reword must be typed first, because freezing the Send is the cutover for grants. Each retirement needs his word (Q4).
- Slice 4, other repos: banchi and mailaudit, then degen and home. One PR per repo. Older mockups that exist only in `designData` move out. Each repo gets its own device key. Grant: his grant per repo.

### His hand acts

No App credentials are on this Mac. The saved wrangler login's file (`~/Library/Preferences/.wrangler/config/default.toml`) shows `expiration_time` 2026-11-28T22:49:04Z, which is already past (today is 2026-12-10), and holds `offline_access`. Whether that login works is unknown. Check with `npx wrangler whoami`. The Mailaudit Coordinator's report says deploys run by hand from this Mac with that login, last recorded 2026-10-13. That report is not re-checked here.

1. Slice 1 build grant: given, as own-1094-a (16:57 CST Dec 10, 2026, no deploy).
2. Make the GitHub App on his web login. Permissions: Contents read-write and Metadata read. No webhook. Install it on `swlshiv/session-mailbox` only. Never install it on claude-settings: a GitHub App's permission applies to every repo it is installed on, so an installed key could write there.
3. Check the first line of the downloaded key. GitHub usually issues PKCS#1 (`BEGIN RSA PRIVATE KEY`), which WebCrypto cannot import. Convert it with `openssl pkcs8 -topk8 -nocrypt -in <downloaded.pem> -out <pkcs8.pem>`. A `BEGIN PRIVATE KEY` line needs no conversion. Send the PKCS#8 key into `wrangler secret put APP_PRIVATE_KEY`, then delete both files. Never put either on a session-readable path. The Worker test generates a PKCS#1 key and converts it the same way before import.
4. Run `npx wrangler login`, then `npx wrangler whoami`.
5. Make the device key on the phone or in his own terminal, never in a session. Put only its sha256 into `wrangler secret put DEVICE_KEY_HASHES`. A key a session shows stays in its transcript.
6. Type the deploy grant. He runs the deploy.
7. On the phone: open the URL, paste the key, Add to Home Screen.
8. Before slice 3: type the Q3 reword and the Q4 retirements.

### What it costs to run

- Doorbell: processes 1, interval 30 s, reads per hour 120, files written 1 (lock), pinned by `hooks/test_mail_wait.py`. Word for word as today. `--also` adds one grep path per address, no process or file.
- Per answer: one commit on the mail ref, plus on a 409 one re-read and one retry; one fetch and one grep for each `mail wait` running then.
- Store writer: one call is one commit and one push, plus one node start for the view. Per call it starts git for the lease read, one fetch, the doc reads, the commit and the push, and writes no file that stays. A push that loses to another writer repeats the fetch, the reads, node and the push, three pushes at most. Measured 2026-12-22 on this Mac, on a local remote seeded with `waiting/` of origin/roadmap 4e44716ea4 (2,221 files, view 1.22 MB): 0.66, 0.52 and 0.53 s per write. A write to GitHub adds the network time, unmeasured. `skills/waiting-page/test_store_write.py` pins the commit count and the three-push limit, not the time.
- Status tab: `roadmap build --status-json` writes one file in a build that already runs. New processes: 0. Commits: `build.builtAt` changes the file at each build, so each build that commits it makes a commit; how often is unmeasured. The Worker's GET `/status` reads the file once per request. How it reads the file is Q2. CPU is U2. Cite: `skills/roadmap/build.py` `main` (the `status_path.write_text(status_json(data, info, slug))` call, a plain write with no subprocess); `skills/waiting-page/host/core.mjs` `route`, its `/status` branch, then `readRoute` and `readStoreFile("status")`: one contents fetch of `waiting/status.json` on the store branch per request.
- Designs: one more Worker request, and at most three subrequests, per mockup shown. No commit, process or timer of its own. The write check starts Chromium only for a write that sets `options` or `designs`, as `page-item-design` does today. Times unmeasured.
- Record-branch commits per day, from `git log origin/roadmap --since=2026-11-28 --format=%ad --date=short` (run 2026-12-10, 16:46 CST): Dec 5, 50; Dec 6, 127; Dec 7, 56; Dec 8, 1; Dec 9, 23; Dec 10 up to 16:46, 29. The command lists no commit dated Nov 28 to Dec 4. The branch's oldest commit is dated 2026-10-22.
- Phone: about 3 REST reads each time the page opens or regains focus, and 1 write per Send. Both unmeasured.
- Worker: Cloudflare's Workers Free limits (read 2026-12-09 at developers.cloudflare.com/workers/platform/limits) are up to 100,000 requests a day, up to 10 ms CPU per request, and up to 50 subrequests per request.
- Per Send: 1 request, at most 4 subrequests, and 1 commit on the mail ref. CPU per request is unmeasured (U2).
- Per visible page hour: at most 120 `/state` polls (one per 30 s), plus one request at load and one at each focus. Cite: `HOST_POLL_MS` and `subscribe` in `hostDb`, `skills/waiting-page/page.html` (the poll skips a hidden page). Two visible hours a day (unmeasured): 240 polls, plus load reads, focus reads and Sends. Each `/state` request spends one REST call (the view, `readStoreFile` in `skills/waiting-page/host/core.mjs`) and one GraphQL query (the mail, `readMail` in the same file) from the App installation's rate limits. The share used is unmeasured.
- `/mail` asks from a page: one request at a time, none for a send that is open or settled. A send read as `taken` is marked in `localStorage` and not asked about again. One that reads `open` or fails is asked about again after each good `/state` read. Each ask is at most two Contents API reads of the mailbox. Cite: `askGone` in `hostDb`, `skills/waiting-page/page.html`, and `readMailState` in `skills/waiting-page/host/core.mjs`.
- New processes of ours: 0. The `ArtifactComments` watch retires at cutover.

### Probe 0 result

Measured 2026-12-07 21:32 CST by this lane, on main's code after PR 4484: a `mail wait --also repo/swlshiv-claude-settings` waiter exited 11 s after one file `mail/repo/swlshiv-claude-settings/probe0-1796700741.md` was written to branch `mail` of `swlshiv/session-mailbox` through the GitHub Contents API (poll interval 10 s), and printed the message line. The Worker writes the same way, so the wake needs no change beyond `--also`. One run, 1 of 1. A plain `mail wait` without `--also` does not listen on this address. The probe message was taken afterwards.

### Unknowns and probes

- U1, the bot's name: one Contents API PUT with the App token. Then `git log -1 --format='%an %ae %cn %ce'` in the mail cache shows which of author and committer is `<slug>[bot]`. The one app commit on main (dependabot, read at 25016106e1) shows the bot as author and GitHub as committer.
- U2, CPU: `wrangler tail` CPU time for one `/send` (RS256 sign), one `/state` and one `GET /`, against the 10 ms limit, after the deploy grant. `GET /` on Workers is unmeasured. A run in local Node read 13 ms for the first call and about 1 ms after it; no command was recorded, so it proves nothing about the limit.
- U3, Mac wake: in an idle local session whose doorbell runs, send one probe mail and time the turn. Repeat after the Mac sleeps. It uses the existing doorbell only: no new process or timer (rule `outcomes-mechanize-rules`).
- U4, idle cloud wake, only if cheap: one cloud session left idle 30 minutes with its doorbell, then one probe mail. It takes about 35 cloud-session minutes.
- U5, iOS key storage: whether the home-screen app keeps the key past 7 days. His own use measures it.
- U6, escaping of item text: tested. Cite: `skills/waiting-page/tests/page.test.mjs` "served page: item text holding an img onerror shows as text and runs nothing".

### Open questions for the owner

- Q1, the host: answered 16:16 CST Dec 10 (the host ruling, in the ruled store). A Cloudflare Worker hosts the page.
- Q2, how the Worker reads a store repo such as claude-settings. Open: waiting-page item 1101 (`github-app-scope`, origin/roadmap, status open; options `one-app-mailbox-only` and `second-read-only-app`). Built: the Worker reads the store file through the GitHub contents API (`?ref=<branch>`, an installation token from `installationToken` in `skills/waiting-page/host/core.mjs`, raw accept, `cache: "no-store"`; `readStoreFile` in the same file). It does not use the raw host, whose CDN serves a branch name's old bytes (comment on `readStoreFile`). Probe, 14:33 CST Dec 22, 2026: an installation token read a public repo its App is not installed on (200, contents API and GraphQL). So a public store needs no second App. A private store repo is unsettled (Risks). The write App stays off claude-settings.
- Q3, the Relayed Grant reword. Reword the entry in `settings.json` (line 109) to name "an answer `page_grant.py` reads". The grant refuses a change to its own entry, so only his typed word can make it. It is needed before the artifact Send is frozen. Recommend yes.
- Q4, retirements at cutover: `export_page.py`, `export_check`, the stale-publish guard and the comments. Recommend yes, at slice 3.
- Q5, signed answers. Options: (a) the App's bot name and the `from` mark now, signing later; (b) the Worker signs each file with an SSH key held only in Cloudflare secrets, and `ssh-keygen -Y verify` checks it with no network, on any tool. Recommend (a).
- Q6, build grant scope: one grant for slices 1 and 2 together, or one each. Recommend one each, because a grant covers the act it names.
- Q8, how the Worker reads other repos' design folders, for slice 4. Recommend the contents API with the mailbox App's installation token, the read path Q2 uses. The raw host is not used: its CDN serves a branch name's old bytes (comment on `readStoreFile`, `skills/waiting-page/host/core.mjs`). A second read-only App per repo is not needed for a public repo (Q2). A private repo is unsettled (Risks).

### Risks

- A script in item text could steal the device key. A content-security policy with a per-load nonce and `connect-src 'self'` helps. Item text holding an `<img onerror>` shows as text on the served page, and an inline handler does not run under its policy. Cite: `skills/waiting-page/tests/page.test.mjs` "served page: item text holding an img onerror shows as text and runs nothing".
- iOS may clear the stored key without the home-screen install (after 7 days). Unmeasured (U5).
- Whether a cloud session on the second account reaches the mailbox is unmeasured (`session-messages.md`, "Reach across GitHub accounts").
- A private store repo is unsettled. The Q2 probe (14:33 CST Dec 22, 2026) read a public repo only. Whether an installation token reads a private repo its App is not installed on is unmeasured. `readStoreFile` checks no visibility. Slice 4 (other repos) and Q8 wait on it.
- The page writer no longer learns of an answer from a comment. The page writer runs `mail take` on page-answer mail: only the triage lease holder may push the record branch (rule `roadmap-one-writer`). Ruling `own-1143-a-answers-comments-slice-two` puts comments in slice 2.
- `GET /state` reads the open mail and skips `done/` (`readMail`, `skills/waiting-page/host/core.mjs`). No bound is set on the open mail. Workers Free allows up to 50 subrequests per request.
- `designData` (9.07 MB) streams into the page at serve time, so a raw `page.html` holds it empty (the incident). How the Worker serves it, and what that costs per load, is unmeasured. The Designs build retires it at the switch.
- mailaudit's Worker holds no token and writes no git, so a Worker with an App token has no precedent.
- Whether the deploy works from cloud or Windows is unknown.

## Chat view

The read-only half, slice (a), is built and not deployed. Sending, slice (b), has no grant (see Slices below).

Order: the gaps first, then this view, then the switch to the git mailbox. The owner's words are below. Waiting-page item 1073 carries this order. It is closed and sits on the waiting page (origin/roadmap `waiting/items/messaging-revives-routing.json`), not on the roadmap.

### Owner words

- owner, 2026-12-06 13:16 CST: asked for thoughts on a chat-room style view. He wants to see how messages move between areas. He also wants to message his sessions across devices and accounts himself.
- owner, 2026-12-06 13:22 CST: agreed the order. The gaps resolve first, then this view, then the switch to the git mailbox.

### What it shows

- The git mailbox, as threads by address. Each message is one file, `mail/<address>/<id>.md`, on the `mail` branch of the mailbox repo. Cites: `hooks/mail.py` module docstring (the file layout, `MAILBOX_REPO`) and `REF` (`refs/heads/mail`); decision `session-messages`, Format and path. The repo is private: decision `session-messages`, the Store answer. Current visibility unchecked.
- Each message shows its sender, receiver, kind, time and body. The header line holds id, from, to, kind, re and try (`hooks/mail.py` `HEADER`). The header has no time field. The time is the commit date of the message's `mail <id>` or `page send <id>` commit (`core.mjs` `readThreads`).
- Newest first. Open and taken messages both show, each marked. A file with no send commit does not show.
- Read or unread, only where a receipt exists. Receipts come with `mail status` on the held draft (see Gap status).

### What he can do

- Send a message to a session address, from a phone or a computer.
- A send is a message, not a grant. The `page_grant` rules do not change.
- The intercom pane (PR 5420, open; unchecked here) sends from inside the app on the computer; the chat view still covers reading threads and phone use.

### Host and key

- Ruling own-chat-view-second-key (the chat view's own key), owner, 2026-12-21 21:08 CST: the chat view uses its own second device key, which reads mail and sends to session addresses. The page key keeps its limits. The host stays the same: the Worker that serves the page.
- Departs from: the device key line in The design says a device key cannot write other mail paths or read the mail of other addresses. The second key does both: it reads all mail in the private mailbox repo and sends to session addresses. The page key keeps the limits that line states.
- Added harm if the second key leaks: it could read all mail in the private mailbox repo, and write messages to any session address. Its scope gives no write to page paths. The page key is unchanged: it can already post page answers, asks, read marks and undo mail to the allowed page addresses, read their open mail, view and status files, and so forge grants.
- The second key is its own secret, `CHAT_KEY_HASHES`, read only by GET `/threads` (`skills/waiting-page/host/core.mjs` `threadsRoute`). Slice (a) gives it no send.

### Until the switch

- Until the switch, the view shows git mail only. App `send_message` and `SendMessage` traffic is not in the mailbox (unchecked here).
- Unless he asks for a source for the rest, the view stays git-only.

### Gap status

- Child-report wakes: named as landed. The source is decision `start-checks-after-call`, section Quiet child reports (ruled about 12:27 CST Dec 20, 2026). Landed status: unchecked here.
- Mail wait time-cap wake and mail status read receipt: only on the held draft, PR 5082. Its body names `mail status <id>`. Its body does not name the time-cap wake: unchecked.
- PR 5082 is a draft on hold. Decision `mailbox-core-waits` holds the git-mailbox part until the owner switches. Mail wait across busy turns is put off to the switch.
- So the view can be planned and built on main's mailbox without receipts. Receipts appear after the held draft lands.

### Slices

Each slice needs its own build grant and its own deploy grant. This section grants neither.

- Slice (a), read-only view. Build grant: owner, 2026-12-23 16:05 CST, typed in the messaging lane's chat and relayed in the cloud lane's brief: "let's do some testing this way, spawn a cloud session to start card 1293" (card 1293 asked whether the read-only half may be built, built and not deployed). Deploy grant: none.
- Slice (b), send. Build grant: none. Deploy grant: none.
- Both come after slice 2 of the page, the store writer (see Slices above for what has landed; the store writer's file is on main, and whether slice 2 is complete is unchecked here).

Kind: build
Plan: docs/decisions/page-moves-off-claude-artifacts.md#the-ruling (all)
Home: skills/waiting-page/page.html
