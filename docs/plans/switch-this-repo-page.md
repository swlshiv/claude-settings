# Plan: switch claude-settings' waiting page to the hosted page

Status: plan only. No step is built. Base: origin/main 71056e754d, written 2026-12-25 06:56 CST. This plan carries out slice 3 of decision `page-moves-off-claude-artifacts` (the page-move decision). Code claims come from a read at cfa6f660b7; line numbers are from that commit. Claims not re-read on this base are marked unread.

## Rulings that bind

Each ruling is stated once. Times come from the sources; "time not in the sources read" marks the rest.

- owner, 2026-12-24 19:26 CST: the old page checks stay until every repo and session, present and new, can make its page in one easy step (Q4, page item 1351). Nothing retires at this switch.
- owner, 2026-12-24 19:44 CST: one device key opens every repo's page, private repos included (page item 1386).
- owner, time not in the sources read: one live Send per repo at any time.
- owner, time not in the sources read: a mail answer is no grant until he types the Q3 reword (ruling own-1102-a). Q3 is the reword of the Relayed Grant entry in `settings.json`. Only his typed words may change that entry.
- owner, time not in the sources read: each deploy is his command. Each later deploy needs its own grant. He runs it.
- owner, time not in the sources read: triage is the page writer, and the only session that pushes the record branch (rule `roadmap-one-writer`).
- owner, time not in the sources read: no answer he saved on the old page may be lost, and no act may need him twice.

## Premises

- The deployed program (commit ba5bd1e47) has no mark-based sends, no `SEND_ONLY_ADDRS`, no `READ_` names and no `/repos`. Main has them. The switch needs a deploy. Read.
- With `SEND_ONLY_ADDRS = "*"`, a repo sends only when its record-branch mark is `hosted: true` (`takesSends`, `skills/waiting-page/host/core.mjs`, line 281). A deploy with `*` opens no Send. Read.
- The old page's `noSends()` reads only `feed.takesSends` (`skills/waiting-page/page.html`, line 1932). It does not read the page's own mark. Build step A1 changes that. Read.
- Setting `hosted: true` in the old page's `meta/page` freezes the old Send. The export then carries the answers, the mark and the view in one commit. Its push opens the new Send. Read.
- The test address is mapped to claude-settings' store by `STORE_REPOS`. Under `*` it would inherit the mark. Build step A4 drops `STORE_REPOS`, so the test address gets no send. Read.
- An exported answer's commit has no `Mail:` line. So `page_grant.py --mail` cannot count it. Only `--fetched` on the old page can. Build step A3 sets that rule. Read.
- The old checks do not go quiet at this switch. `export_check` (`hooks/feedback_guard.py`, line 2000) blocks triage's Stop after any ArtifactData write to the old page, until a newer commit on origin touches `waiting/`. Build steps A2 and A5 change this. Read.
- `check_branch` (`skills/waiting-page/store_write.py`, line 143) refuses the record branch. `capture` and `uncapture` call it too. Build step A2 changes it. Read.
- Measured by the planner: 12 open items, none with designs. Open pictured items do not block the switch.
- Unknown: his phone holds the device key, and its icon reopens the last repo's address. Only his own use shows it.

## (a) Build now, no effect until the switch

Order: A1, then A4, since both edit `skills/waiting-page/tests/page.test.mjs`. A2 and A3 can run in parallel. A5 waits for A2. Each change writes its red test first, then merges on its own green run.

### A1, old page freeze

- Files: `skills/waiting-page/page.html`, `skills/waiting-page/tests/page.test.mjs`.
- Red first:
  - On the old page, `meta/page.hosted: true` hides Send, Ask, Undo and Reply. It blocks Ctrl+Enter and shows "This page moved" with the new link.
  - With no mark, or `hosted: false`, the old page still sends. (control)
  - The same mark on the hosted page does not freeze it. (control)
  - A bare link with the test address stored opens the Worker's default address.
