# The page moves off Claude artifacts

## The ruling

Status: proposed. The host, the token, the GitHub App and the retirements named below wait on the owner. Slice 0 and the page address have landed. Nothing is deployed and no deploy is granted.

Owner, 2026-12-06 12:52 CST, typed in the Coordinator's chat: "is it time to graduate off of claude artifacts then for the page itself and move somewehre more durable (it would kill the need for all this account swapping bullshit too frankly, i lean strongly towards having it, especially now that i've learned about stuff like agentaiton that can wake a claude session -- go send a full two rounds of plan and refute on how to move off claude artifact pages)". At 13:23 CST he moved the work to the lane `off-artifacts`.

Owner, 2026-12-06 14:17 CST, typed in the lane's chat, on a Cloudflare Worker as host: "sure conceptually this is fine i'd say plenty of plannign is still needed and if we pick github/render/cloudflare/home-assistant it wont really matter in terms of the conceptual". Read as: the design is host-independent and the host stays open.

Why: each Claude account sees only its own artifacts, so a switch of account breaks the page links (decision `waiting-data-in-repo`, ruling own-page-urls-list-per-repo). A 4.7 MB designs block emptied the designs and the Status tab at a republish (step `designs-pruned-at-republish`) and broke the read-before-publish rule.

### The design

- Host (the lane's pick, not the owner's): one Cloudflare Worker on its own `workers.dev` origin. It serves `skills/waiting-page/page.html`, read from `stable` at request and cached, so a page edit needs no deploy. Survey, 14:00 CST: Neon is a database and wakes nothing; Home Assistant was rejected for a sync server in mailaudit (`sync-revamp-cloudflare`); Render is a process of ours; GitHub Pages shares the origin `swlshiv.github.io` with mailaudit (debts `shared-origin-needs-namespace`, `token-sits-on-shared-origin`). The owner asked at 13:50 CST why Pages was picked unsurveyed; Pages is one option, not the lean.
- Send: the phone posts the answer to the Worker, which writes one mail file `mail/repo/<owner>-<repo>/<id>.md` on the `mail` branch of the private repo `swlshiv/session-mailbox` with the Contents API (a 409 retries once after a re-read). A GitHub App installation token does the write, so page answers carry a `[bot]` committer that `page_grant.py` can check. The phone holds only a device key, pasted by hand (a QR scan reaches Safari, not the home-screen app); the Worker keeps its hash. A leaked key can post answers and so forge grants; it cannot read or rewrite mail.
- Wake: the page address is `repo/<owner>-<repo>`. The page writer (the triage lease holder) adds it to its own doorbell with `mail wait --also` and reads it with `mail read --addr`. `own_addrs` is unchanged and no session reads a lease to find its address. Landed in PR 4484 (commit 0277420653) after a first design that read the lease at every turn failed review rounds 1 and 2 on cost (about 3 git starts per turn in every session) and false alarms. Known gap: a session whose plain doorbell still runs when it becomes the writer gets exit 2 from `mail wait --also`; page mail is still read at the next turn start (note `mail-wait-also-nits`).
- Store: the record branch's `waiting/` folder (it already holds the data, and the Stop guards read it). The page writer writes items, groups, meta and receipts there; the Status block becomes a JSON file there. Owner-written records (answers, asks, park, mark read) go to the mailbox. The Worker merges both by id on read. Departs from the earlier plan that put items on a `pages` ref of the mailbox. A write is a commit, so the copy lag (up to 8 h, owner-visible) goes away.
- Designs stay in each repo's `docs/design` (decision `mockup-home`).
- The phone page builds the message text in JS. A contract test holds it to `mail.HEADER`: Node runs the builder, then `HEADER` must parse the output and `open_messages` must list it. `mail.build_message` (hooks/mail.py) is the one Python home of the text.
- The chat view the owner wants of the mailbox (lane `messaging`) is one more view of this page: same host, same key.

### Parts: kept, replaced, retired

The lucidity lane keeps item placement, parked lines and filters. The interface is the store fields `rank`, `group`/`groups`, `holds`, `stops`, `by`, `meta.parked`, `answers/park.*` and the render functions in `page.html`; the data layer is the only boundary.

