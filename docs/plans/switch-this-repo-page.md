# Plan: switch claude-settings' waiting page to the hosted page

Status (read from GitHub 2026-12-27 15:54 CST): A1 is merged as pull request 5895 (11:43 CST, commit 0ea7d39c9). A2 is merged as pull request 5897 (12:22 CST, commit 3cfff2d7d). A3 is merged as pull request 5894 (commit 59f14c905). A4 is merged as pull request 5900 (commit a9ffa8248). The page check that reads the store in git is merged as pull request 5902 (commit 8e31a23dd). A5 is merged as pull request 5903 (15:21 CST), and A7 as pull requests 5928, 5945 and 5955 (all merged by 20:34 CST). A6 is built on lane/relayed-grant-mail (2026-12-27). The switch is not done. Base: origin/main a9ffa8248, merged into lane/hosted-page-words on 2026-12-26. This plan carries out slice 3 of decision `page-moves-off-claude-artifacts` (the page-move decision). Code claims come from a read at cfa6f660b7; line numbers are from that commit. Claims not re-read on this base are marked unread.

Refuter: refuter (model not recorded), 2026-12-25, revise (run ada63a01aa4fb48af). It read the first draft, not this text; its changes are in this text.

A child repo switches before claude-settings (owner, 14:27 CST Dec 27, 2026; the page-move decision, "Order of the switches"). The steps below are claude-settings' own and run after that test.

## Rulings that bind

The page-move decision holds the first three in full.

- Owner, 2026-12-24 19:26 CST, page item 1351 (Q4): the old page checks stay until every repo can make its page in one easy step. Nothing retires at this switch.
- Owner, 2026-12-24 19:44 CST, page item 1386: one device key opens every repo's page.
- Owner, 2026-12-25 00:38 CST, page item 1392: the deploy grant covers the test page only. A redeploy is his command, and this switch keeps its own grant.
- Ruling `own-1102-a` (Q3): a mail answer is a grant only by the Relayed Grant entry in `settings.json`. He approved the reword, shown to him in full, on 2026-12-27, 15:38 CST (decision `relayed-grant-read-from-page`). Only his typed words may change that entry.
- Slice 3 of the page-move decision: one live Send per repo at any time.
- Rule `roadmap-one-writer`: triage is the only session that pushes the record branch.

This plan's own aim, not a ruling: no answer he saved on the old page is lost, and no act needs him twice.

## Premises

- The deployed program (Worker version f7305fbc-480e-4a71-9789-ad1237690e9d, deployed by the owner 00:29 CST Dec 31, 2026, files of commit 65b4569739cfdd26d817197bc35e6fe356c178cd) has the mark-based sends (`takesSends`), `SEND_ONLY_ADDRS`, `/repos`, the streamed `GET /status` and `GET /live`. Its three `READ_` names are set. Before it, the program of commit 5c46078c (deployed 16:12 CST Dec 27, 2026) did not stream `GET /status`. Read. The CPU figures of the Dec 30 program are under "Live test" below. The first minute of the Dec 31 program is in docs/plans/status-tab-live.md, "Risks". Measured.
- With `SEND_ONLY_ADDRS = "*"`, a repo sends only when its record-branch mark is `hosted: true` (`takesSends`, `skills/waiting-page/host/core.mjs`, line 281). A deploy with `*` opens no Send. Read.
- The old page's `noSends()` reads only `feed.takesSends` (`skills/waiting-page/page.html`, line 1932). It does not read the page's own mark. Build step A1 changes that. Read.
- Setting `hosted: true` in the old page's `meta/page` freezes the old Send. The export then carries the answers, the mark and the view in one commit. Its push opens the new Send. Read.
- The test address is mapped to claude-settings' store by `STORE_REPOS`. Under `*` it would inherit the mark. Build step A4 drops `STORE_REPOS`, so the test address gets no send. Read.
- An exported answer's commit has no `Mail:` line. So `page_grant.py --mail` cannot count it. Only `--fetched` on the old page can. Build step A3 sets that rule. Read.
- The old checks do not go quiet at this switch. `export_check` (`hooks/feedback_guard.py`, line 2000) blocks triage's Stop after any ArtifactData write to the old page, until a newer commit on origin touches `waiting/`. Build steps A2 and A5 change this. Read.
- `check_branch` (`skills/waiting-page/store_write.py`, line 143) refuses the record branch. `capture` and `uncapture` call it too. Build step A2 changes it. Read.
- Measured 2026-12-25: 12 open items, none with designs. Open pictured items do not block the switch.
- Unknown: his phone holds the device key, and its icon reopens the last repo's address. Only his own use shows it.

