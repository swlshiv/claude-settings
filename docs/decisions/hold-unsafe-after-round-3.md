# A passing round or fix check ends the review, and after a failed round 3 what works lands and the rest goes in a new pull request

## Ruling

owner, 2026-12-22 23:31 CST, relayed (ruling `own-no-fourth-review-round`, card 1256): "a) Remove them", to the option `a) Remove fourth rounds (my pick). Gain: a failed third round always goes the same way. Lose: a change needing one more try gets split.` There is no round 4, by grant or otherwise. A failed round 3 always goes to the net-value test. The merge tool and the guards refuse a round 4. An old review log with a `Grant` line and a round 4 still parses, so a reader of history reads it, and it never reads done.

owner, 2026-12-22 14:55 CST: "approved" to option c, a fresh judge plus a refuter for the net-value test, where a part they disagree on does not land. Gain: nobody grades their own work. Lose: two more agent runs.

Owner, 2026-12-12 16:00 CST, "approved", relayed by the Coordinator. The pick he approved, word for word: `Nothing waits (my pick). Gain: one rule for everything, and no parked work. Lose: you don't automatically see a guard that failed three times, though the report will name it.` It rests on his words of 15:52 and 15:56 CST that day: `I thought it's supposed to splice what works from what doesn't, land what did, and hten fix check // new pr of 3 roudns on what failed it` (from memory); `why does this exist as an exception in any way im not a fan i ithnk` (on a guard that nets worse waiting for him); `SKIPPING to round 3? wtf? that doesn't make any sense`; `Approved fixing.` Every change takes one review path: no guard distinction, one net-value measure, no delete-only route (owner, 2026-12-06 21:08 CST: `net-value tests are only for guards? does that make sense?`, `i strongly disagree with making a distinction [safety holes as one kind of worse], it scares me`, `why does delete need a different route then just changes in general?`).

The rules:

- Every change gets round 1. A pass ends review.
- A fix gets a fix check: sonnet, on every PR (owner item 444 a, 2026-11-08 15:04 CST).
- A failed fix check leads to the next round at the live head: round 2 after a failed round 1, round 3 after a failed round 2 that no fix check has passed. It never leads to a later round. After a passed round 2, a failed fix check leads to no round 3: the change goes into a new pull request, which starts at round 1 (owner, 2026-12-24 16:33 CST, typed in the CI wake fixes session's chat: "no", option b of page item 1334, to the question "Which do you want when a small fix made after a passed round 2 fails its check?"). The same holds after a failed round 2 whose fix check passed, since that pass ended the review too (this record's reading of the ruling, not his words). In every other case it leads to no new lane. A diff wider than the finding is no fix check: it starts a new lane at round 1.
- Round 3 comes only after a round 2 FAIL with no passing fix verifier.
- After a failed round 3, land what works. What still fails, or makes main worse on net, goes into a new pull request with its own three rounds, which starts at round 1. No change is held or parked for the owner: the merge tool, the records and the reviewer's text have no held state.
- A fresh judge and a fresh refuter run the net-value test. Fresh means an agent that did not build or review the change. The test judges semantically which part may land: what it makes worse on main against what it makes better. A part with zero or positive net value may land (owner, 2026-10-29 16:33 CDT), unless the judge and the refuter disagree on it (owner, 2026-12-22 14:55 CST). A part that makes main worse on net does not land, and nothing overrides that, not an owner grant and not an `Owner accepted` line (the form has none). The merge tool reads a negative Net value as open and never done.
- A safety hole is one kind of worse finding, weighed like any other. It is never a named kind. An act counts as worse only if Claude could write it by mistake (`guard-guards-mistakes-only`).
- A whole change that cannot be split (one part, net worse) does not merge. Its fix is the new pull request.
- The report names each change that failed three rounds.
- There is no round 4.

Owner, 2026-10-15 12:00 CDT. The owner's words:

- `i basically don't want worse things merging to main, but if something has made an improvement to main and it's just still unfinished then it's still good to merge to main (so say the work was 6 safety holes from before it started to now becoming 3 after the rounds, that's good to merge to main)`
- `considering AI is judging this, we can have it be that the evaluation is moreso semantic value like if our net expected value is positive the change is allowed`

`roles-review-cap-three` (a change gets three review rounds, in the `shiv-stylisms` output style) holds the short rule. This record is the home of the round rules and holds what that rule lacks:

