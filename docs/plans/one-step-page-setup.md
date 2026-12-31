# Plan: one-step page setup for every repo

Status: steps 1 to 5, 7 and 8 built. Step 9 proven. Deployed: the live program is Worker version f9dedf1e-2100-4b07-8de2-22c2cceb580e, deployed 15:04 CST Dec 30, 2026, with the files of commit 144fc8dd3b, which holds step 2's Worker code. The page itself is served from `stable`, not from that deploy. Step 6 is part done (its first paste). Steps 10 and 11 not done. Base: origin/main 7b0ede22ac, origin/roadmap 827b0df4f0. Build under step `repo-page-made-by-command` (one command makes a repo's page). Open no second step.

Refuter: refuter (model not recorded), 2026-12-24, revise (run a70401c7ad8ea5a08). It read the first draft, not this text; its changes are in this text.

## Design

Owner's condition (ruling `own-old-page-checks-at-switch`, owner, 2026-12-24 19:26 CST): the old page checks go at the switch only if every repo and session, present and new, makes its page with no effort, in one go.

One Worker, one address and one device key serve every repo in the `swlshiv` org. A repo needs no deploy, key, registry line or act by him.

- **Registry.** A repo is on the page when `waiting/meta/page.json` on its `roadmap` branch has `hosted: true`. That is the only new field. Name and colour stay in `identity`. The mark means "this repo has switched to the hosted page". It is set only at the repo's switch, so claude-settings stays unmarked until then, and a send test before the switch uses a test repo.
- **Repo list.** New route `GET /repos` (device key needed). One GraphQL call with the shared read App lists the org's repos and reads that file from each `roadmap` branch. It returns address, name and colour. A partial reply gets 502, never a short list. Nothing stores the list.
- **Address.** `repo/swlshiv-<name>` maps to `swlshiv/<name>` by rule. `ALLOWED_ADDRS` goes. `STORE_REPOS` stays only for repos outside the org (q_max, whose reach by the shared App is unread).
- **Session address.** The hosted origin is the `hosted-origin` key in `lint/layout.json`. `layout.waiting_page` builds the address for a marked repo of the `swlshiv` account with the default record branch (`hosted_page`). This lands before the switch, so `page_link_check` accepts the hosted link.
- **Cost of the mark read.** One `git show` of the mark on the fetched record branch, per root per process, stopped only on a hang. No fetch; only the hang stop's temp files are written. An unread mark gives no hosted address, and today's answer stays. Each `swlshiv` repo with the default record branch pays it at session start and at turn start only when a behind or freshness-unknown line is about to print, in a merge that changes `page.html`, and in the guard and Stop checks that read the page's address.
- **Setup, in `store_write.py`.** No new script. A missing record branch starts from an empty tip; a failed fetch stays an error. The first write also sets `meta/page`. Triage start and the store writer's first item both run it. No timer.
  - Already set up: no-op.
  - Live artifact page: always refuses, and names the roll-out way (step 10: the freeze, then the last export, which sets the mark).
  - Setup alone: `store_write.py --branch roadmap --setup`. Triage start runs it. A first write also sets up, and passes 40 zeros as `--tip` when there is no branch.
  - Custom `record-branch`, or an old origin (`shivinate7/<repo>` checkout): refuses and names the fix. `/repos` reads only `roadmap`.
  - Gives up: setup makes no `scaffold.py` skeleton (project-ops still does). No first `status.json`; the Worker reads a missing file as "none yet".
- **Apps.** The mailbox App writes mail only. The shared read App reads views, status and mockups, public and private. No view copies in the mailbox repo: they lag, and each write adds a push.
- **Phone.** One Home Screen icon, one paste. Tapping the repo name opens the list; the page reopens the last repo. Drafts, asks and other stored items get a per-repo key. Today only `waiting.sent.<addr>` does.
- **Cloud sessions.** A cloud session needs write access to `swlshiv/session-mailbox`. The session-start line (`mail_line`, `hooks/session_start.sh`) says to add it, "else ask the owner". Widening the line to every swlshiv origin spreads that ask to each new repo. Step 9 proves the access in a real cloud session of a new repo; if it cannot, the access act per new cloud repo is named as his act.

## Order of work (tests red first, `test-practices`)

degen switched before claude-settings, as the test, on Dec 27, 2026, with its own plan `docs/plans/degen-page-switch.md` (the page-move decision, "Order of the switches"). So its switch was part of step 6, not of step 10.

1. **Probe, on his Mac, read-only.** Done (owner, 2026-12-24 19:48 CST). The App is installed on all repositories of the swlshiv account: 18 of them. It read the contents of two private repos (HTTP 200). Its key file is PKCS#1 (`BEGIN RSA PRIVATE KEY`). The paste held no app id or installation id; both are still unread.
2. **Worker** (`host/core.mjs`, `wrangler.toml`, `host/README.md`). Red in `core.test.mjs`:
   - an org repo in no list serves `/state`; another owner's address gets 400 with no GitHub call;
   - `/repos` with no key gets 401; an unmarked repo is absent; a partial reply gets 502;
   - store reads use the read App's token; mail uses the mailbox App's;
   - a missing status file reads as "none yet".
