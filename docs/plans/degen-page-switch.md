# Plan: switch degen's waiting page to the hosted page

Status: planned, not granted, not run. This is the first full test of the page move (decision `page-moves-off-claude-artifacts`, "Order of the switches"). The claude-settings switch has its own plan, `docs/plans/switch-this-repo-page.md`, and runs after this test.

Read on 2026-12-27: claude-settings main 9f3d5e3e1d; degen `roadmap` 7cb0bf9c7 and `main` 8c285531b.

## What holds

- degen has 3 open items and 76 saved answers. No saved answer belongs to an open item. It has no `waiting/view.json` and no `waiting/status.json`.
- degen has no custom record branch, and every repo of the org is an allowed address (`skills/waiting-page/host/core.mjs`, line 268).
- The switch itself needs no code build. The Relayed Grant reword (A6 of `docs/plans/switch-this-repo-page.md`) is built first, from his typed words.
- This Claude account owns degen's page, `https://claude.ai/artifact/XKHJ4o6Up3BD6tY4f9fbzW`.

## What blocks it

- The second deploy. The live program takes sends only for the test address.
- degen's triage lease. Session b1c5f743-5037-4ed7-b3aa-e48291cfa338 has held it since Dec 11, 2026 (`lease show triage`). Only the holder's give back or the owner's lift ends it (decision `lease`). That session holds the coordinator lease too, which stays.
- Write access to degen from the session that runs the switch.
- The old page's code. degen's page copy in git has no "This page has moved" code, so the mark alone would not stop its Send. Republish it first.

## His acts

1. One typed message. It grants the Relayed Grant reword, the second deploy, degen's switch and the lift of degen's triage lease.
2. One paste, the deploy command.
3. On the phone, after step 8: open the icon, tap the repo name, pick Degen, check the mockup, send one answer, open the Status tab.

He sends or drops any unsent words on degen's old page before step 5. He uses no degen page on another account from then on.

Refuter: refuter opus, 2026-12-27, revise (run a70706c50f90fb223). It read the first draft, not this text; its changes are in this text.

## Steps

D is a full degen checkout. "Session" is the one session that holds degen's triage lease.

0. Build A6 from his typed words and wait until it is on stable (decision `page-moves-off-claude-artifacts`, Q3: the reword comes before a Send is frozen).
1. After his paste, check the deploy: `GET /` names claude-settings, and `/state` with no key gives 401.
2. Get write access and D. Then `lease lift triage --repo-dir D` and `lease take triage --repo-dir D`. Check: `lease show triage --repo-dir D` names this session.
3. Read each unread answer and ask on the old page and give each a home. Start `mail wait --also repo/swlshiv-degen`.
4. Republish the old page from main's `page.html` (skill waiting-page, `reference/republish.md`). Check: a fresh read of the page holds "This page has moved".
5. `ArtifactData update meta/page {hosted: true}` on the old page. Check: the page says it has moved and shows no Send.
6. Wait 10 seconds. Add a throwaway worktree W at `origin/roadmap`. The session itself lists all six collections and reads the page file, then runs `export_page.py --from-session --out W/waiting --page <file> --account outlook2`. Pass `--allow-empty <collection>` only for a list that is really empty. Check: the mark is in `meta/page.json` and `view.json`, the open items match, and the 76 answers remain, plus any new one.
7. List the answers again. If one changed, drop W and repeat step 6. Else push W's commit to `roadmap`. Check: `layout.hosted_page(D)` gives the hosted address after a fetch.
8. Give the mockups of `ig-follow-upload-pick` their commit with `store_write.py`: the Worker refuses a design with no `commit` (`core.mjs`, line 699). Check: exit 0, with no note that the picture check did not run. The store writer also runs its question checks and may refuse the write: fix what it names, then write again.
9. Build `status.json` to a scratch path and commit it with `store_write.py --status`.
10. He does act 3.
11. In D, `mail take --addr repo/swlshiv-degen <id> --store-branch roadmap`, then `page_grant.py --mail`. Check: `counted`, and no "no grant yet" line once the reword is on stable.
12. List the old page's answers now and the next day.
13. Hand the lease and `mail wait --also repo/swlshiv-degen` to the session that will read degen's answers from then on. Until then this session reads them.

## Old pages on other accounts

degen's extras file lists two more pages, one on the outlook account and one on the gmail account. `RESTORE.md` names an older one. All were last built before the freeze code, so each can probably still take a Send that nobody reads. Each may hold a saved answer that git lacks. Before step 5, a session on that account lists its answers, or he says that he saved none there. After the test, a degen pull request drops the two links. Deleting the pages is his choice.

## Undo

- Before step 7's push: remove the key `hosted` from the old page's `meta/page`, then drop W. Origin never changed.
- After it, untested: set the mark to `hosted: false` with `store_write.py`, take the remaining mail, copy changed items to the old page, never an answer, then remove `hosted` there. Its Send returns. The mark in git stays `false`, and `refuse_switched` in `export_page.py` then refuses each export until a small fix lands.

## What the test proves

It proves the freeze, the export, a private read, a mockup, a real send, the capture and the repo list. It does not prove the CPU cost of claude-settings' 5.9 MB status and 1.2 MB view, a busy page, a large backlog, or the way back.

## Weakest premises

1. The session gets write access to degen from the cloud.
2. The live old page still matches git's copy.
3. No old tab and no page on another account takes a Send after the freeze.
