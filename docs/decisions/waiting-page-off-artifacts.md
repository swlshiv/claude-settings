# The waiting page moves off Claude artifacts

## The ruling

Status: proposed. Q1, Q2, Q3 and probe 0 wait on the owner. The plan stands only as far as the owner has picked.

Owner, 2026-12-06 12:52 CST, typed in the Coordinator's chat: "is it time to graduate off of claude artifacts then for the page itself and move somewehre more durable (it would kill the need for all this account swapping bullshit too frankly, i lean strongly towards having it, especially now that i've learned about stuff like agentaiton that can wake a claude session -- go send a full two rounds of plan and refute on how to move off claude artifact pages)". At 13:23 CST he moved the work to the lane `off-artifacts`.

Why: each Claude account sees only its own artifacts, so a switch of account breaks the page links (decision `waiting-data-in-repo`, ruling own-page-urls-list-per-repo). A 4.7 MB designs block emptied the designs and the Status tab at a republish (step `designs-pruned-at-republish`) and broke the read-before-publish rule.

### The design

- The page code (`skills/waiting-page/page.html`) is served by GitHub Pages. The page's data and the owner's answers live in the private repo `swlshiv/session-mailbox`.
- Send writes the answer as one mail file, `mail/<address>/<id>.md` on the `mail` branch, with the Contents API. The existing `mail wait` then wakes the session. No change to `mail wait`.
- The address is the repo base address `pc/<host>/<owner>-<repo>`, which `own_addrs` already reads (`hooks/mail.py`). It is not a per-item address: a dead session's address is invisible to `open_messages`.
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

### Cost line

- Doorbell: processes 1, interval 30 s, reads per hour 120, files written 1 (lock). Word for word as today.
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
- Address: page answers go to a host-less address added once in `own_addrs`, read only by the page writer (the triage lease holder), because a host-bearing address wakes one machine and a repo-wide address wakes and races every session.
- Needs a GET route for items and Status in slice 2. mailaudit's Worker holds no token and writes no git, so this pattern has not run before.
- Unknown: whether the saved wrangler login works, deploys from cloud or Windows, free-tier limits.

Kind: build
Plan: docs/decisions/waiting-page-off-artifacts.md#the-ruling (all)
Home: skills/waiting-page/page.html
