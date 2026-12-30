# Handoff of lane ci-speed

Old session: session_017No8sedW8SqAGqnZmDxX2x (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:27:56.322507Z)

**All code is saved. My scratch notes are not.** Every commit is on GitHub. All 10 checkouts were clean and pushed at 06:22 CST, and nothing was committed since. I rechecked the five that matter at 10:26 CST, and they are still clean.

Two things exist only on this container's disk:
- **This handoff.** Its full content is below, so the transcript now holds it.
- **The scratch folder:** briefs, small query scripts, logs, and `lanes/banchi-report-suites.md`, the plan for splitting banchi's largest test file. Weekly usage is at 95%, so the usage brake refused to let me read or copy them. What I know of them is below.

If you type `override usage-brake`, it lifts one refusal, and I will print that plan and the other notes here.

---

# Handoff: CI speed lane (cloud), 10:26 CST Dec 28, 2026

Parked since the safe stop at 06:20 CST. No agent, server or check-in runs. No pull request of this session is in a merge queue. The older handoff is on branch `archive/ci-speed-handoff-dec27`, folder `handoff/ci-speed` (read only, never merge).

## Goal and your standing words
- 14:13 CST Dec 27: "Continue the CI speed lane in swlshiv/claude-settings." The aim is to cut CI and merge queue waiting time, and drop no test that can catch a break.
- fb-1413-1: "I approve you working on the branches named there, the lane/ branches and their archive/wip- drafts. Work as before: draft PR, CI, a fresh agent's review recorded with the merge tool, ready, then merge on green."
- fb-1413-3: "Leave ios-adblock, home, degen and mailaudit alone until the compliance session says its own pass there has ended." Reading is fine, no push.
- fb-0318-1, older: offer to take CI, compliance and claude-settings load off the local banchi session, and keep off its files: `scripts/screen-freshness.mjs`, `scripts/serve.py`, `scripts/error-words-allow.json`, `scripts/machine-words-allow.json`, `scripts/docs_audit/games.py`, `scripts/docs_audit/code_invariants.py`, `.claude/rules/app.md`, product code and product tests. No agent edits `scripts/guard-scope.py`.
- Your ruling: "a repo changes to fit a shared tool, never the tool to fit a repo".
- No ruling lacks a home. Card 1398 ("No, keep the stop") is on main in decision `precompact-handoff`, item 21.

## Waiting on you
- Page card 1420: may a guard refuse a false "Verified:" line? It holds lane:verified-needs-run, built in part at `ba30b77b98`.
- Not asked yet: may a draft or ready run also run the tests that a change reaches but does not edit? It needs its measure first.

## Merged on Dec 28 and closed out, main green
| Pull request | What it does | Merge |
|---|---|---|
| claude-settings 6049 | four small code fixes | `da0b52a0d4` |
| claude-settings 6064 | mends the flaky stamp test | `ab4dc07537` |
| claude-settings 6060 | a draft runs its two slowest test files in parts | `4111548352` |
| claude-settings 6048 | a strict run judges every code file (`--every-code-file`) | `e6aafc8a0` |
| claude-settings 6066 | a page read by `slug` counts as a read-back | `5ecd95250` |
| banchi 1451 | the test picker finds a missed self-test | `7329cf675` |
| banchi 1445 | a draft runs a heavy browser spec in parts (decision D328) | `7e54aba42` |

Your first four (5986, 5988, 5985, 5982) and the early one (6002) are merged too. So are claude-settings 6014, 6015, 6028, 6034, 6035, 6039, 6041, 6042 and 6047, banchi 1439 and 1442, and q_max 45.

## Open work, in order

**1. step:receipt-reads-clock, the last known flaky queue test.** The mend is pushed: `lane/receipt-reads-settled` at `f20d275e1cf5db5f771dd6ca67f3f0d840a08cc3`, with no pull request.
- Case: "six comment receipts at rest" in `skills/waiting-page/tests/page.test.mjs`. It now and then reads 30 against a limit of 24 (queue runs 50633615475, 50672021211, 52280159470).
- Cause found: `holdView` reads one card for each card scrolled past. So the count followed the page scroll (20 to 29), and the scroll followed frame timing.
- Mend: wait until no Send runs and the page is still for two frames, centre the Send button, then count. The limit stays 24. A failure names who read. No product change.
- Proof: red on an extra pass per Send (31) and on a read per tick (23 at rest); 312 of 312 of its group green; 20 of 20 repeats.
- Not proven: the queue's 30 was never reproduced (24 in 60 parallel runs), so the flake may return.
- Next: `check_red_run.py` and `cheap-lints --diff origin/main` (both cut short, result unknown), draft pull request, review round 1, records, ready, merge, tell triage.

