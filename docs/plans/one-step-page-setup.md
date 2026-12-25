# Plan: one-step page setup for every repo

Status: plan only, nothing built. Base: origin/main 7b0ede22ac, origin/roadmap 827b0df4f0. Build under step `repo-page-made-by-command` (one command makes a repo's page). Open no second step.

## Design

Owner's condition (ruling `own-old-page-checks-at-switch`, owner, 2026-12-24 19:26 CST): the old page checks go at the switch only if every repo and session, present and new, makes its page with no effort, in one go.

One Worker, one address and one device key serve every repo in the `swlshiv` org. A repo needs no deploy, key, registry line or act by him.

- **Registry.** A repo is on the page when `waiting/meta/page.json` on its `roadmap` branch has `hosted: true`. That is the only new field. Name and colour stay in `identity`.
- **Repo list.** New route `GET /repos` (device key needed). One GraphQL call with the shared read App lists the org's repos and reads that file from each `roadmap` branch. It returns address, name and colour. A partial reply gets 502, never a short list. Nothing stores the list.
- **Address.** `repo/swlshiv-<name>` maps to `swlshiv/<name>` by rule. `ALLOWED_ADDRS` goes. `STORE_REPOS` stays only for repos outside the org (q_max).
- **Session address.** The hosted origin is one key in `lint/layout.json`. `layout.waiting_page` builds the address for a marked repo. This lands before the switch, so `page_link_check` accepts the hosted link.
- **Cost of the mark read.** `layout.waiting_page` reads the mark from the record branch: one git process per call, from the turn-start and Stop hooks. It writes no file. An unfetched branch reads as unknown, never as "no page".
- **Setup, in `store_write.py`.** No new script. A missing record branch starts from an empty tip; a failed fetch stays an error. The first write also sets `meta/page`. Triage start and the store writer's first item both run it. No timer.
  - Already set up: no-op.
  - Live artifact page: refuses unless its export is passed.
  - Custom `record-branch`, or an old origin (`shivinate7/<repo>` checkout): refuses and names the fix. `/repos` reads only `roadmap`.
  - Gives up: setup makes no `scaffold.py` skeleton (project-ops still does). No first `status.json`; the Worker reads a missing file as "none yet".
- **Apps.** The mailbox App writes mail only. The shared read App reads views, status and mockups, public and private. No view copies in the mailbox repo: they lag, and each write adds a push.
- **Phone.** One Home Screen icon, one paste. Tapping the repo name opens the list; the page reopens the last repo. Drafts, asks and other stored items get a per-repo key. Today only `waiting.sent.<addr>` does.
- **Cloud sessions.** A cloud session needs write access to `swlshiv/session-mailbox`. The session-start line (`mail_line`, `hooks/session_start.sh`) says to add it, "else ask the owner". Widening the line to every swlshiv origin spreads that ask to each new repo. Step 8 proves the access; if it cannot, the access act per new cloud repo is named as his act.

## Order of work (tests red first, `test-practices`)

1. **Probe, on his Mac, read-only.** Read the shared read App's Contents permission and repository selection. Read one private repo's file with its token. Done: 200, Contents read, selection "all". If not, he changes that App on GitHub once.
2. **Worker** (`host/core.mjs`, `wrangler.toml`, `host/README.md`). Red in `core.test.mjs`:
   - an org repo in no list serves `/state`; another owner's address gets 400 with no GitHub call;
   - `/repos` with no key gets 401; an unmarked repo is absent; a partial reply gets 502;
   - store reads use the read App's token; mail uses the mailbox App's;
   - a missing status file reads as "none yet".
3. **Layout** (`lint/layout.json`, `layout.waiting_page`). Red: a marked repo gets its hosted address; an unfetched branch reads unknown; one git process per call, no file written.
4. **Old checks skip a hosted repo** (`stale_pages.py` `session_line`, `turn_line`, `hooks/local_time.py`). Red: a hosted repo prints no "behind" line and no republish of the frozen page.
5. **Page** (`page.html`, `tests/page.test.mjs`). Red: a draft in repo A is absent in repo B; the list switches repo; the last repo reopens; an unmarked repo shows no Send. Each screen gets a verdict per size and theme (skill `design-review`).
6. **First deploy and claude-settings' switch** (slices 1 to 3 of decision `page-moves-off-claude-artifacts`, each under its own grant). Slice 3 lifts the record-branch refusal that step 7 needs.
7. **Setup** (`store_write.py`, `test_store_write.py`). Red on a bare origin: no branch; branch with no `waiting/`; already set up; lease held by another session; custom `record-branch`; live artifact page; old origin.
8. **Cloud mail.** Widen `mail_line` to any swlshiv origin; merge rights stay as they are. Red: an unlisted org origin prints the line. The line adds only mailbox access and the plain `mail wait`; `skills/waiting-page/SKILL.md` already tells a page writer to read its repo's mail.
9. **Proof of his condition.** One new private test repo, one session there. Done: it appears on the phone, a Send returns to the session, and no deploy, key or act by him was needed.
10. **Roll-out.** Repos with no page run setup. Repos with an artifact page (banchi, mailaudit, degen, home; q_max not checked) freeze the old Send, take the last export, move open mockups to the design folder, then run setup. Done: `/repos` lists each; open-item counts match.
11. **Retire old checks**, only after the last artifact page switches. They are shared hooks; removing them at claude-settings' switch would uncover the other four repos.

In the first pull request, rewrite decision `page-moves-off-claude-artifacts` in place: slice 4, its device-key sentence, and its open questions Q2 and Q8.

## Open with the owner (asked 19:42 CST Dec 24, 2026)

1. **One device key for all repos, private ones included?** Recommend yes. Departs from: decision `page-moves-off-claude-artifacts`, slice 4 ("each repo gets its own device key"). Waits on it: the key case in step 2, the key paste in step 5, and that record sentence. Steps 1, 3 and 4 do not wait. A key per repo means a hand act per repo, which breaks his condition.
2. **May the page hold the shared read App's key?** Recommend yes. Otherwise he makes a new read App. Waits on it: the deploy in step 6 and live private reads. Step 1 runs from his Mac and does not wait.
3. **One grant for the roll-out** to all repos, future ones included, in place of a grant per repo. Recommend yes. Waits on it: step 10.
   **q_max**, outside the org: its page needs a read App on `compassdc` and one config line, which is one deploy. Until then "every repo" is not fully true. Recommend leaving it for later. Ask whether step 11 may wait for it. Waits on it: step 11 only.

## Risks

- One leaked key reaches every repo's page, private ones included. It could already forge answers for its own repo.
- The read App's key sits in Cloudflare and reads all his org code. It cannot write.
- Who refreshes `status.json` is unpinned. Slice 3 of the decision must settle it, or each new repo's Status tab goes stale.
- With no session in a repo, an answer waits for the next one.
- A fork shares its origin's address, so its own page is not covered. Gap; not designed here.
- Unmeasured: Worker CPU for `/repos`; mailbox reach from his second GitHub account.
