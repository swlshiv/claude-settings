# Handoff of lane child-repo-pass

Old session: session_017No8sesbDSALRtrXK83jCo (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:28:18.087069Z)

**No, not everything is saved.** All finished code is pushed to GitHub, as last checked at the 06:26 CST stop. I couldn't recheck now: usage is at 95%, and the brake refuses every call except saving.

**These exist only in this container, and are lost if it is reclaimed:**
- **Two "turn CI on" commits**, unpushed on purpose until your yes: ios-adblock `ci-on-2` 35bd6bb and degen `ci-on-2` 911b60f73. Both are due to be rebuilt anyway. I also can't confirm that home's `ci-on` d21be759 is pushed.
- **My scratch folder**: briefs, check scripts, pull request texts, hand readings and the old handoff. I can't paste the files I can't open, so the notes below carry their substance only where I have it. The old handoff is also on degen's branch `archive/cloud-handoff-cs-c`.
- **The handoff file**, written out in full below.

---

# Handoff, 10:26 CST Dec 28, 2026

**Session:** `cloud/session_017No8sesbDSALRtrXK83jCo`, which took over from `cloud/session_01MVD32NLHAXBGF4Fui7Xisg` on Dec 27. Your words: "You are an Opus session with ultracode that takes the heavy work off my Mac."
**SP** = `/tmp/claude-0/s/051508290295/scratchpad`. Never merge branch `archive/cloud-handoff-cs-c` of swlshiv/degen. $S paths in its files mean that branch's top folder.

**State:** parked. The safe stop has been on since 06:26 CST: "Safe stop. Finish or park the step you are on. Start no new work and no new agent." It ends on your word or the usage reset. No agents run.

**The mail watcher is OFF.** It ended with exit 3 by 08:13 CST, cause unread. First act once calls are allowed: restart it, read the mail, then read the two waiting check-ins (6071 and 518).

## Goal and your rulings

- "Goal: ios-adblock, home, degen and mailaudit follow the same shared processes as claude-settings." (13:56 CST Dec 27, fb-1356-1)
- Your landing order (home 919, ios-adblock 228, claude-settings 5989, 5990, 5991, 5984) has all landed. (fb-1356-2)
- "Do not turn CI on in home, degen or ios-adblock before that repo passes a strict compliance run and I say yes." (fb-1356-3) No record on main yet: PR 6072 writes it into decision `private-repos-no-ci`.
- "New compliance checks start as warnings; bring me the trial numbers before one refuses a merge." (fb-1356-4) Told to you: of the four new rows, home fails 2, degen 4, ios-adblock 2, mailaudit 3.
- "Ensure it's turned on, only message other sessions over git nothing else" (14:28 CST Dec 27, fb-1428-2). So the watcher always runs, and other sessions get git mail only.
- "Reboot your mail watcher and reorient. Usage is back, you may resume." (18:35 CST Dec 27; ended the first stop)
- Already recorded on main:
  - "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance" (14:57 CST Dec 26, mail d1bb3f0769e6): `strict-run`.
  - "why the hell is there a stringent time check like this ? did i ever permit that" (16:20 CST Dec 27, mail 4b146e8cbd5f): `time-limits-end-hangs-only`.
  - "send two refuters on this concept maybe we approached this worng" (15:55 CST Dec 27; ruled 18:50 CST, page item 1430, mail b4e55fce79df): `follow-main-checkouts`.

## Waiting on you

1. **How home's CI may read ios-adblock** to build the ad-list image (row ci-coverage). Asked at 06:24 CST and mailed to triage (bd8a73343eab).
   - a (recommended): the Actions access setting "Accessible from repositories owned by the user".
   - b: a read-only deploy key, kept as a home secret.
   - c: a dated exception.
   - The safety check refused my mail asking the Mac to set it, and that refusal was right. It must not be routed to another session.
2. **Not raised before:** degen's record `generous-time-limits` doesn't say your 2026-10-25 ruling is partly replaced. The prose judge refused that sentence, and the record writer said it needs your typed override. I settle it with nit F5 below, or ask you.
3. **Two Chrome clicks the Mac session asks for** (mail ab98c6270713): Dame Dayo Toggle off and on, then the reload arrow on the Toggle and Interception.
4. **Later:**
   - One full degen UI run on the Mac, about 4.8 h by its seconds table.
   - Your yes per repo for CI.
   - Your quoted words for ios-adblock's pin-bump merging its own PR (row main-by-pr).
   - Design folders with no record that never shipped. Home's note `design-folders-no-record` lists eight; degen has tab-bar-b, remove-merged, jd-files-review and column-rule-iphone-settings-duplicates-cut.png. Folders whose design shipped get named in the feature's record, with no question.

