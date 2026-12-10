# A passing round or fix check ends the review, and a change whose round 3 fails gets the net-value test

## Ruling

Owner, 2026-12-06 21:08 CST, typed in the Coordinator's chat. The owner's words:

- `net-value tests are only for guards? does that make sense?` Answer: no. The net-value test covers every change.
- `i strongly disagree with making a distinction [safety holes as one kind of worse], it scares me`. Answer: one measure only, net value, judged semantically.
- `why does delete need a different route then just changes in general?` Answer: delete-only has no route of its own.

The ruling (it replaces the 2026-10-17 delete-only route, the 2026-10-25 PR 571 carve-out, the guard path list and the 2026-11-05 guard-field FAIL):

- Every change gets round 1. A pass ends review.
- A fix gets a fix check: sonnet, on every PR (owner item 444 a, 2026-11-08 15:04 CST).
- Round 3 comes only after a round 2 FAIL with no passing fix verifier, or a round 1 FAIL whose fix verifiers all FAIL.
- After a failed round 3 there is one net-value test. Zero or positive merges. Negative is held (owner, 2026-10-29 16:33 CDT).
- The test judges semantically: what the change makes worse on main against what it makes better. A safety hole is one kind of worse finding, weighed like any other. It is never a named kind.
- An act counts as worse only if Claude could write it by mistake (`guard-guards-mistakes-only`).

Owner, 2026-10-15 12:00 CDT. The owner's words:

- `i basically don't want worse things merging to main, but if something has made an improvement to main and it's just still unfinished then it's still good to merge to main (so say the work was 6 safety holes from before it started to now becoming 3 after the rounds, that's good to merge to main)`
- `considering AI is judging this, we can have it be that the evaluation is moreso semantic value like if our net expected value is positive the change is allowed`

`roles-review-cap-three` (a change gets three review rounds, CLAUDE.md) holds the short rule. This record is the home of the round rules and holds what that rule lacks:

- The rounds, in one place (owner, 2026-11-10 15:44 CST, relayed by the retrospective session, corrected 16:07 CST, item 471 a). Words: `yeah i never wanted round 3 if it passed earlier and was so confused to see that it was occuring`; `agreed A -- can look into the sonnet noise thing later`.
  - A round that passes ends review. A change that passes round 1 or 2 is done and takes no round 3.
  - A round 2 FAIL is open: it gets round 3.
  - A fix verifier PASS ends review after any round, a failed round 1, 2, 3 or 4 too. A negative net value still holds the change.
  - The net-value test runs after a failed round 3, for every change. It is the one check for a case that cannot finish at once.
  - Every round and the net-value test read the whole diff against main. Only a fix check reads the delta, `git diff <reviewed head>..<head>`. Why: a whole-diff round 2 caught 2 of 14 blocking defects in new places (PR 3584, CI skip for untouched steps; PR 3525, the Facts-line check). Consultant pick a, 2026-11-18 11:32 CST.
  - The merge tool is the code home of these rules (`review_state` in `merge/merge.py`). Decision `pr-review-record` holds the form, the done rules and the owner's round 4 grant, and its changed-head route is unchanged. The tool still reads the `Kind` line (only `docs-only` matters) and skips a stale `Guard or check` line after it, until a later step brings it in line with this record.
  - The owner's relayed words, 19:45 CST Nov 17 (`land their findings`), sit in roadmap step `repeated-findings-count`, which counts findings a later round repeats.
  - That step counted 1 of 22 findings named in round 2 or 3 as a strict repeat, at 20:36 CST Nov 17. It is a floor, not a rate.
  - Its follow-up, an id per finding, is the Findings rule in `agents/reviewer.md`.
  - Not decided: whether round 1 runs Sonnet for every logic change. Deferred, as the owner said.
