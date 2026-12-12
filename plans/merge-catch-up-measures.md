# Catch-up with main before merge: measures (Sim Manager, 22:33 CST Nov 28)

Why: the owner asked whether "PRs need to bring main in and then run their lint" is the queue's big saving, and whether the claim "merge on a lint pass mostly covers it" was ever checked. It was not; these measures check it.

## From GitHub REST (Sonnet audit, 22:32 CST Nov 28)
Scope: the 80 most recent of 216 PRs merged since 2026-11-23 (merged 23:47 CST Nov 25 to 21:48 CST Nov 28). A catch-up is a commit with 2 parents; "main-only" leaves out merges of another lane branch (185 of 266).
- Paid at least one catch-up: 69 of 80 (86%); main-only 68 of 80 (85%).
- Catch-ups per PR: 0: 11; 1: 23; 2: 17; 3 or more: 29. Median 2 (main-only 1), mean 3.3 (main-only 2.3), largest 88 (batch PR 3993, 47 from main).
- Minutes from first ready to merge: 0 catch-ups: median 66, P90 719 (11 PRs). 1 or more: median 324, P90 1132 (69 PRs). From each PR's LAST ready event, 1 or more catch-ups: median 115, P90 716 (46 draft returns happened).
- Re-proof wait, last catch-up commit to merge: median 125 min, P90 730, largest 1143 (69 PRs).
- CI runs per PR among the 15 with the most catch-ups: median 22, largest 38 (PR 3981), smallest 6; about 7 pushes per PR if 3 workflows run per push (not verified).
- Worst: PR 3993 (88 catch-ups, 455 min), PR 3894 (9, 1711 min), PR 3981 (6, 3715 min), PR 3974 (6, 286 min), PR 3949 (6, 803 min).
- Unknown: whether CI re-ran after each catch-up; whether a branch name was reused.
- Working files: the session scratchpad, names `catchup-*-x7.*`.

## Reading
The claim "the lint-pass ruling mostly covers the catch-up loop" fails: 85% of merged PRs still caught up with main at least once, and the median wait after the last catch-up was 125 minutes. The merge queue's win 2 (no catch-up, no re-proof) is not already bought here.

## From transcripts (Haiku, 22:35 CST Nov 28)
21 claude-settings transcripts modified since Nov 23; counts are matching lines, not events (prose and forks inflate them): catch-up wording 6,381; main-moved signals 341; lane-lint or ci-job --lint 2,508; merge-lock waits 178; guard-blocked ready or merge 1,084. All 21 files show catch-ups. No elapsed time per catch-up was found.
Excerpts that show the mechanism:
- Nov 23 11:40 CST (9723d02a): main moved; main merged into the branch; the ready mark started a run again.
- Nov 24 22:51 CST (18307de1): ready checks passed; the TOOL merged main and pushed the records page.
- Nov 24 23:08 and Nov 25 03:44 CST (18307de1): main merged first, then marked ready again.
- Nov 25 17:56 CST (95a0b600): the ready run reads the pin before `--ready` merges main in.
- Nov 25 19:42 CST (ba532799): "main moved twice from my merges, so your branches that t..."
- Nov 28 16:13 CST (872f0f38): "Whichever lands second merges main first and re-runs CI."

## Reading, added
Much of the catch-up is done by the merge tool itself: `--ready` merges main into the branch, and the ready mark starts a full run on the new head. So the loop is built into today's merge steps, not only caused by conflicts. Still unmeasured: the share of catch-ups that were real conflicts (a queue does not remove those) against clean merges of a moved main (a queue, or a change to the ready step, removes those).

## Ready to merged, split (Sonnet audit, REST, 22:58 CST Nov 28; the same 80 PRs; files prs-g9.tsv, runs-g9.tsv in the scratchpad)
- All 80 merged AFTER a green `checks` pull_request run on their final head. None merged before a run finished or with no run: the lint-pass merge path does not appear in the sample.
- (a) ready to run start: median 0.0 min, sum 24.1 h.
- (b) run start to completion: median 77.0 min, P90 180.8, sum 128.3 h. (75 PRs had two `checks` runs on the final head; the longest was used.)
- (c) green to merged: median 17.1 min, P90 577.1, sum 231.6 h: the largest of the three sums, dominated by a few long waits (four PRs waited 13 to 17 hours; cause not checked: an owner hold or a draft return is possible).
- By day (US Central): Nov 25: 2 merges, median (c) 24.8; Nov 26: 56, 39.7; Nov 27: 3, 7.8; Nov 28: 19, 4.2.
- Largest (c): PR 3931 1036 min; PR 3894 1030; PR 3872 826; PR 3916 822; PR 3932 786.
- From the catch-up plan's refuter: main moved a median of 4 commits (P90 28) between a PR's last ready and its merge; only 16 of 152 merges since Nov 23 landed a tree equal to the tested head.

## Reading, corrected
"A lone PR reaches main in 8 to 10 minutes on the lint path" does not describe practice: every one of the 80 waited for a full run (median 77 min) and then a median 17 min more. So "the queue adds 30 to 40 minutes to each merge" was priced against a path nobody takes. A queue with one full run per entry costs about what each PR already pays, and removes the catch-up re-runs and the green-to-merge wait, and tests the tree that lands.