**Settled by picks after refuters, already told to you:** no shared row gets looser, and ios-adblock's lowest iOS goes to 26. Row tests-first heals by itself as new commits land.

## Open pull requests (all drafts at 06:58 CST)

**claude-settings 6071**, word check skips record names
- Lane and step `words-skip-record-names`, clone cs-words, head 35e89612675631919039cb4fae78c130d54ae1ee.
- Review PASS, logged at 9a334f3f91, draft run green. Next: role step, ready, confirm. Landing also clears one-stamp-per-package.
- Nits: a broken layout file makes `words` unknown; the record sentence says "record", so plans aren't covered.

**claude-settings 6072**, new hand-read rows start as warnings
- Lane and step `new-hand-rows-warn`, clone cs-hand, head ba266072c29f84ba42cebdd085bc7b5a645939f7.
- Round 1 PASS, draft run green. Next: post its review log (model `SP/words-log.sh`), then role step, ready, confirm.
- Nits:
  - compliance_probes.py:9668: no case for the "read by hand" count beside a `warn` row.
  - compliance_probes.py:9279: `reads: a warn` stays plain with no reason.
  - SKILL.md:139-142: the `warn` sentence splits a line from its table.
  - strict-run.md:22: "counts neither" reads two ways.

**mailaudit 518**, UI waits stop only on a hang
- Lane and step `ui-wait-shared`, clone ma-ui-wait, head ec5241d5f085930449a0b025d0f94851c05b0911.
- Fix check PASS, logged. The phone suite was still running at 06:58 CST; result unknown. If green: role step, ready, confirm.
- `--ready` is untried on a merge head that holds an edit. See whether debt `native-armed-audit-misses-ask` can close.

**degen 1250**, small gaps
- Lane and step `degen-hand-small`, clone degen-small, head dc60bb2a9639fb74b32bed19dbd668d37c407173.
- Reviewed, logged, lane lint PASS. Browser specs: 3088 pass, 318 skipped, 2 fail (tab-place.spec.ts:123 and :139). Run alone, :123 still fails 1 of 140 ("Archive scrolled down" got 0).
- Next: run the same spec on degen main, to tell a flake from the plugin-react 6.4 update. Then land.
- The Mac's native-check is asked. The HideWordsUITests entry (57 s) in ui-test-seconds.json is too low, and its new case has no red run: take both from the Mac.

**home 921**, small gaps
- Lane and step `home-hand-small`, clone home-small, head 2fdc39526ea6c41c041c44cc4d8d992131eeb9bb.
- Reviewed, logged. Lane lint UNKNOWN, no red: it can't run tools/*.test.mjs or tools/test_*.py. By hand, 568 and 216 cases passed at 03cc39f3; only Markdown changed since.
- Next: see how home 920 passed this step before any use of `--lint-unknown-ok`. Land, then read the first `pages.yml` run on main.
- Its `Drops-lines` line must stay. Nit: silent-undo-verdicts.md:225 (8ad4f6d6 first added the pins, 1883dc85 renamed the file).

**ios-adblock 231**, `lane:worker-code-version`
- Head 162f88f635dbb634aa273a4cede86a8ef842fbf9. The Mac lints and lands it (mail 02e5ae552684).
- The onStartup clearing is unproven, not disproven. Nits: chrome/src/reload.js:38, mark removal has no red case; .gitignore:16 doesn't ignore a linked chrome/node_modules.

**ios-adblock 232**, `lane:iosad-hand-small`
- Head ef700feb1cff5b887896963278583891479be6be. Round 2 PASS, logged. The Mac lands it after 231 (mail bda086a0e6c6).
- Kept there as notes: "hung command gives no Chrome warning", "second ENOENT warning".

**Merged Dec 28:** claude-settings 6063 (e6b2447b1) and 6067 (87ed5d0f7), main green on both. ios-adblock 230 is merged; its pace numbers are asked of the Mac.

## Lanes with no pull request yet

All belong to `step:child-compliance-pass`.

**mailaudit small gaps**, `lane/ma-hand-small`
- Build 598fd691: all 10 rows, React 19.3.1, `npm test` passes; `check:screens` runs only in CI's macOS job.
- Tests 42ad1108 on `-tests`: own-checks, test-temp-files and cited-id-names closed; check-docs.mjs didn't finish.
- Next: join, review with care for React 19, draft, land. Follow-up: move tests-for from suite shard 3 to 1.
- Not covered: ios-by-hand, screen-checks, save-tests, route-trips, screen-requests, tests-first.