## (a) Build now, no effect until the switch

Order: A1, then A4, since both edit `skills/waiting-page/tests/page.test.mjs`. A2 and A3 can run in parallel. A5 waits for A2. Each change writes its red test first, then merges on its own green run.

### A1, old page freeze

- Files: `skills/waiting-page/page.html`, `skills/waiting-page/tests/page.test.mjs`.
- Red first:
  - On the old page, `meta/page.hosted: true` hides Send, Ask, Undo and Reply. It blocks Ctrl+Enter and shows "This page has moved. You can only read it." with a link to the new page. The link names the repo (`/?addr=repo/swlshiv-claude-settings`). Mockup: `docs/design/old-page-moved.html`, on branch `lane/old-page-can-freeze`.
  - With no mark, or `hosted: false`, the old page still sends. (control)
  - The same mark on the hosted page does not freeze it. (control)
  - A bare link with a stored address that the Worker refuses opens the Worker's default address. The test address is not one of these: the Worker takes every address of the org.
  - Send waits until the mark is read, so a failed read never writes to the old store. An unmarked repo sends again once the read works.
  - An option he picked and never sent shows as "Not sent:" with its name.
- After the merge, triage republishes the old page by its normal routine.
- Done state: merged as pull request 5895, commit 0ea7d39c9 (11:43 CST Dec 25, 2026).

### A2, store writer takes over

- Files: `skills/waiting-page/store_write.py`, `skills/waiting-page/export_page.py`, `skills/waiting-page/test_store_write.py`, `skills/waiting-page/test_export_page.py`, `hooks/guard_waiting_raw.py` (remedy text), `hooks/test_guard_waiting_raw.py`, `hooks/feedback_guard.py` (`export_check`) and its test file (name unread).
- Red first:
  - The record branch is accepted only when its fetched mark holds the key `hosted`, true or false. `false` must pass, or the way back cannot take mail. An unmarked repo and the default branch still refuse.
  - `mail take` works on a marked record branch.
  - `export_page.py` refuses the waiting page once origin's mark is true. `--rebuild`, `--merge` and the other artifacts still run.
  - An export deletes each answer that git holds for an open item the page no longer lists. An answer the page still lists stays.
  - `--status <file>` commits `waiting/status.json`, alone or with writes. It makes no commit when only `builtAt` changed.
  - `export_check` skips a repo whose origin mark is true. With the mark false, it still blocks.
- Done state: merged as pull request 5897, commit 3cfff2d7d (12:22 CST Dec 25, 2026).

### A3, old answers stay honest

- Files: `skills/waiting-page/page_grant.py`, `skills/waiting-page/test_page_grant.py`.
- Rule: in a marked repo, `--fetched` counts an answer unless git holds a different answer for that item, or git once held this answer and it is gone now. When git never held the answer, it is judged against git's item (`judge_answer`).
- Red first:
  - An answer changed on the new page: `--fetched` does not count the old one.
  - An answer withdrawn after git held it: not counted.
  - An answer git never held: counted, judged against git's item.
- Cost: one fetch and at most 8 git starts, marked repos only. An unmarked repo pays at most one git start and no fetch.
- Known gap: the mark is read from the last fetched record branch. A checkout that has not fetched since the switch reads as not switched. Triage pushes the switch itself, so its own checkout knows.
- Done state: merged as pull request 5894, commit 59f14c905 (read 2026-12-25 11:15 CST).

### A4, deploy settings

- Files: `skills/waiting-page/host/wrangler.toml`, `skills/waiting-page/host/README.md`, `skills/waiting-page/host/core.test.mjs` (near line 3019), `skills/waiting-page/tests/page.test.mjs` (near lines 19972 to 20012).
- Settings: `SEND_ONLY_ADDRS = "*"`, `ALLOWED_ADDRS = "repo/swlshiv-claude-settings"`, no `STORE_REPOS` entry for the test address.
- The three `READ_` names are secrets set by his paste. They are not `wrangler.toml` entries, and a deploy keeps them.
- Red first: under the committed file, an unmarked claude-settings refuses sends, a marked one sends, and the test address gets no send.
- Done state: merged as pull request 5900, commit a9ffa8248 (2026-12-26).