- The rounds, in one place (owner, 2026-11-10 15:44 CST, relayed by the retrospective session, corrected 16:07 CST, item 471 a). Words: `yeah i never wanted round 3 if it passed earlier and was so confused to see that it was occuring`; `agreed A -- can look into the sonnet noise thing later`.
  - A round that passes ends review. A change that passes round 1 or 2 is done and takes no round 3.
  - A round 2 FAIL is open: it gets round 3.
  - A fix verifier PASS ends review after any round, a failed round 1, 2 or 3 too. A negative net value still does not land.
  - The net-value test runs after a failed round 3, for every change, run by a fresh judge and a refuter. It tells which part may land.
  - Every round and the net-value test read the whole diff against main. Only a fix check reads the delta, `git diff <reviewed head>..<head>`. Why: a whole-diff round 2 caught 2 of 14 blocking defects in new places (PR 3584, CI skip for untouched steps; PR 3525, the Facts-line check). Consultant pick a, 2026-11-18 11:32 CST.
  - The merge tool is the code home of these rules (`review_state` in `merge/merge_review_read.py`). Decision `pr-review-record` holds the form and the done rules. Its changed-head route is in its section The review a changed head owes.
  - The owner's relayed words, 19:45 CST Nov 17 (`land their findings`), sit in roadmap step `repeated-findings-count`, which counts findings a later round repeats.
  - That step counted 1 of 22 findings named in round 2 or 3 as a strict repeat, at 20:36 CST Nov 17. It is a floor, not a rate.
  - Its follow-up, an id per finding, is the Findings rule in `agents/reviewer.md`.
  - Not decided: whether round 1 runs Sonnet for every logic change. Deferred, as the owner said.
- The judgment is semantic.
- A change that turns an ask on main into a refusal closes a safety hole. Like any finding, that counts as better.
- Red CI is not a safety hole. Split the change instead (owner, 2026-10-15 13:40 CDT).
- A part with zero or positive net value merges on green. Only a part with negative net value, or one the judge and the refuter disagree on, does not land (owner, 2026-10-29 16:33 CDT, option a; a disputed part: owner, 2026-12-22 14:55 CST). `Net value:` records a disputed part as `negative`, which the merge tool reads as open, and records `zero` or `positive` only for a part both agree on. The owner's words: `i thought its zero and greater not just positive that r permitted`.
- Owner, 2026-11-03 22:24 CST, Cockpit item 203 a, in every repo: a small fix to a round's finding gets one short read, a fix check, and then merges. Incident: degen page item 83, where five PRs waited about 2 hours (degen D10, a record in that repo, not read here). The definition:
  - A fix check is a fresh reviewer that reads only `git diff <reviewed-head>..<head>`. After a merge from main, it judges size from `git diff origin/main...<head>` only (item 401 a, owner, 2026-11-08 06:08 CST). It confirms the diff fixes the named finding and adds nothing else.
  - PASS: the head merges on green, with no further round, after a passed round, for every change (owner page item 741, 2026-11-13 13:29 CST, and the owner's 14:01 CST ruling below). No net value is owed then. After a failed round of any number, the PASS reads done unless the net value is negative.
  - FAIL: the next round at the live head (round 2 after a failed round 1, round 3 after a failed round 2), or a new pull request at round 1 once review had passed at round 2 or at a fix check after it. After the final round no round is left, and the record stays open. A diff wider than the finding is no fix check: it starts a new lane at round 1.
  - A fix verifier is not a review round. It runs the model of the `fix verifier` round row (`agent-model-cap`), on every PR (owner item 444 a, 2026-11-08 15:04 CST). The spawn hook sets that model per spawn (`agent-model-cap`, The fill), and the merge tool refuses a fix verifier record that names another model. Its brief starts with the `Fix check` marker and carries no `Round N of 3` marker.
  - Owner item 271 b, 2026-11-05 21:31 CST: a fix check may follow a FAIL in any round. The design-reviewer hold (decision `pr-review-record`) stays.
  - A passing fix check is the review of the new head after any round, for every change. A fix check does not run the net-value test (owner, 2026-11-05 08:41 CST, typed in the lane; page item 232 a).
- Owner, page item 741, 2026-11-13 13:21 and 13:29 CST, and 14:01 CST ("just stopping round 3 if earlier rounds already solved a problem"): a passing round, or a passing fix verifier after a passed round, reads done for every change. No round 3 runs and no net-value test is owed after that pass. Owner, 18:35 CST (relayed), changed the rest: a passing fix verifier after a failed round 1 or 2 reads done too. A negative net value still does not land. Round 3 runs after a round 2 FAIL with no passing fix verifier. `pr-review-record` (the review log form) and `round_three_refusal` (the merge tool's round 3 check, in `merge/merge.py`) follow it. Owner, page item 833 a (done at a passing fix verifier), 2026-11-14 15:01 CST, confirms only the pass case: a change that failed round 1 and passed its fix verifier is done, with no round 3 and no net-value test. At round 3, a change gets the net-value test, and the rules above hold for it. A round FAIL with no passing fix verifier is open.

Why: the owner does not want worse changes on main, and does want partial progress merged. A part that takes main from 6 safety holes to 3 may land. Holes that main already has do not count against a change. Only what a change makes worse on main counts against it. What it makes better counts for it. Protected outcome: no merge leaves main worse on net, no open finding that Claude is likely to hit stays out of sight, no change is parked for the owner (the report names each change that failed three rounds), and nobody grades their own work.

Kind: process
Home: rule:roles-review-cap-three