**degen UI waits**, `lane/ui-wait-shared`, 9a7cd4cf5f2479fa4274aab2e27386d482904061
- The last part of `step:ui-waits-end-on-hangs-only`.
- Round 1 failed at 5fb5b43fc, its fix check at 10651afc8, and round 2 on F1: ViewerOriginalTapAreaUITests.swift:90-103 can wait 540 s at each of five taps. It should end at the first sheet that never comes.
- Nits:
  - F2: SourcesGridCombineDrag:83 with TileCardSupport:15.
  - F3: ThreadPillSupport:70-77 pays the bound twice.
  - F4: DownloadsButtonClear:46, set-up waits.
  - F5: generous-time-limits.md:19 lost your 2026-10-25 words.
- 34 `ui-wait` hits stay on purpose. The last commit has no Co-Authored-By or Verified line, because the guard refused the amend.
- Next: mend (test-author a430f5fc7c86b1b3c), a fix check that names F1, draft, the Mac's result, land.

**home app standard**, `lane/home-app-standard`, d5b99695
- Joined with 921 and its tests; node 2048 and Python 216 pass. Two `Drops-lines`: checks.yml and docs/explore/2026-11-21/README.md.
- Widget views take `(entry:family:)`. New routes: `-fixture-signed-out`, `-fixture-load-failed`, `-fixture-not-set-up`. Screen lists are in ios/screens/climate and ios/screens/remote. Debt `widget-controls-share-unshot` is rewritten.
- Next:
  - Widget render tests.
  - Cases for the three routes.
  - Smoke cases for Schedule, Edit/Arrange and the Group sheet from a hold.
  - A mail to the Mac: `make project`, three builds, HomeApp and HomeWidgetsTests, `make ui-test`, `make screen-check`.
  - Review.
- Limits: a render test can't reach the Dynamic Island regions; unnamed inline paddings and system colours aren't tokens yet.

**ios-adblock app standard**, `lane/iosad-app-standard`
- Code 4e130ec714d505b66e35cdbdeeee0dcbe9dba438 on 232's head; tests 3aeae20 on `-tests` (405 node cases pass).
- Next: join, the Mac's `compile-queue run -- make native-check`, review.
- Watch: render pictures at 951 pt, `ServerWords(text:)`, the DNS dialog and swipe-delete taps, `ADBLOCK_HOSTED_TESTS=1`.

**degen app standard**, `lane/degen-app-standard`
- Code 64e04e337, plus `-tests`, both on a51a46494.
- Left to do:
  - Fixed sleeps: CopyFirstRenderSupport:111, KeepScroll:91,156, ThreadLinks:104,594, EdgeBack:208, OfflineIcon:65, MediaBar:145, ViewerStripLazy:63, ShellTabs:202, WindowSupport:75,112.
  - A shared tap helper, and render tests per view.
  - Typed colours: SaveStateMarkView.swift:14,16 and ShellView.swift:9.
  - `/chat-files` in shoot.json.
  - The Kit tests are all XCTest, no Swift Testing, so part of ios-by-hand is unmet.
  - `touched` needs its comment on `ci-on`.

**CI branches** (main plus one switch commit, never merged before your yes; rebuild after the lanes land)
- home `ci-on` d21be759: 0 misses, 1 unknown.
- ios-adblock `ci-on-2`: 0 misses, 1 unknown.
- degen `ci-on-2`: 1 miss (test-pick, mended in 1250), 3 unknown. It reverts 02befb8b9 and 239261197.
- The switch commit also rewrites the "CI is off" sentences in CLAUDE.md and checks.yml (row readme-serves-person).

**Hand-read gaps, before these lanes land:** home 17, degen 20, ios-adblock 15, mailaudit 18.

## Other steps