### A5, words and triage's routine

- Files: `skills/waiting-page/SKILL.md`, `skills/waiting-page/reference/routing-and-sessions.md`, `skills/waiting-page/reference/republish.md`, `skills/waiting-page/reference/repo-pages.md`, `skills/waiting-page/reference/copies-and-accounts.md`, `skills/waiting-page/reference/designs.md`, `skills/project-ops/templates/brief-triage.md`, `skills/roadmap/SKILL.md`, `docs/decisions/page-moves-off-claude-artifacts.md`.
- Keep both paths, hosted and artifact. Four other repos still use the artifact path.
- Changes:
  - A writer writes no `woke` on a hosted repo (`SKILL.md`, the sentence "On a moved repo the writer writes no `woke`" in "Read the answers").
  - A hosted repo's writer address comes from the triage lease, not `ArtifactData get meta/page`. That read beats the lease (`SKILL.md`, the bullet "The writer is the holder of `lease/triage`" under "The writer"; `lint/report_guard.py` lines 3043 to 3045).
  - Triage's routine runs `roadmap build --status-json` to a scratch path, then `store_write.py --status` commits it.
- Facts for the builder, from the planner's read: `stale_pages.py --close-batch` already prints the `{"writes": [...]}` shape that `store_write.py` reads. `--unread` wants four list files, not the store folder. The hosted path uses the lines `store_write.py` prints.
- Red first: no test is named in the sources. The builder names one before the edit.
- Done state: merged as pull request 5903 (2026-12-26).

### A7, the open pull requests in the Status tab

- Ruling: owner, 2026-11-18 11:04 CST, page item 964, option c: "Every open pull request, grouped by owner", "with one heading per owning session".
- Why now: the Status tab draws its pull request list from a live file that no session writes. So today it shows none. The switch moves the tab to `status.json`, so the feed goes in with it.
- Feed: a new `skills/roadmap/live_file.py` writes the file that `build.py --live` reads. It holds the open pull requests, and the act and owner of each from `merge --reviewed --json`. A pull request's session is the last session id its text names. Measured 2026-12-26 13:40 CST: 58 of 79 open pull requests name one. The rest go under "No session named".
- `skills/roadmap/build.py`, same lane: `open_pulls_rest` reads the session id, and `status_build` lets it through to `status.json`. Without that change the list arrives there flat. No session title goes in: only a session that reads the session list has titles, so they would be one more hand step at each build.
- Page: the drawing is `docs/design/status-pulls-grouped.html`. A heading takes its name from the branch of the session's first pull request, not from a session title as drawn. It changes `skills/waiting-page/page.html` and `skills/roadmap/page/index.html`.
- This session's pick, not a ruling: "No session named" comes last, unless it holds a red pull request or one that waits on him.
- Triage's routine, each time it builds the status: `merge --reviewed --json` to a scratch file, then `live_file.py`. Its output is the `--live` file of the two steps in `skills/roadmap/SKILL.md`, "On a moved repo". Cost, measured 2026-12-26 13:32 CST: 149 GitHub reads for one `merge --reviewed --json` run with 76 rows. It starts no timer.
- The switch does not wait for A7. Without it, the tab says that the live work was not read, as today.
- Done state: merged as pull requests 5928, 5945 and 5955 (2026-12-26).

## A6, Relayed Grant reads the mailbox (built after his typed message)

- Files: `settings.json` (the Relayed Grant entry, only on his typed words), `hooks/test_auto_mode_allow.py` (pins that entry, near line 529), `skills/waiting-page/page_grant.py` (`MAIL_COMMAND`, the quoted command), `skills/waiting-page/test_page_grant.py`, and the existing decision `relayed-grant-read-from-page`.
- Red first: the entry does not quote the `--mail` command.
- Red first: `--mail` counts only while the mark holds the key `hosted`, true or false. A repo with no key never counts by mail.
- The reword's text is in decision `relayed-grant-read-from-page`.
- Done state: built from his words of 15:38 CST Dec 27, 2026 (decision `relayed-grant-read-from-page`).

## (b) The switch

Gate: A1 to A5 are on stable, and so is the page-check command: `stale_pages.py --store` and `roadmap/build.py --items-from` (both on `lane/page-checks-read-git`, merged into this lane).