- The judgment is semantic.
- The owner's grant can allow work on a held change. A merge still needs zero or positive net value. The one exception is a loss the owner accepted in a ruling that the tool's `Owner accepted` line on the record cites, for that PR and that head only.
- A main ask that the change turns into a refusal closes a safety hole. Like any finding, it counts as better.
- Owner acceptance of a held change goes by a recorded ruling named `own-<PR>-<letters>` for the PR it accepts (`own-3381-a` is PR 3381's: relayed by the coordinator, not typed by the owner). The review record cites it in an `Owner accepted` line, and the record then reads as at Net value zero, for its Head only: a clean merge of main does not carry the lift. The entry must be open and checked, and name its own id, at `origin/roadmap`, or the hold stands.
- Owner, 2026-10-15 13:40 CDT: a held change that is red in CI gets no red-CI split. A change that is not held keeps the split (red CI is split, not a safety hole).
- Owner, 2026-10-29 16:33 CDT, option a: a change with zero or positive net value merges on green. Only a change with negative net value is held. The owner's words: `i thought its zero and greater not just positive that r permitted`.
- Owner, 2026-11-03 22:24 CST, Cockpit item 203 a, in every repo: a small fix to a round's finding gets one short read, a fix check, and then merges. Incident: degen page item 83, where five PRs were held about 2 hours (degen D10, a record in that repo, not read here). The definition:
  - A fix check is a fresh reviewer that reads only `git diff <reviewed-head>..<head>`. After a merge from main, it reads only `git diff origin/main...<head>` for size (item 401 a, owner, 2026-11-08 06:08 CST). It confirms the diff fixes the named finding and adds nothing else.
  - PASS: the head merges on green, with no further round, after a passed round, for every change (owner page item 741, 2026-11-13 13:29 CST, and the owner's 14:01 CST ruling below). No net value is owed then. After a failed round of any number, the PASS reads done unless the net value is negative.
  - FAIL, or a diff wider than the finding: the fix starts a new lane at round 1.
  - A fix check is not a review round. It runs on sonnet, on every PR (owner item 444 a, 2026-11-08 15:04 CST). The orchestrator sets sonnet per spawn, and the merge tool refuses a fix-check record that names another model. Its brief starts with the `Fix check` marker and carries no `Round N of 3` marker.
  - Owner item 271 b, 2026-11-05 21:31 CST: a fix check may follow a FAIL in any round. The design-reviewer hold (decision `pr-review-record`) stays.
  - A passing fix check is the review of the new head after any round, for every change. A fix check does not run the net-value test (owner, 2026-11-05 08:41 CST, typed in the lane; page item 232 a).
- Owner, page item 741, 2026-11-13 13:21 and 13:29 CST, and 14:01 CST ("just stopping round 3 if earlier rounds already solved a problem"): a passing round, or a passing fix verifier after a passed round, reads done for every change. No round 3 runs and no net-value test is owed after that pass. Owner, 18:35 CST (relayed), changed the rest: a passing fix verifier after a failed round 1 or 2 reads done too. A negative net value still holds the change. Round 3 runs after a round 2 FAIL with no passing fix verifier, or a round 1 FAIL with one or more fix verifiers that all FAIL (a failed fix verifier stands in for a failed round 2). The round 1 route is a consultant pick, 02:04 CST Nov 15, that can be undone. The owner's 18:35 CST ruling names round 2 only. `pr-review-record` (the review log form) and `round_three_refusal` (the merge tool's round 3 check, in `merge/merge.py`) already follow the route. Owner, page item 833 a (done at a passing fix verifier), 2026-11-14 15:01 CST, confirms only the pass case: a change that failed round 1 and passed its fix verifier is done, with no round 3 and no net-value test. At round 3, a change gets the net-value test, and the rules above hold for it. A round FAIL with no passing fix verifier is open.

Why: the owner does not want worse changes on main, and does want partial progress merged. A change that takes main from 6 safety holes to 3 merges. Holes that main already has do not count against a change. Only what a change makes worse on main counts against it. What it makes better counts for it. Protected outcome: no merge leaves main worse on net, and no open finding that Claude is likely to hit stays out of sight.

Kind: process
Home: rule:roles-review-cap-three