- **The Mac's order** (74a655b962f2): 231 and 232; degen's UI classes, HideWordsUITests and native-check of 1250; home's app schemes. mailaudit's UI run is dropped.
- **`lane:finished-test-is-progress`:** the Mac is asked to rerun 90 iterations with 6057's fix (eaa5dd02246e).
- **`step:child-rows-and-table`:** the parent part merged in 5990. The `hand:` lines of all four repos are left.
- **Guards for my own mistakes, queued by triage:** `step:ready-runs-code-check` and `step:queued-claim-has-record` (0f00bc07ca2f, not mine to build unless asked), `step:verified-line-was-run` (3bafed44d108).
- **`step:chrome-folder-after-merge`:** both halves merged. `tools/after-main` needs `node` on the PATH, else exit 127. Nit, chrome/build.mjs:18,30,168: two overlapping runs can rename a half-written dist.build into chrome/dist. Still my pick: whether a strict row reads such a folder in other repos (4dd2d4e332ba).
- **`step:prompt-network-call-mail-poll`:** mailed triage to widen it (6d6df9164d40). The CI speed session is the natural builder.

## Next steps

1. Restart the watcher, then read mail and check-ins.
2. Land 1250, 921, 6071, 6072 and 518, one role step at a time.
3. Mend degen's UI waits. Join and review mailaudit's small lane and the three app lanes. Finish degen's app standard. Build home's image job after your answer.
4. Rebuild the CI branches, re-read stale hand rows, write the `hand:` lines in docs/health/compliance.md (home has no such file), and run strict until it passes.
5. Get your yes per repo through triage, then send one line per repo to the CI speed session.
6. The follower builds ios-adblock after a merge, so no mail for a build; ask the Mac once for its state line.

## What I rely on

- **P1:** an isolated agent's worktree comes from the repo I stand in when it starts. `cd` there in an earlier call.
- **P2:** `--fix-check` takes only the full 40-character head of the newest log, never the `--head` value. After a failed fix check, the round 2 log carries none. An edit should not sit inside a merge commit used as `--head`.
- **P3:**
  - Confirm waits for every job of the ready run; ready waits for every draft job.
  - Ready refuses a clash with another open PR: join that head.
  - GitHub can briefly read a PR as CONFLICTING when it isn't.
  - The compliance-probe test job takes 37 to 48 min (2 runs); queue runs took 17 and 46 min.
  - A ready PR takes no push: return it to draft first.
  - A text-only mend of a red `aligned` needs a push.
- **P4:** with CI off, lane lint on the draft is the merge proof. Use no `timeout` on it, and run `restates` first. degen needs python3.14. ios-adblock's macOS suites run only on the Mac.
- **P5, unchecked here, from the Mac:**
  - A self-reload with `idle` added stays enabled, and the idle event wakes a stopped worker.
  - A video with sound still goes idle with `audible` 1.
  - With Developer mode off, a reload turns the extension off.
  - `locked` is unmeasured.
- **P6:** a prompt makes no update lookup, but can wait 30 s on mail and 300 s on an install it starts.
- **P7:** the CI speed session owns hooks, probes and shared actions, and leaves the four repos to me until I mail that my pass ended. It reads q_max after that.
- **P8:** there is one lane step per session. Never run two PRs' steps side by side.
- **P10:** a hand reading goes stale only when a file it judged changes, so read last, on the final head. With CI on, an unknown shared Code check is red. `lane/child-test-map-gaps` will make strict judge every code file.
- **P11:** usage brake: 88% no new-work agent, 92% saving only, 96% nothing. Load brake: 4.0 per CPU, 4 CPUs.
- **P12:** a private repo stamped "none" can't pass strict as it stands. Run strict on a local clone with the CI switch commit.
- **Hands off** (mail 9f8e6480a4cc): guard_merge.py, ci_wake.py, reply_judge.py, stall_watch.py, child_start.py, session_start.sh.

## Nits on merged work

- **6063:**
  - compliance_probes.py:1080: no screen files gives n/a before the iPhone list is read.
  - compliance_probes.py:1069: a broken symlink gives no item.
  - The note phone-check-name-newline should say "The note follows the script from swlshiv/degen."
  - An iOS-only repo without .claude/shoot.json still grades "design: out".