### His acts: deploy pastes and typed messages

1. The first paste, given at 06:46 CST Dec 25, 2026. It deploys the program, then sets the three `READ_` secrets in one `wrangler secret bulk` call, so the settings are never half set. Run at 11:23 CST Dec 25, 2026: commit cfa6f660, and "3 secrets successfully created". `SEND_ONLY_ADDRS` is still the test address.
2. Two typed messages. The first is given (15:38 CST Dec 27, 2026): the Q3 reword, the second deploy, and degen's switch as the test. The second is his word for claude-settings' own switch. On 2026-12-30 at 17:06 CST he held it: no switch until everything is built (the page-move decision, "Order of the switches"). The test passed on 2026-12-27 (`docs/plans/degen-page-switch.md`).
3. Done at 16:12 CST Dec 27, 2026: the second deploy, his paste. It carries A4's settings. Until the mark is set, it opens no Send for claude-settings. Done at 15:04 CST Dec 30, 2026: the third deploy, which streams `GET /status` (version f9dedf1e-2100-4b07-8de2-22c2cceb580e, files of commit 144fc8dd3b). Before his yes to the switch, he opens claude-settings' Status tab on the hosted page, where Send is still off. A session reads Cloudflare's CPU figure for that minute. Pass: the lists draw and no request is refused. The CPU figures are under "Live test" below. Whether the lists drew is not recorded here.

### Session steps, before triage starts

4. Build A6 from his typed words. Merge it, and wait for stable. It must be on stable before step 7.
5. Check the deploy with no key: `GET /` names claude-settings, and `/state` gives 401 only. Do not ask him to open the icon then: it may remember the test address, which shows an error until the switch.
6. Throwaway send test. If a marked throwaway repo can be made with no act by him (unread), a session sends one real answer through it before step 7. If it cannot, the first real send is untested before the switch. Risks names it.

### Triage, one sitting, in this order

7. Start the doorbell with `--also repo/swlshiv-claude-settings`. Read each answer that the check lists, and give each a home. Before step 8 the record branch takes no write: `store_write.py` refuses it until its mark holds `hosted` (`live-branch`). So the leftover answer ids stay until right after step 11, when one `store_write.py` batch deletes them. Read the lines with `stale_pages.py --store <scratch>/waiting` on a fresh archive of `origin/roadmap`. No answer of his is deleted unread. Counts on 2026-12-27, from triage: 83 kept-answer, 42 answer-unread, 8 answer-needs-reply and 5 park-answer-old lines. Count again on the day of the switch, since the lines change.
8. `ArtifactData update meta/page {hosted: true}` on the old page. Old Send off. From here, neither page sends until step 10.
9. Wait 10 seconds. Add a throwaway worktree at the record branch's tip. List all six collections, read the page file, and run `export_page.py --from-session` there. It commits in that worktree and does not push. Triage's own worktree never holds this commit before the push.
10. Check the local commit both ways:
    - The mark is in `meta/page.json` and `view.json`.
    - Every listed answer is in it with the same `at`.
    - Every answer git holds for an open item the page no longer lists is removed.

    Then list the old answers again. If any changed since step 9, drop the worktree and run step 9 again in a new one: a second export on an unpushed commit is refused (`check_record_branch`, `skills/waiting-page/export_page.py`). Then push. New Send on. An open page shows it at its next 30-second poll.
11. Write a fresh `status.json` to a scratch path, outside the record worktree. Commit it with `store_write.py --status <scratch file>`. It waits for the push in step 10: the store writer refuses the record branch until the mark is on origin.
12. After the push, list the old answers once more. An answer new since step 10 is a risk. See Risks.
13. He opens the icon. It may still remember the test address, which no longer opens. Then he taps the repo name and picks claude-settings, once. He sends one real answer. Triage runs `mail take --addr repo/swlshiv-claude-settings <id> --store-branch roadmap` for that mail. Then `page_grant.py --mail` must print `counted`.

Two live Sends cannot overlap, except in an old tab still running pre-A1 code.

### Failure before the push (steps 8 to 10)

Remove the key `hosted` from the old page's `meta/page`. Do not set it to `false`: a `false` there would be exported, and the export is refused while git's mark holds the key. Its Send returns. Then drop the throwaway worktree. The record branch on origin never had the mark, so nothing else changes.

### Way back (after the push, if the new page fails)

