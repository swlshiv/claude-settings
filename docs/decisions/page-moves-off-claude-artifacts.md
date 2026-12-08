# The page moves off Claude artifacts

## The ruling

Status: proposed. Q1, Q2, Q3 and probe 0 wait on the owner. The plan stands only as far as the owner has picked.

Owner, 2026-12-06 12:52 CST, typed in the Coordinator's chat: "is it time to graduate off of claude artifacts then for the page itself and move somewehre more durable (it would kill the need for all this account swapping bullshit too frankly, i lean strongly towards having it, especially now that i've learned about stuff like agentaiton that can wake a claude session -- go send a full two rounds of plan and refute on how to move off claude artifact pages)". At 13:23 CST he moved the work to the lane `off-artifacts`.

Why: each Claude account sees only its own artifacts, so a switch of account breaks the page links (decision `waiting-data-in-repo`, ruling own-page-urls-list-per-repo). A 4.7 MB designs block emptied the designs and the Status tab at a republish (step `designs-pruned-at-republish`) and broke the read-before-publish rule.

### The design

- The page code (`skills/waiting-page/page.html`) is served by GitHub Pages. The page's data and the owner's answers live in the private repo `swlshiv/session-mailbox`.
- Send writes the answer as one mail file, `mail/<address>/<id>.md` on the `mail` branch, with the Contents API. The existing `mail wait` then wakes the session. No change to `mail wait`.
- The address is the host-less repo address `repo/<owner>-<repo>`, not a per-item address (a dead session's address is invisible to `open_messages`) and not the host-bearing `pc/<host>/...` (it wakes one machine only). See round 3 for who reads it.
- Items, meta and the Status JSON for every repo go to a separate ref, `refs/heads/pages`, so `mail wait` never fetches them.
- The phone holds one fine-grained token for the mailbox only. A box on the page takes it once per device. It is stored on the device, never in a commit.
- Designs stay in each repo's `docs/design` (decision `mockup-home`), not on the pages ref. The `waiting/` copies on each `roadmap` branch are retired or justified in a later slice.
- Hosting (round 3 plan, 14:00 CST, refuter verdict revise, 14:02 CST): one Cloudflare Worker on its own `workers.dev` origin, not GitHub Pages. Owner, 13:50 CST: he runs Cloudflare, Neon, Render, bespoke servers and Home Assistant, and asked why Pages was picked unsurveyed. Survey: Neon is a database and wakes nothing; Home Assistant was rejected for a sync server in mailaudit (`sync-revamp-cloudflare`); Render is a process we run; Pages shares `swlshiv.github.io` with mailaudit (debts `shared-origin-needs-namespace`, `token-sits-on-shared-origin`). Q1 asks the owner for a yes.
- The page's JS builds the message text. A contract test holds it to `mail.HEADER`: Node runs the builder, then `HEADER` must parse the output and `open_messages` must list it.

### What round 2 of the refuter changed (verdict: holds with changes)

1. No new guard step to refuse `mail send --kind page-answer`: `bin/mail` argparse already limits `--kind`.
2. Send to the repo base address, not to a per-item `mailTo`.
3. A step names who runs `mail take` on page-answer mail.
4. Smallest proof first. Probe 0, then one PR: a send-only page with a token box, a PUT with a 409 retry, and the JS-to-`HEADER` contract test.
5. Designs stay in `docs/design`.
6. The 409 retries go in the cost line.

Also found: every Pages site under one account's `github.io` shares one origin, so they share local storage and the token. Use a custom subdomain, or accept it (Q1). An organisation may need to approve fine-grained tokens. iOS clears script storage after 7 days without the home-screen install, so slice 1 tells the owner to install it.

### Slices

- Probe 0 (owner, phone): create `mail/<repo address>/<id>.md` on branch `mail` of `swlshiv/session-mailbox` in the GitHub web editor, with a `Msg ... kind inform` header. A running `mail wait` should exit.
- Slice 1, one PR: the send-only page for claude-settings, the token box, the PUT with a 409 retry, the contract test. Pages turned on after the owner's yes (a deploy).
- Slice 2: read-only items and Status from the pages ref; `mail page-publish`; `page_grant.py` mail mode.
- Slice 3: cutover of claude-settings. The artifact's Send freezes, its answers are emptied once, `SKILL.md` "Read the answers" is rewritten, the `ArtifactComments` watch stops. One live Send per repo at any time.
- Slice 4: banchi and mailaudit, then degen and home. Older mockups that exist only in `designData` move out, one PR per repo.
- The chat view the owner wants of the mailbox (lane `messaging`) is one more view of this page: same host, same token, one home.

### What it costs to run

- Doorbell: processes 1, interval 30 s, reads per hour 120, files written 1 (lock), pinned by `hooks/test_mail_wait.py`. Word for word as today.
- Per answer: one commit on the mail ref, plus on a 409 one re-read and one retry; one fetch and one grep for each `mail wait` running then.
- Per publish: one push to the pages ref, and no work for any waiter.
- Phone: about 3 REST reads each time the page opens or regains focus (unmeasured), and 1 write per Send.
- Pages: no workflow run. New processes: 0. The `ArtifactComments` watch retires.

### Open questions

- Q1: a Cloudflare Worker as the host (recommended yes). Known leads: Cloudflare (serves the joyous worker, `github-apps-keep-access`; `session-messages`: "Cloudflare stays a later swap behind `MAILBOX_REPO`"; `restart-plan` line 562: a Worker that holds the token and writes git keeps the token off the phone), Render, Neon, Home Assistant, GitHub Pages. Needs a survey of what is live.
- Q2: the token. Recommended a: fine-grained, mailbox only, Contents read and write.
- Q3: reword the Relayed Grant entry in `settings.json` to name "an answer `page_grant.py` reads".
- Probe 0.

### Risks

- Script in item text could steal the token. A content-security policy helps. Escaping of item text is unverified.
- iOS may clear the stored token without the home-screen install. Unmeasured.
- Whether a cloud session on the second account reaches the mailbox is unmeasured (`session-messages.md`, "Reach across GitHub accounts").
- The page writer no longer learns of an answer from a comment. The wake is `mail wait`; who runs `mail take` is slice 1's step 3.

### Round 3 changes (host plan and its refuter)

- The Worker reads `skills/waiting-page/page.html` from `stable` at request and caches it, so a page edit needs no deploy and the repo file is the page's one home.
- The Worker writes mail with a GitHub App installation token, so page answers carry a `[bot]` committer that `page_grant.py` can check. Open: the owner creates the App.
- The phone holds a device key (hash on the Worker), pasted by hand: a QR scan reaches Safari, not the home-screen app. A leaked key can still post answers, so it can forge grants; the Worker only stops reading and rewriting mail.
- Address: page answers go to `repo/<owner>-<repo>`. The page writer (the triage lease holder) adds it to its own doorbell with `mail wait --also` and reads it with `mail read --addr`; `own_addrs` is unchanged and no session reads a lease. Landed in PR 4484 (commit 0277420653), after a first design that read the lease at every turn failed review rounds 1 and 2 on cost (about 3 git starts per turn in every session) and false alarms. Known gap: a session whose plain doorbell still runs when it becomes the writer gets exit 2 from `mail wait --also` (note `mail-wait-also-nits`); page mail is still read at the next turn start.
- Needs a GET route for items and Status in slice 2. mailaudit's Worker holds no token and writes no git, so this pattern has not run before.
- Unknown: whether the saved wrangler login works, deploys from cloud or Windows, free-tier limits.

- Owner, 2026-12-06 14:17 CST, typed in the lane's chat: on the Cloudflare Worker, "sure conceptually this is fine i'd say plenty of plannign is still needed and if we pick github/render/cloudflare/home-assistant it wont really matter in terms of the conceptual". Read as: the design is host-independent and the host stays open; no deploy is granted.
- Code and data come from different refs. The page code (`skills/waiting-page/page.html`) is read from `stable`, which moves only on green, so a broken merge never reaches the owner's phone. Items, answers, receipts and the Status JSON are read from the record branch (`roadmap`). The Worker reads each ref; nothing is copied between them.

### The whole loop (round 4 plan, 14:15 CST; refuter verdict revise, 14:20 CST)

Scope widened by the Coordinator at 14:06 CST: this lane owns the page as one loop. The lucidity lane keeps item placement, parked lines and filters; the interface is the store fields `rank`, `group`/`groups`, `holds`, `stops`, `by`, `meta.parked`, `answers/park.*` and the render functions in `page.html`. The data layer is the only boundary.

- One store: the record branch's `waiting/` folder (it already holds the data and the Stop checks read it). Session-written records are written by the page writer. Owner-written records (answers, asks, park, mark read) go to the private mailbox, committed by the GitHub App bot. The Worker merges them by id on read. Departs from the host record's pages ref for items. A write is a commit, so the copy lag (up to 8 h, owner-visible today) and `export_check` go away.
- KEPT: page screen (`page.html`); item guard rules (`question_form.*_hit`), moved to run inside the writer; `page_link_check`; receipts; `--items`, `--parked`, kept-answer logic (`stale_pages.py`); `page_grant` routing.
- REPLACED: data layer (`window.claude.use("db")`, `page.html:3473-3490`) by the same calls over Worker GET and POST, polling about every 30 s (ruling `own-565-a-poll-30s`); the export (`export_page.py`) by a store writer that commits, with a ref-tip check in place of `if_version`; the Send wake by `mail wait`; Undo by a Worker delete of the open mail; the inbox page proof and `page_note` capture by `mail take`; `page_grant` by a mail-and-record-branch reader that counts an answer only when the App bot committed it; the roadmap block by a Status JSON file.
- RETIRED: `export_check` (`hooks/feedback_guard.py`), the page-built stamp and stale-publish guard, the `ArtifactData`/`ArtifactComments` watch, comments and the "Awaiting reply: N" report (Departs from: comments and that report go; the owner's free text uses the Ask box). The per-account links registry stays for other artifacts.
- Slice 0, the loop fix, needs no new host. `feedback_guard.page_problem` (`:974-984`) blocks because `filed_numbers` (`:757-803`) greps the current tree, and the export deletes closed items (`export_page.py` `closed_sightings`, `:715`). Fix: filed means the tree holds n, or a commit since the owner's message touched item n (`git log --name-status`, with `commit^:path` for a delete). A closed item then clears its feedback line with no hand-made `[closed]` mark. Known limit: a closed item the copy never held gets no commit and still loops, unless the export copies it once. Check: remold the existing `page_problem` case, red on a replay of item 398.
- The guard that refuses a session write to `waiting/answers/**` is ruled (`own-565-a-poll-30s`) and not built. The new guard that refuses a hand-made commit to `waiting/` is its one home, with its grounds: commit 2c1a483799 was made by hand.
- `DELETE:` commits are ruled and not followed: `origin/roadmap` has none. The writer applies the rule from slice 4.
- Cost line for the store writer, not pinned yet: one commit and one push per page write; the record branch takes about 50 to 60 commits a day; on a push collision it re-reads the tip and retries. Retry count and cost per write: unmeasured, set in slice 2.

Kind: build
Plan: docs/decisions/page-moves-off-claude-artifacts.md#the-ruling (all)
Home: skills/waiting-page/page.html