- **6067** (`lane:lint-glob-suites`): doesn't reach all files node expands, or a brace suite `{a,b}`; bin/ci-job:1534 reads a `case` arm `*.test.js` as a suite.
- **5990:** `why_unread` matches refs by prefix; its git starts are missing in two cost lines; a dangling symref passes; no table row for `hand:ci-pr-target` or `hand:ci-token-scope`, and the rule audit stays green without them.
- **6026:** F4, a CMD script with no `#!` exits 126. F5, a left background process delays give-back 10 s. F6, a quiet-stretch line goes to stderr. F7, sweep reads the lock but doesn't take it. F8, no case for a missing pid file or unreadable lock.
- **6024:** F8, a tag named `main`. F9, the 300-character cap. F10, one word on `done`. F11, a comment at hooks/test_guard.py:714.
- **6057** (bin/verdict:215): an endless swift test loop never stops; one space is required after the symbol; XCUITest's own repeating wait comes near the 600 s stop.
- **6028:** no ground for nine tenths; the template comment repeats 600 s; SKILL.md:178 "names it" reads two ways; the assert's message isn't compiled.
- **6021:** compliance_probes.py:305 omits the like-content fallback in new_home.
- **6045:** F5, the remedy at find_time_pinned.py:229 is never printed. F6, probes.md:56 is unclear. F7, a closure parameter `timeout` in a forwarding helper gets no warning. F8, a `subscript` with the shared default still warns.
- **6044:** wording at strict-run.md:20 and :131, SKILL.md:167, probes.md:56; an exception row for a warning group is accepted but unused.
- **degen 1244:**
  - SourcesGridCombineDragUITests.swift:91 prints no sources-drop-log.
  - SavedSelectUITests.swift:59-61 checks height, not count.
  - SourcesGridPillAfterDragUITests.swift:52 lets text after N pass.
  - A combine drag failure that prints "drop targets entered: 1" or more with ", dragging" is an app fault.
  - testSideways and testDiagonal each went red once at load 46.
- **degen 1248:** a repeated dead name in its text. **1249:** 8 ThreadLinksUITests are unproven; they need the open Duo or a phone.
- **mailaudit 516:** MastheadBackupUITests.swift:622 is too narrow.
- **ios-adblock 230:** "Test ci-done job" skips a change to checks.yml; tools/version.mjs:80 passes a hand-edited manifest version.

## Gaps left in the repos

- **home:**
  - Three dated mockups.
  - CI no longer fails on a stale reads: line.
  - addon/adlist-publish/Dockerfile installs node 22.
  - reorder-plan.md:2 and -rev2.md:29 cite web/model.test.js:2570; the key test is at 2771.
- **degen:**
  - One dated mockup, and about 640 bare PR numbers in docs/specs/plan.md.
  - test_ig_pace and test_ig_fetch failed in a parallel run but pass alone.
  - Unnamed ids in `SP/a913cf7476f3b4321/cands.txt` need waiting-page access.
  - If the artifacts probe goes red again, ask which account holds PJHKb8co7XFvyxNcpHCBhk.
  - Debt `ui-part-flakes-under-load`.
  - offline-label-screens.spec.ts:41 can't go red, and no case covers a grid-tile hold that opens the viewer.
- **mailaudit:**
  - Keep the retry at duo-ui.yml:42 until debt `duo-hand-first-case-timeout` closes.
  - `pull-needs-a-key-too` is retired but five records still cite it.
  - test/screens.mjs fails 27 of 295 cases on Linux, on drawn boxes only.
- **claude-settings:**
  - `no_size_call` misses a call with an empty device id.
  - find_time_pinned.py:2680 (F10) trusts a local `rej` or `fail` by name; :3093 (F11) reads a loop's sleep in an alarm task as a cap.
  - No check that a row new in a PR carries `warn`.

## Possible false alarms to record

Read each guard's record first, then use `guard-outcome`.
- `live-stream`: a plain heredoc write.
- `readonly-shell-write`: five reviewers' scratch writes, and a checkout in a reviewer's own clone.
- `waiter`: a reviewer's fixture loops.
- `builder-test-edit`: builders a230f6e456f8e5a16, a0aba07b24d161b7a, aff0527cf69b63bec and a40122cc423f37581 (non-test files or a read).
- `hand-made-worktree`: a builder's scratch worktree.
- `env-file`: agent a9284899822245288.
- `frozen-path`: my commit message naming cheap-lints by installed path, and a reviewer's read of claude-settings-main.
- `scratchpad-owner`: a reviewer's `git show` and an inline script.
- `fg-bash-while-bg`: four heredoc writes and short checks.
- `load-brake`: a text edit that named a test file.
- `compaction-audit`: read-only calls, and a check-in the Stop hook itself asked for.
- `git-env-set`: a reviewer's GIT_DIR red run.

## Commands and forms

- **Merge**, each its own background call, no pipe:
  1. `merge -C <clone> --role lane --step <slug>`, and wait until it ends.
  2. `verdict merge -C <clone> --role lane --step <slug> <N> --ready`
  3. The role step again, then `verdict merge -C <clone> <N> --confirm --head <full sha>`
  4. Once merged, the role step and `--confirm` again, then copy the four `pace:` lines.