- KEPT: the page screen; item guard rules (`question_form.*_hit`), moved to run inside the store writer; `page_link_check`; receipts; `--items`, `--parked`, kept-answer logic (`stale_pages.py`); `page_grant` routing.
- REPLACED: the data layer (`window.claude.use("db")`) by the same calls over Worker GET and POST, polling about every 30 s (ruling `own-565-a-poll-30s`); the export (`export_page.py`) by a store writer that commits, with a ref-tip check in place of `if_version`; the Send wake by `mail wait --also`; Undo by a Worker delete of the open mail; the inbox page proof and `page_note` capture by `mail take`; `page_grant` by a mail-and-record-branch reader that counts an answer only when the App bot committed it.
- RETIRED at cutover. The first two are owner-ruled checks and need the owner's grant before they go; the others are asked with them (Departs from: `export_check` in `hooks/feedback_guard.py`, ruled in `page-check-at-export`, item 298, 2026-11-06 14:17 CST; the page-built stamp and stale-publish guard, ruled in `page-stale-publish`; the `ArtifactData`/`ArtifactComments` watch; comments and the "Awaiting reply: N" report, where the owner's free text uses the Ask box). Until cutover every one of them stays live. The per-account links registry stays for other artifacts.
- A new guard refuses a hand-made commit to `waiting/`. It is the one home of the ruled but unbuilt guard on `waiting/answers/**` (ruling `own-565-a-poll-30s`). Grounds: commit 2c1a483799 was made by hand.
- `DELETE:` commits are ruled and not followed (`origin/roadmap` has none). The store writer applies the rule.

### Slices

- Slice 0, landed: PR 4448 (commit bc113357de). `feedback_guard.page_problem` counts an item as filed when the tree holds it or a commit since the owner's message touched it (`touched_since`). A closed item then clears its feedback line with no hand-made `[closed]` mark. Known limit: a closed item the copy never held gets no commit and still loops.
- Page address, landed: PR 4484 (commit 0277420653). `mail.build_message`, `mail wait --also`, skill steps.
- Probe 0, passed (below).
- Page screen, drawn: mockups on branch `page-move-mockup` (`docs/design/page-move-key.html`, `page-move-send.html`). A design reviewer judges the built page.
- Slice 1: the Worker with POST `/send` only (device-key check, App-token PUT with the 409 retry), a bare send form, the contract test. Needs the owner's host yes, the GitHub App and a deploy yes.
- Slice 2: the store writer, the shared hit list, the raw-commit guard, `page_grant` mail mode, `mail take` inbox capture, Worker GET for items and Status. Imports `as_artifact_data` from `lint/_transcript.py`.
- Slice 3: cutover of claude-settings: freeze the artifact's Send, empty its answers once, rewrite `SKILL.md` "Read the answers", apply the retirements. One live Send per repo at any time.
- Slice 4: banchi and mailaudit, then degen and home. Older mockups that exist only in `designData` move out, one PR per repo.

### What it costs to run

- Doorbell: processes 1, interval 30 s, reads per hour 120, files written 1 (lock), pinned by `hooks/test_mail_wait.py`. Word for word as today. `--also` adds one grep path per address, no process or file.
- Per answer: one commit on the mail ref, plus on a 409 one re-read and one retry; one fetch and one grep for each `mail wait` running then.
- Store writer, not pinned yet: one commit and one push per page write; the record branch takes about 50 to 60 commits a day; on a push collision it re-reads the tip and retries. Retry count and cost per write: unmeasured, set in slice 2.
- Phone: about 3 REST reads each time the page opens or regains focus (unmeasured), and 1 write per Send.
- Worker: a request cost on Cloudflare's free tier (limits unknown). New processes of ours: 0. The `ArtifactComments` watch retires at cutover.

### Probe 0 result

Measured 2026-12-07 21:32 CST by this lane, on main's code after PR 4484: a `mail wait --also repo/swlshiv-claude-settings` waiter exited 11 s after one file `mail/repo/swlshiv-claude-settings/probe0-1796700741.md` was written to branch `mail` of `swlshiv/session-mailbox` through the GitHub Contents API (poll interval 10 s), and printed the message line. The Worker writes the same way, so the wake needs no change beyond `--also`. One run, 1 of 1. A plain `mail wait` without `--also` does not listen on this address. The probe message was taken afterwards.

### Open questions for the owner

- Q1: a Cloudflare Worker as the host (the lane's lean, over Neon, Render, Home Assistant and GitHub Pages). Needs a yes before any Worker code ships.
- Q2: the credentials. A GitHub App for the Worker's write, and a device key per phone. The App and the deploy need the owner's login (no App credentials or wrangler login on this Mac; the saved wrangler OAuth expired 2026-11-28).
- Q3: reword the Relayed Grant entry in `settings.json` to name "an answer `page_grant.py` reads".
- Q4: may the cutover retire `export_check`, the stale-publish guard and the comments (the Departs-from line above).

### Risks

- Script in item text could steal the device key. A content-security policy helps. Escaping of item text is unverified.
- iOS may clear the stored key without the home-screen install (after 7 days). Unmeasured.
- Whether a cloud session on the second account reaches the mailbox is unmeasured (`session-messages.md`, "Reach across GitHub accounts").
- The page writer no longer learns of an answer from a comment. Who runs `mail take` on page-answer mail is open for slice 2.
- Unknown: whether the saved wrangler login works, deploys from cloud or Windows, and free-tier limits. mailaudit's Worker holds no token and writes no git, so the Worker with an App token has no precedent.

Kind: build
Plan: docs/decisions/page-moves-off-claude-artifacts.md#the-ruling (all)
Home: skills/waiting-page/page.html