- After the merge, triage republishes the old page by its normal routine.
- Done state: not built.

### A2, store writer takes over

- Files: `skills/waiting-page/store_write.py`, `skills/waiting-page/export_page.py`, `skills/waiting-page/test_store_write.py`, `skills/waiting-page/test_export_page.py`, `hooks/guard_waiting_raw.py` (remedy text), `hooks/test_guard_waiting_raw.py`, `hooks/feedback_guard.py` (`export_check`) and its test file (name unread).
- Red first:
  - The record branch is accepted only when its fetched mark holds the key `hosted`, true or false. `false` must pass, or the way back cannot take mail. An unmarked repo and the default branch still refuse.
  - `mail take` works on a marked record branch.
  - `export_page.py` refuses the waiting page once origin's mark is true. `--rebuild`, `--merge` and the other artifacts still run.
  - An export deletes each answer that git holds for an open item the page no longer lists. An answer the page still lists stays.
  - `--status <file>` commits `waiting/status.json`, alone or with writes. It makes no commit when only `builtAt` changed.
  - `export_check` skips a repo whose origin mark is true. With the mark false, it still blocks.
  - A store write sets `hosted` to true or false on the record branch's `meta/page`, and refuses any other value. This case is new here. The way back needs it, and the sources name no other way to set the mark.
- Done state: not built.

### A3, old answers stay honest

- Files: `skills/waiting-page/page_grant.py`, `skills/waiting-page/test_page_grant.py`.
- Rule: in a marked repo, `--fetched` counts an answer unless git holds a different answer for that item, or git once held this answer and it is gone now. When git never held the answer, it is judged against git's item (`judge_answer`).
- Red first:
  - An answer changed on the new page: `--fetched` does not count the old one.
  - An answer withdrawn after git held it: not counted.
  - An answer git never held: counted, judged against git's item.
- Cost: one fetch and one `git show`, marked repos only. No new process.
- Done state: not built.

### A4, deploy settings

- Files: `skills/waiting-page/host/wrangler.toml`, `skills/waiting-page/host/README.md`, `skills/waiting-page/host/core.test.mjs` (near line 3019), `skills/waiting-page/tests/page.test.mjs` (near lines 19972 to 20012).
- Settings: `SEND_ONLY_ADDRS = "*"`, `ALLOWED_ADDRS = "repo/swlshiv-claude-settings"`, no `STORE_REPOS` entry for the test address.
- The three `READ_` names are secrets set by his paste. They are not `wrangler.toml` entries. Pick: this plan follows the paste correction, not the planner's "both READ_ ids" in the file.
- Red first: under the committed file, an unmarked claude-settings refuses sends, a marked one sends, and the test address gets no send.
- Done state: not built.

### A5, words and triage's routine

- Files: `skills/waiting-page/SKILL.md`, `skills/waiting-page/reference/routing-and-sessions.md`, `skills/waiting-page/reference/republish.md`, `skills/waiting-page/reference/repo-pages.md`, `skills/waiting-page/reference/copies-and-accounts.md`, `skills/waiting-page/reference/designs.md`, `skills/project-ops/templates/brief-triage.md`, `skills/roadmap/SKILL.md`, `docs/decisions/page-moves-off-claude-artifacts.md`.
- Keep both paths, hosted and artifact. Four other repos still use the artifact path.
- Changes:
  - A writer writes no `woke` on a hosted repo (`SKILL.md`, the `woke` rule, line 418).
  - A hosted repo's writer address comes from the triage lease, not `ArtifactData get meta/page`. That read beats the lease (`SKILL.md` lines 277 to 278; `lint/report_guard.py` lines 3043 to 3045).
  - Triage's routine runs `roadmap build --status-json` to a scratch path, then `store_write.py --status` commits it.