- **Lane lint:** `verdict merge -C <clone> <N> --lane-lint`, while draft.
- **Review log:** `merge -C <clone> <N> --review-record --head <sha> --round 1:reviewer:claude-sonnet-5-6:PASS --net-value "not owed" --post`. Models: `SP/words-log.sh`, `home-degen-logs.sh`, `ma-ui-logs.sh`, `iosad-small-logs.sh`. Three rounds at most.
- **Checks before ready:** `SP/checks-home-small.sh`, `checks-degen-small.sh`, `checks-iosad-small.sh`, `checks-ma-ui.sh`.
- **Strict runs:** `SP/strict-home.sh`, `strict-degen.sh`, `strict-iosad.sh`. Output is in `SP/strict/<repo>.txt`; lag output is in `SP/lag-<repo>.txt`.
- **Other scripts:** `SP/mk.sh <name> <repo> <branch>` makes a clone; `SP/runs.sh <pr>` reads runs; `python3 SP/hand.py` reads the hand rows; `SP/new-cases.py` cuts single cases.
- **Playwright in degen:** `SP/web-degen-small.sh`, `SP/web-degen-tabs.sh`. Never commit `app/zz-local.config.ts`.
- **Commits:** the message file is named by full path. Test files need `Case:` and `Red-run:` lines. `Verified:` names only commands that ended.
- **PR texts:** a session link, `Rules checked: <record> — no change` with nothing after it, and `Drops-lines: <path> -- <reason>` last. Closing one unmerged needs a `Replaced by #N` comment first.
- **Agent briefs:** `Prior work:` (from `bin/item-search --prior-work`) and `Push to:` lines. Reviewers and builders run claude-sonnet-5-6; the record writer runs claude-haiku-5-5.
- **CI only:** lint/test_sim_test.sh and whole runs of lint/test_compliance_probes.py.
- **Mail:** `mail send --to <addr> --kind reply|request|inform --body-file <path>`. Watcher: `mail wait --also cloud/session_01MVD32NLHAXBGF4Fui7Xisg`, in the background, timeout 7200000. A second start exits 2 while one runs.
- **Addresses:**
  - Triage: `cloud/session_017No8sevQdBeDWAJ3Ggdver`
  - CI speed: `cloud/session_017No8sedW8SqAGqnZmDxX2x`
  - Mac: `pc/macbook-pro-2-local/swlshiv-claude-settings/7268413f-8b08-4fbd-bf83-59254a3caba0`

## Later message (2026-12-28T16:28:37.271290Z)

The mail watcher is still off. The usage brake refuses every call except saving (95% at 10:26 CST), so I can't start it now. It is the first act once calls are allowed, or right after you type `override usage-brake`.

## Later message (2026-12-28T16:29:17.354124Z)

> **Done**
> - OTHER: The session is parked, and `/root/.claude/handoffs/5693f3cd-0c63-582a-ac0a-4275c3f01abe.md` is current at 10:29 CST. The full copy, with my notes, is in my reply to your 10:26 CST message.
> - OTHER: Nothing landed since the last report.
>
> **Deviations**
> - I updated the handoff in place instead of rewriting the whole file. It was written whole at 06:59 CST, and only the mail watcher and your 10:26 CST request are new. A full rewrite would have pushed usage closer to 96%, where even saving is refused.
> - The mail watcher is off. The usage brake refused its restart, so mail from other sessions goes unread.
>
> **Input Needed**
> - One open question: how home's CI may read ios-adblock. The options are in my 06:59 CST report. It holds up nothing while the stop is on.
>
> **Next**
> - Branch: there is no single one. Each lane has its own branch and clone, all listed in the handoff.
> - Uncommitted files, as last checked at 06:26 CST: none in the lanes. Two scratch clones hold throwaway files: cs-main (test joins) and degen-small-web (`app/zz-local.config.ts`).
> - Unpushed commits, on purpose until your yes: ios-adblock `ci-on-2` 35bd6bb and degen `ci-on-2` 911b60f73. home `ci-on` d21be759 is unchecked.
> - Running agents: none.
> - When usage is back: restart the mail watcher, read the waiting mail and check-ins, then land claude-settings 6071 and 6072, mailaudit 518, degen 1250 and home 921.
> - Unstarted: all of the above, held by the safe stop and the usage brake.

## Later message (2026-12-28T16:29:29.863809Z)

The mail watcher is still off, and nothing else in my report changes. The usage brake blocks its start until usage drops, or until you type `override usage-brake`.