3. **Layout** (`lint/layout.json`, `layout.waiting_page`). Done.
4. **Old checks skip a hosted repo** (`stale_pages.py` `session_line`). Done: a hosted repo prints no "behind" line, no "freshness unknown" line and no republish ask.
5. **Page** (`page.html`, `tests/page.test.mjs`). Built: docs/design/page-repo-list.html. Red: a draft in repo A is absent in repo B; the list switches repo; the last repo reopens; an unmarked repo shows no Send. Each screen gets a verdict per size and theme (skill `design-review`).
6. **First deploy and claude-settings' switch** (slices 1 to 3 of decision `page-moves-off-claude-artifacts`, each under its own grant). Slice 3 lifts the record-branch refusal that step 7 needs. The command we give him converts the App key first with `openssl pkcs8 -topk8 -nocrypt`, because the Worker refuses PKCS#1 (`PKCS1_FIX`, `host/core.mjs`), then puts it in as a secret. Part 1, done at 11:23 CST Dec 25, 2026: his one combined command deployed commit cfa6f660 and set the three `READ_` secrets. Part 2: the second deploy is done (16:12 CST Dec 27, 2026, commit 5c46078c), and a third, which streams `GET /status`, is done (15:04 CST Dec 30, 2026, commit 144fc8dd3b). The switch waits for his word (switch plan, His acts).
7. **Setup** (`store_write.py`, `test_store_write.py`). Red on a bare origin: no branch; branch with no `waiting/`; already set up; lease held by another session; custom `record-branch`; live artifact page; old origin.
8. **Cloud mail.** The line is built (PR 5852). Widen `mail_line` to any swlshiv origin; merge rights stay as they are. Red: an unlisted org origin prints the line. The line adds only mailbox access and the plain `mail wait`; `skills/waiting-page/SKILL.md` already tells a page writer to read its repo's mail.
9. **Proof of his condition.** Proven: a new private repo's page took a Send at 23:42:45 CST Dec 30, 2026, which reached its cloud session, with no other act of the owner. That session added `swlshiv/session-mailbox` itself (`add_repo`). Its brief told it to, so whether the session-start line alone leads a session to add it is unchecked. Both proof repos are deleted.
10. **Roll-out.** Repos with no page run setup. Repos with an artifact page (banchi, mailaudit, home; q_max not checked) freeze the old Send, take the last export, move open mockups to the design folder with one file per option, each with its commit (`docs/plans/degen-page-switch.md`, "What the switch showed"), then run setup. Done: `/repos` lists each; open-item counts match.
11. **Retire old checks** after the last artifact page switches, not at claude-settings' own switch. Departs from: ruling `own-old-page-checks-at-switch` (card 1351) and decision `page-moves-off-claude-artifacts` slice 3, which retire them at the switch. Reason: the old checks are shared hooks; removing them at claude-settings' switch would uncover the other repos still on artifact pages.

In the first pull request, rewrite decision `page-moves-off-claude-artifacts` in place: slices 3 and 4, its device-key sentence, and its open questions Q2, Q4 and Q8.

## Owner's answers and open questions

- owner, 2026-12-24 19:44 CST: one key, pasted once per device, opens every repo's page (ruling `own-one-page-key-all-repos`, card 1386), and the page may hold the shared read-only App's key (ruling `own-page-holds-shared-read-key`, card 1387).
- Open: one grant for step 10, the roll-out to all repos, future ones included, in place of one per repo. Recommend yes.
- Open: q_max, on the `compassdc` account, outside the org. Whether the shared App reaches it is unread. Its page needs a read App there and one config line, which is one deploy; until then "every repo" is not fully true. Recommend leaving it; ask whether step 11 may wait for it.
- Granted (15:38 CST Dec 27, 2026; words in decision `page-moves-off-claude-artifacts`, "Order of the switches"): the reword of the Relayed Grant entry (Q3), the second deploy, which he pastes, and degen's switch as the test.
- Still his: each deploy after the second; the grant for each other repo's roll-out; the open questions above. No roll-out but degen's is granted. His one command, step 6's first part, ran at 11:23 CST Dec 25, 2026 (the App key converted and put in as a secret).

## Risks

- One leaked key reaches every repo's page, private ones included. It could already forge answers for its own repo.
- The read App's key sits in Cloudflare and reads all his org code. It cannot write.
- Who refreshes `status.json` is unpinned. Slice 3 of the decision must settle it, or each new repo's Status tab goes stale.
- A fork shares its origin's address, so its own page is not covered. Gap; not designed here.
- Unmeasured: Worker CPU for `/repos`; mailbox reach from his second GitHub account.