- Facts for the builder, from the planner's read: `stale_pages.py --close-batch` already prints the `{"writes": [...]}` shape that `store_write.py` reads. `--unread` wants four list files, not the store folder. The hosted path uses the lines `store_write.py` prints.
- Red first: no test is named in the sources. The builder names one before the edit.
- Done state: not built.

## A6, Relayed Grant reads the mailbox (built after his typed message)

- Files: `settings.json` (the Relayed Grant entry, only on his typed words), `hooks/test_auto_mode_allow.py` (pins that entry, near line 529), `skills/waiting-page/page_grant.py` (`NO_GRANT_YET`, the quoted command), `skills/waiting-page/test_page_grant.py`, and a new decision `relayed-grant-read-from-page`.
- Red first: the entry does not quote the `--mail` command.
- Proposed reword, for him to type: the answer is one "this session fetched itself with ArtifactData into an empty folder and checked with `--fetched`, **or one `page_grant.py --mail` read from the mailbox and the record branch**", with the `--mail` command quoted. All else in the entry stays.
- Done state: not built.

## (b) The switch

### Gate

1. A1 to A5 are on stable.
2. The owner rules on the open item "Store writer checks" below.

### His acts, one message and one paste

1. The first paste, given at 06:46 CST Dec 25, 2026. It deploys the program, then sets the three `READ_` secrets in one `wrangler secret bulk` call, so the settings are never half set. `SEND_ONLY_ADDRS` is still the test address. Whether he has run it: unread.
2. One typed message, sent once after A1 to A5 are on stable. It names three acts: the Q3 reword (text in A6), the second deploy, and the switch.
3. The second deploy, a paste he runs from a clean checkout at a named commit. It carries A4's settings. The switch needs this one more deploy. Until the mark is set, it opens no Send for claude-settings.

### Session steps, before triage starts

4. Build A6 from his typed words. Merge it, and wait for stable. It must be on stable before step 7.
5. Check the deploy with no key: `GET /` names claude-settings, and `/state` gives 401. He opens the icon: questions show, and no Send is offered.
6. Throwaway send test. If a marked throwaway repo can be made with no act by him (unread), a session sends one real answer through it before step 7. If it cannot, the first real send is untested before the switch. Risks names it.

### Triage, one sitting, in this order

7. Route every unread answer. Start the doorbell with `--also repo/swlshiv-claude-settings`.
8. Write a fresh `status.json` to a scratch path, outside the record worktree. Commit it with `store_write.py --status <scratch file>`.
9. `ArtifactData update meta/page {hosted: true}` on the old page. Old Send off. From here, neither page sends until step 11.
10. Wait 10 seconds. List all six collections, read the page file, and run `export_page.py --from-session`. It commits locally and does not push.
11. Check the local commit both ways:
    - The mark is in `meta/page.json` and `view.json`.
    - Every listed answer is in it with the same `at`.
    - Every answer git holds for an open item the page no longer lists is removed.

    Then list the old answers again. If any changed since step 10, run step 10 again. Then push. New Send on. An open page shows it at its next 30-second poll.
12. After the push, list the old answers once more. An answer new since step 11 is a risk. See Risks.
13. He sends one real answer and opens the Status tab. Triage runs `mail take --store-branch roadmap`. Then `page_grant.py --mail` must print `counted`, with no "no grant yet" line.

Two live Sends cannot overlap, except in an old tab still running pre-A1 code.

### Failure before the push (steps 9 to 11)

Set `hosted: false` on the old page. Its Send returns. Then list and export again, so a `hosted: false` commit sits on top of the local one. Triage makes no push from its record worktree before that. Nothing else changes.

### Way back (after the push, if the new page fails)

