# CLAUDE.md drops the prose of a rule that a guard or check enforces

## Ruling

Owner, 2026-10-16 23:53 CDT and 2026-10-17 00:40 CDT:

- Delete the prose of each guard or check rule.
- Keep a reminder of 3 words or fewer where agents hit the guard often.
- A kept rule may be reworded when the result has fewer lines and words and keeps the current reason (owner answer, 2026-10-17 12:53 CDT; decision `cull-rules`).
- Owner, 2026-12-12 15:54 CST, on rulings: "why? if i ruled it, its changed, no re-checking". A newer ruling of the owner's changes the decision it touches. The record is rewritten and acted on, with no re-check (rule `outcomes-stale-decision-protocol`).
- Owner, 2026-12-12 15:57 CST, sign-off: "yes" to the three shorter rule texts (root CLAUDE.md, the reply style, `.claude/CLAUDE.md`), with the one deletion: the rule that a pull request comment wakes a session. Owner, 2026-12-12 15:49 CST, on that deletion: "good". The same time, on the old rule that a merge waits for his named act: "stale".
- Owner, 2026-12-12 14:43 CST, relayed by the coordinator: "Have one agent (or even a sub-session if trul ynecessary) to condensify our two claude.md? or not right now"
- Owner, 2026-12-12 14:50 CST, relayed by the coordinator: "have the claude.md brief planners write the claude.md tightly. it can follow these best practices in its writing to help draft a good claude.md rewrite: Answer first, one idea per sentence, everyday words, one name per thing, nothing nobody asked for. Write it in the spirit of ASD-STE100"
- Owner, 2026-12-12 15:11 CST, relayed by the coordinator: "rules may had grown stale in claude.md, so don't just diff without thinking the rule changes were right/wrong btw"
- Re-kind an `unmechanized` rule to `judgment` when its reason already says no check can judge it. `judgment` means no exact check can judge the rule. A model hook that comments on a reply is not an exact check. A reason that says no check reads the rule yet stays `unmechanized`.
- Owner, 2026-10-17 02:28 CDT: merge the second lane although it scored zero net value at review round 3. Its one opened safety hole comes from the deleted rules themselves.

Owner interview, 2026-10-17 (00:44 to 01:55 CDT), per rule:

- `roles-model-per-role-table`: delete only the sentence "An unlisted agent runs Sonnet, and that needs no word." Row kind `unmechanized`.
- `roles-workers-never-spawn`, `git-wait-for-required-checks`, `git-draft-until-reviewed`: delete prose, anchor and row.
- `shared-trees-no-machine-wide-kill`: keep only the two sentences on killing and restarting. Keep anchor and row.
- `verification-recovery-independent-of-state` and `reports-no-report-when-nothing-landed`: keep the text. Row kind `unmechanized`.
- `speak-cite-id-plus-gloss`: keep.
- `output-write-in-ste`: separate lane.

Why not every guarded rule: `CLAUDE.md` loads in every repo, and a check that is only a test or a CI step here enforces nothing in another repo. Several guards cover only part of their sentence. `RULE_FLOOR` in `lint/rule_audit.py` is the anchor count. Update it when a rule is removed on purpose.

Kind: process
Home: rule:outcomes-mechanize-rules