**2. The merge queue's losses, then the question to you.** The last 45 failed queue runs (Dec 25 to 28) hold 33 with a real break, 11 with a flake and 2 with a machine fault. One run holds two kinds.
- Ten of the eleven flakes are mended on main. Item 1 is the last.
- The bigger loss is real breaks that first show in the queue: debt `reached-suite-red-in-queue`. Your ruling of about 15:20 CST Dec 13 (decision `draft-until-reviewed`) leaves reached, unedited tests to the queue.
- To measure:
  - which breaks `suites_for_paths` in `.github/scripts/touched-tests.py` would have shown on the draft;
  - what those suites cost per draft;
  - what a failed group costs.
- The brief `queue-real-reds.md` was lost at the 05:45 restart. Write it again first.

**3. Banchi's split of `harness/tests/t7/send_markdown.py`.** Branch `mutation-report-suites`, clone `/home/user/work/banchi-report`.
- It waits for banchi's mail that three branches are on its main: `box-release-frees-what-it-can` (banchi 1447), `lost-send-spends-its-numbers` and `bought-copies-are-not-offered`.
- Measured conflict: the third adds 1,753 lines to that file and the first edits 4.
- Move whole checks and change no line inside one. `take_off.py` needs its `entry` import. Send banchi the head before the pull request opens.

**4. claude-settings 6062, lane:mutant-edits-the-source** (`d5bce3a6c6a2f4de9fccd5e8af562b63c45d682c`). Green draft, reviews posted. A planted fault becomes one edit in the original text.
- I hold it until item 3 is on main. Without the split, banchi's report goes from 30 min 28 s with 2 of 2 faults caught to 40 min 5 s with 1 of 2.
- After it: bring back the three suites in `GUARD_MODULE_DROPPED_SUITES`.
- Then the parent half of the picker fix. In `hooks/mutate_guard.py`, the banchi profile's `-selftest\.(py|sh)` becomes `(py|sh|mjs)`. Its case goes in `BanchiPickOnlyTests.test_a_script_selftest_is_a_test_that_covers`, with `kit-adoption.mjs` and `screen-freshness.mjs` as controls that are no tests. This is a test-author's job.
- Then rewrite banchi's `docs/notes/ci-test-pick-gaps.md` from a fresh run. The row `test-pick: shared` stays wide, since it saves 0 s.

**5. Two measures still owed**
- The draft wait after 6060, on the first draft that picks `lint/test_report_guard.py` or `hooks/test_checks_never_raise.py`. Planned: 1,513 s to 864 s on macOS. Baseline: median 15.9 min, 80th percentile 22.8 min, 61 runs.
- Banchi's first draft that edits `pricing.spec.ts`. Then update the row `ci-longest-job` in `docs/health/compliance.md`.

**6. After compliance says its pass has ended**
- The targeted pass over ios-adblock, home, degen and mailaudit (old handoff, step 7).
- Six full-history checkouts lack the comment that says why: home 1, ios-adblock 2, degen 3.
- q_max's hand-judged rows, which I offered to read.

**7. Small edits for the next lane's commit in claude-settings**
- Note `ci-default-folder-read-twice`: `Seen: 2026-12-28 x2`, and a third read, `step_weight` (`lint/compliance_probes.py:4225`).
- A new note on the archive download timeout of queue run 52277319114: three tries of 100 s at job setup, and no step ran.
- The count in debt `reached-suite-red-in-queue`.
- `skills/compliance-check/probes.md:41` leaves out four checks from 6014: action pins, checkout tokens, lost exit codes, full-history checkouts.
- The docstring of `checkin_delay` (`lint/_transcript.py:627`) leaves out `run_once_at`.
- `lint/_transcript.py` still spells "update_trigger" beside `CHECKIN_MOVE_TOOL`.

## Other notes
- **Banchi's scorecard:** banchi said yes to every CI finding of the 21, with no case dropped or merged. It keeps three gaps itself: Review's dropped answer, the refused second sale and the six read routes. Leave the 140 record names until it says so.
- **Banchi branches:** 1,303 old `tmp-run-*` branches need a session on your computer to delete them.
- **Banchi gaps:**
  - `_make_targets` misses "if make x", "while ! make x" and "timeout 60 make x". Banchi was told.
  - `server_lanes.py` is red now and then, likely a timing flake, not reproduced.