W1. `store_write.py` sets `hosted: false` on the record branch. The new Send goes off. If GitHub is down, this cannot land. Pick: both Sends stay off until it lands. Do not run W4 first. The cost is no Send during the outage.
W2. Wait one poll (30 seconds). Take every open page mail into git (`mail take`).
W3. Take and route every mail answer from git first, because `--mail` does not read the mark. Then copy every collection except `answers` to the old page, in one ArtifactData batch. Sessions never write `answers/` (`skills/waiting-page/SKILL.md`, "Never write `answers/`").
W4. Set `hosted: false` on the old page. The old Send goes on.
W5. List and export again, so a `hosted: false` commit sits on top. Then push from triage's record worktree.

## (c) What waits

- Set `AGE_FROM` (`skills/waiting-page/page.html`, near line 2689) to the real switch time. One-line PR, no deploy. It holds 2026-12-25 06:00 UTC until then.
- Empty the old page's answers. Departs from: decision slice 3 said to empty them at the switch. This plan's choice, not a ruling: empty them after the switch, once no answer there is still needed as a grant.
- Retire `export_page.py`, `export_check`, the stale-publish guard and the comments, after the last repo switches (Q4).
- `page_link_check` goes silent at the switch, because it matches claude.ai links only. Q4 does not list it. It needs a decision: retire it, or re-point it at the hosted address.
- One-step setup for the other repos (`docs/plans/one-step-page-setup.md`), q_max, and chat keys.

## Risks

- Words typed on the old page but not sent stay in that browser. Tell him to send or drop them before step 9.
- An old tab with pre-A1 code can still send after step 9. Whether a republish reloads open tabs is unread. Step 13 catches a problem only if someone looks. Repeat step 12 the next day.
- An answer sent from an old tab after the push reaches the old page but not git. A2 refuses that export once origin's mark is true, and no route to git is built. He may need to send it again on the new page. Unmeasured how often.
- Between the first paste's deploy and its secret call, the program has no key. The gap is short. Unmeasured.
- Worker CPU: `/status` hashes 5.9 MB against the free plan's 10 ms CPU limit. Unmeasured. Step 13 tests it once.
- After each store write, triage's record worktree is behind. Triage pulls before its next roadmap push.
- Five answers in git are for open items. All five match their item's `lastAnswer`. Whether the live page still lists them is unknown. Step 11 decides from the live list.
- Without the throwaway test (step 6), no send is tested before the switch.
- His phone: whether it holds the device key and reopens the right repo (premise above).

## Open items

- Store writer checks. The note `docs/notes/switch-safeguards-plan.md` on branch `page-mail-timing-brief` lists checks that do not run on a store write. They are the label check (`option-labels-match-chat`), `mockup-home`, the future-time check, and the item and reply reviews. It also lists `page_link_check`, `page-item-design`, and `_proves` with `report_guard`. No build step here ports them. The switch waits for the owner's ruling on them. The note recommends porting the four store-writer checks before the switch, and re-pointing `page_link_check`.
- The late-answer case in Risks. It needs the owner's choice: accept a re-send on the new page, or allow one export after the push.

## Unread, unmeasured, unreconciled

- Read App id and installation id: unread. `gh api orgs/swlshiv/installations` on his Mac, scope unread. The paste's three secrets need them.
- Whether the first paste has run: unread.
- A throwaway marked repo with no act by him: unread.
- Worker CPU on the 5.9 MB status and the 1.2 MB view: unmeasured.
- Whether a republish reloads open tabs: unread.
- Whether his phone holds the device key: unknown.
- Line numbers and symbols: from cfa6f660b7. Spot checks at 71056e754d matched the names. Lines not re-read.
- Q3 wording: the note in `page-mail-timing-brief` words it differently. This plan uses the text in A6. He types the final text.
- `READ_` names: the planner's A4 put them in `wrangler.toml`. The paste correction makes them secrets. This plan follows the correction.

## The three weakest premises

1. His phone is ready: the icon holds the key and opens the bare address. Only his own use shows it.
2. The Worker stays inside 10 ms on the real 5.9 MB status and 1.2 MB view. Never measured.
3. No old tab sends after the freeze. Whether a republish reloads open tabs is unread.