The switch goes one way. If the hosted page fails, it is fixed forward, and he answers in chat until then. Nothing of his is lost, since git holds it. This plan's choice, not a ruling, after refuter run ad6cb34637d532fbf.

Emergency route (not built, not tested):

1. While the mark is true, list the old page. Route any answer or ask that git never held with `page_grant.py --fetched`. Take all mail.
2. Set `hosted: false` in git. Wait one poll, then take mail again.
3. `export_page.py --rebuild` gives the batches. On the frozen old page, delete each doc the batches lack, then send the batches, with `meta/page` last and without its `hosted` key. That opens the old Send.
4. Export and push. Git's mark is gone.

It needs one small code change: `refuse_switched` (`skills/waiting-page/export_page.py`) lets `false` pass when the listing has no key. `--mail` counts under `false` already (A6). It needs one named exception to "Never write `answers/`": a restore of git's own records.

## (c) What waits

- Set `AGE_FROM` (`skills/waiting-page/page.html`, near line 2689) to the real switch time. One-line PR, no deploy. It holds 2026-12-25 06:00 UTC until then.
- Empty the old page's answers. Departs from: decision slice 3 said to empty them at the switch. This plan's choice, not a ruling: empty them after the switch, once no answer there is still needed as a grant. Why it waits: a delete there ends every grant that only `--fetched` can count, since `--mail` refuses an answer exported before the switch.
- Retire `export_page.py`, `export_check`, the stale-publish guard and the comments, after the last repo switches (Q4).
- One-step setup for the other repos (`docs/plans/one-step-page-setup.md`), q_max, and chat keys.

## Risks

- Words typed on the old page but not sent stay in that browser. Tell him to send or drop them before step 8.
- An old tab with pre-A1 code can still send after step 8. Whether a republish reloads open tabs is unread. Step 13 catches a problem only if someone looks. Repeat step 12 the next day.
- An answer sent from an old tab after the push reaches the old page but not git. A2 refuses that export once origin's mark is true. Triage reads it on the old page and runs `page_grant.py --fetched`, which counts it (A3). Triage then closes the item from it, so he does not send it again. How often this happens is unmeasured.
- Between the first paste's deploy and its secret call, the program has no key. The gap is short. Unmeasured.
- Worker CPU: `/status` passes the 6.27 MB status file on unread, against the free plan's 10 ms CPU limit. Measured on the live host 2026-12-30 CST: 1.65 ms for that file. Page replies cost 8.9 to 16.2 ms each, some over 10 ms, none refused. See "Live test" below. Before the streamed read, on the test page, 4 minutes held a request over 10 ms, up to 36 ms, and none was refused (the page-move decision, "The live test").
- After each store write, triage's record worktree is behind. Triage pulls before its next roadmap push.
- Five answers in git are for open items. All five match their item's `lastAnswer`. Whether the live page still lists them is unknown. Step 10 decides from the live list.
- Without the throwaway test (step 6), no send is tested before the switch.
- His phone: whether it holds the device key and reopens the right repo (premise above).

## Live test

Measured 2026-12-30 CST, after the deploy of 15:04 CST that day (version f9dedf1e-2100-4b07-8de2-22c2cceb580e, files of commit 144fc8dd3b). Source: Cloudflare `workersInvocationsAdaptive`.

- The claude-settings status file, 6,274,813 bytes: passed on in 1.65 ms.
- `page.html` replies, 653,806 bytes each: 8.9 to 16.2 ms. Some are over the free plan's 10 ms limit. None was refused.

## Unread, unmeasured, unreconciled

- The first paste ran at 11:23 CST Dec 25, 2026 (step 1 above). Its CPU use is in the page-move decision, "The live test".
- A throwaway marked repo with no act by him: unread.
- Worker CPU on the live host for the 0.12 MB view: unmeasured.
- Whether a republish reloads open tabs: unread.
- Whether his phone holds the device key: unknown.
- Line numbers and symbols: from cfa6f660b7. Spot checks at 71056e754d matched the names. Lines not re-read.

## The three weakest premises

1. His phone is ready: the icon holds the key and opens the bare address. Only his own use shows it.
2. The Worker stays inside 10 ms on the real 6.27 MB status, streamed, and the 0.12 MB view. The test page went over 10 ms a few times and no request was refused. A refusal under steady load is not ruled out.
3. No old tab sends after the freeze. Whether a republish reloads open tabs is unread.