- **Left out on purpose in 6066:** a closed item's deletion commit still does not count as proof. Banchi was told.
- **Known limits:**
  - 6060's part count leaves out checks that each part repeats.
  - 1445 does not cut a test inside a helper or a multi-line loop.
  - lane:mutation-report-crash-cost part A is not built, because it would lose 2 of 3 kills.
  - 6041 did not cut the draft wait from 32 to about 11 minutes: 6048 took 15.1 min and 6049 took 31 min.
- **Homes elsewhere:**
  - On the roadmap branch: step:cd-moves-session-folder.
  - With triage, for a session on your computer: step:mac-only-acts-owed.
  - Debts: `decision-claims-unchecked` and `aligned-needs-pr-base`.
  - Note, no fix queued: `builder-diff-plain-clone`.
  - Notes in 6048: `shoot-from-linked-checkout`, `code-beside-its-selftest-locked`, `ci-default-folder-read-twice`, `scope-flag-skip-words-thin`, `ci-row-edit-holds-true`.
- **Waiting page:** the published page was behind main's `page.html`. Triage has it.
- **Pillow alert:** medium, on `actions/phone-install/requirements.txt`, with no patched version when last read.
- **Disk:** `/home/user/work/parent-checker` (774 MB) stays, because a guard refuses its delete.
- **Compliance:** tell that session before a branch edits `hooks/stale_install.py` or the local startup entry of `settings.json`.

## How to work here
- **Usage:** 95% of the weekly limit, which resets at 09:00 CST Jan 3, 2027.
  - Over 82%: no Workflow.
  - Over 88%: only reviews, refuters, reads and fix checks.
  - Over 92%: only saving.
  - Over 96%: nothing.
- **Mail:** the watcher is off since 08:13 CST. First act on resume: read the inbox, then run `~/.claude/bin/mail wait --max-seconds 7000` in the background with timeout 7200000.
- **Addresses:**
  - triage: `cloud/session_017No8sevQdBeDWAJ3Ggdver`
  - compliance: `cloud/session_017No8sesbDSALRtrXK83jCo`
  - local banchi: `pc/macbook-pro-2-local/swlshiv-banchi/9083f38a-e106-4ce8-bfe0-0e97fb1fe753`
- **Merge order:** each call runs in the background, from a checkout on the lane's branch at the pushed head.
  1. `merge --role lane --step <slug>`, alone.
  2. `verdict merge --role lane --step <slug> <pr> --ready`.
  3. `verdict merge <pr> --confirm --head <sha>`.
  4. After the merge, the step and the same `--confirm` again. That runs the after-merge steps and prints the pace.
- **Reviews:** `verdict merge <pr> --review-record --head <head read> --round 1:reviewer:sonnet:PASS --post`. A failed fix check leads to the next full round.
- **Before each push:** cheap lints; the edited tests on the joined head; `lint/check_silent_undo.py --upstream origin/main --head HEAD --strict`; a clash check against open pull requests; and a `Rules checked: <record> — no change` line in the description for each changed record.
- **CI watching:** `subscribe_pr_activity` fails here, so use one check-in per pull request.
- **q_max:** its CI runs only on `batch-` branches, so a lane there merges on a lane-lint PASS. Its checks need `CLAUDE_SETTINGS_DIR=/home/user/claude-settings`.
- **Mutation files:** `hooks/mutate_guard.py`, `hooks/mutate_shared.py` and `janitor/mutate_sweep.py` belong to a test-author, never a builder.
- **Checkouts** under `/home/user/claude-settings/.claude/worktrees/`: `agent-a21a4c956a421fcce` holds item 1. `wf_2e0d8946-326-2` and `wf_2e0d8946-326-4` hold merged lanes and are free.
- **Full handoff file:** `/root/.claude/handoffs/15148c65-773e-516f-b07a-4ea2d1f3da7e.md`, on this container only.

## Later message (2026-12-28T16:28:11.373267Z)

**Corrected line, "Waiting on you", page card 1420** (may a guard refuse a false "Verified:" line?):

Based on (ruling): decisions/verified-trailer (2026-12-27 15:57), may be stale: as quoted, it says each lane commit carries a Verified line, but not whether a guard may refuse a false one. I could not reread the record, because the usage brake refuses reads.

The mail watcher stays off. The usage brake still refuses that call at 95% of the weekly limit.
