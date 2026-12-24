# Plan: comments and replies on the page, and its refuter's verdict

Word for word, from two agents of lane off-artifacts. Work follows the key screen.

## The plan

**Plan: comments and replies on the Worker page, slice 2 (PARTIAL: the shapes and acts are planned, the PR numbers are not)**

The point: comments need no new comment kind. On the artifact page an item comment is an answer record (`commentOnly: true`), and an ask reply is an ask record with `re`. The page writer's reply is a field it writes on the item or ask. So pick a costs one new mail kind (`ask`), capture of that kind, a stand-in for the wake comment on the phone, and one guard port.

Refs read: main e0973199f0, roadmap f7d7f3c5c9, the GET /state and /status PR (#4667) at host-get c9377e7c5f, view-red d459c0f52a.

**Premises**
- #4603 (Worker slice 1) is merged, answers only. Source: brief. **Holds** for the code (`core.mjs:168` hard-codes kind `answer`). The PR's own state was not read through the REST API.
- #4667 is an open draft. Source: brief. Its routes are at host-get. Open or draft: **unknown** (no gh call allowed).
- view-red holds the view builder tests. Source: brief. **Holds** (`test_view.py`).
- "The record's Slices put comments off to a later slice." Source: brief. **Fails.** The page-moves record (main, docs/decisions/page-moves-off-claude-artifacts.md) says at :32 that comments and the "Awaiting reply: N" report are RETIRED at cutover, and the owner's free text uses the Ask box. Q4 at :96 says the same.
- Item 1143 says "comments are another mail kind". Source: lane note, which admits it did not read the record. **Fails.** A comment is an answer record (`page.html:1825-1826`). The writer's reply is an item field (`SKILL.md:154`) or an ask field (`SKILL.md:234`).
- "The `comments` collection". Source: brief. **Fails.** No such collection exists. `comments` is the runtime capability (`page.html:4025`) and serves only as the wake channel (`notifyClaude`, `page.html:3078`). The six collections are at `export_page.py:169`, and the copy holds no comment threads.
- mail.py holds the kinds. Source: brief. **Fails.** `mail.HEADER` takes any kind (`mail.py:38`). The only list is `bin/mail:102` (request, inform, reply), so a session cannot send `answer` or `ask`.
- Owner picked a at 17:05 CST. Source: brief. **Holds** (roadmap `waiting/answers/phone-page-comments.json`, `at` 23:05:39Z).
- Every page write reaches git (own-1164-a). Source: owner ruling. **Holds** (roadmap `roadmap/rulings/own-1164-a-...json`).
- PR1/3/6/7/8 numbering. Source: brief. **Unknown.** It is on neither main nor roadmap, and PRs 2, 4 and 5 are unknown.
- Stale line: record :106 says GET /state reads every `done/` file. The host-get README reads open mail only, "never `done/`".

**(1) Git terms**
- **Item comment, and text added under a waiting question:** kind `answer`, re = item id, file `mail/repo/<owner>-<repo>/<id>.md`. The body is the whole answer record, as the page writes it today (`page.html:3115`, `writeAdd` at `:2291`). The phone writes it via POST /send. The id carries a millisecond stamp, like `askId` at `:3284`, so a later add sorts after its comment.
- **Ask, and reply to an ask:** new kind `ask`. re = the root ask id, or `-` for a new ask. The body is the ask record (`:3756-3757`).
- **Writer's reply:** not mail. The page writer writes `reply`/`replied`/`earlier` on the item and `reply`/`answered` on the ask, through the store writer (PR3). It lands in one record-branch commit together with `waiting/view.json`.
- **Captured comments:** `mail take` (PR6) writes them to `waiting/answers/<item>.json` and `waiting/asks/<id>.json`, the same folders as today. There is no new folder.

**(2) Changes per PR (each merges alone, on a clean merge with base: merge-practices M3)**
- **`message.mjs`:** no change. It passes any `safe` kind (`message.mjs:21`).
- **New PR `send-kinds`, on top of the landed slice 1 Worker:** in `core.mjs` `send`, take `kind` from {answer, ask}, default answer. Require the body to parse as a JSON object. For `answer`, `body.item === re`. For `ask`, `body.id === id` and `body.re` equals `re`. The 64 KB cap stays (`core.mjs:11`). Every 400 makes no upstream call.
- **PR1:** no code change. The view already keeps items, answers and asks whole (view-red docstring).
- **PR3:** the writer's reply write goes in the same commit as `view.json`.
- **PR6:** capture `ask` as well as `answer`. A later answer mail for the same item replaces the earlier one, in take order. Any other kind stays open and the run prints one line.
- **PR7:** no change. Mail entries are `{id, text, author}`, and the kind sits in the text header.
- **PR8 hostDb:** `get` and `onSnapshot` merge open mail over the view by id, so an add still finds a comment not yet taken. A `comments` stand-in makes `canTell` true, because the mail file is the wake (record :19). The TOLD line stays as it is.
- **New PR `feedback-guard-page-mail`:** the page-form-to-template rule (`feedback_guard.py:93-100`) matches only the "[Artifact comment sent to Claude]" banner (`:1295`). Phone comments would skip it. Port it to page mail of kind answer with a note.

**(3) Until cutover and at cutover**
- Until cutover the artifact page, its `ArtifactComments` watch, the wake comments, `stale_pages --awaiting` and the "Awaiting reply: N" report (`SKILL.md:386-391`) stay live (record :32).
- Slice 3 freezes the artifact Send. Under Q4 it then retires the watch, the threads and the Awaiting report. Open page mail (`mail.py:362-368`) and `answer-needs-reply` take over that role.

**(4) Tests: red first on a named old commit through `bin/red-run` (test-practices P2); remold the existing case before adding one (P12)**
- **`send-kinds`:** new cases in `core.test.mjs`:
  - `ask` writes `kind ask re <root>`.
  - An unknown kind gets 400 and no fetch.
  - An `item` that does not match `re` gets 400.
  - A non-JSON body gets 400.

  Existing /send cases that post plain-text bodies must be remolded. How many: unknown. Remold the contract case in `message.test.mjs` to loop over answer and ask.
- **PR1:** remold `mixed()` in `test_view.py` so it carries a `commentOnly` + `messages` answer, an item's `reply`/`replied`/`earlier`, and an ask's `re`/`reply`/`answered`. Use the real shape of `phone-page-comments.json` (P8).
- **PR3:** a reply write gives one commit holding both the item and `view.json`.
- **PR6:**
  - A comment answer is captured byte for byte.
  - Two mails for one item: the later one wins.
  - An ask with `re` is captured.
  - An unknown kind is left open.
- **PR8 (`page.test.mjs`):**
  - A comment Send posts kind answer.
  - An ask reply posts kind ask with re.
  - An add before the take keeps the comment.
  - The stand-in gives the TOLD line.
- **page_grant mail mode:** kind `ask` and choice `none` are never counted.

**(5) Risks**
- **A comment read as a grant:** a comment is choice `none`, which `page_grant.py:185` never counts. The Relayed Grant entry excludes "a page comment" and choice none (`settings.json:109`). Mail mode must also refuse kind `ask`, and before the Q3 reword no mail answer is a grant (record :48).
- **Size:** the Worker caps the body at 64 KB. The page caps an ask at 4000 characters (`page.html:3274`). No cap on an answer note was found.
- **Sanitising:** header fields are safe by construction (`message.mjs:17-18`), and `HEADER.match` anchors to the file start (`mail.py:334`). Escaping in the page is unverified (record U6).
- **Ordering:** "New reply" compares `replied` from the writer's clock with the answer's `at` from the phone's clock (`page.html:1640`). That is the same skew as today.
- **Gap after a take:** a taken comment leaves /state at once, but reaches the view only after the store commit and the CDN lag (up to about 5 minutes on the raw CDN, per record Q2). It can vanish from the phone meanwhile.
- **Undo:** the Worker has no delete route (`core.mjs` routes), so the 8 s Undo of comments and asks fails. Whether a slice 2 PR adds it: unknown.

**(6) Questions for the owner**
- Does pick a keep Q4's retirement of the `ArtifactComments` threads and the Awaiting report at cutover? Recommend yes.
- Does ruling c164 (page-form-to-template) apply to phone comments, through `feedback-guard-page-mail`? Recommend yes.
- Should the Worker delete route for Undo join slice 2? Recommend yes, because comments and asks use the same Undo.

Next: a plan refuter reads the brief and this plan. Proposed slices still unplanned: the Undo delete route, and park and mark-read kinds (record :20). Neither is a comment, but both block the PR8 page port.

## The refuter's verdict

**Verdict: revise.** The plan reaches the outcome, but one premise is misread, one required act is missing, and three acts can be dropped or merged. Extra parts in the input: none. The closing line only sets the report size.

Refs read: origin/main e0973199f0, origin/roadmap 07f1c0c82d. Roadmap has moved on from the plan's f7d7f3c5c9.

**Premises**
- Holds: a comment is an answer record marked `commentOnly` (`page.html:1826`). `comments` is only the wake channel (`page.html:3065`, `:3078`, `:4025`). Kinds are listed only in `bin/mail:102`, and `mail.HEADER` takes any kind (`mail.py:38`). The Worker hard-codes kind `answer` (`core.mjs:166`). The owner's pick a is real (roadmap `waiting/answers/phone-page-comments.json`).
- Fails: "pick a costs one new kind `ask`, its capture, and the `canTell` stand-in." Answers already use `canTell` and `notifyClaude` (`page.html:2303-2306`, `:3110`, `:3144`). The record already sends asks and read marks through the Worker (record :17). Owner records (answers, asks, park, mark read) already go to the mailbox (:19). Undo is already a Worker delete (:28). An answers-only slice 2 needs all of these anyway. The extra cost of pick a is almost nil: a comment is an answer, and the Worker already writes answers.

**Gaps**
- Missing act: no step files the ruling in its record. Record :32 still retires "comments" at cutover, :49 (slice 2) leaves comments out, and :96 (Q4) does the same. Pick a must be written into those lines before the work it governs merges.
- Owner question 1 is mostly answered already. Item 1143's option a says "No feature lost at cutover", and option b also has comments arriving before cutover. Ruling c164 (`feedback_guard.py:93-95`) already forbids replying in an artifact comment thread. So retiring the threads loses nothing. Say that; don't ask it.
- Owner question 3 (the Undo route) is not an owner question. Record :28 already replaces Undo with a Worker delete, and answers use the same 8-second Undo. It is a slice 2 PR the plan has not planned yet. List it as one.

**Simpler route**
- One `send-kinds` PR for all four owner kinds in record :19 (answer, ask, park, read), not `ask` now and park and read later. Each Worker code change needs its own deploy grant (:49), so one PR means one deploy grant. It gives up a smaller first PR.
- Drop `feedback-guard-page-mail` from slice 2. Nothing is deployed, the artifact page's comment banner (`feedback_guard.py:1295`) stays live until cutover (:32), and no phone comment reaches a session before then. Move it to slice 3. It gives up nothing before cutover.
- The new JSON-body check in `/send` (body must be JSON, `body.item === re`) is a new check with no incident behind it. The `mail take` capture parses each body anyway, so it can check there. It gives up an early 400 to the phone.

**Unknown**
- Which PRs the numbers PR1 to PR8 map to.
- How many `/send` tests in `core.test.mjs` post plain-text bodies.
