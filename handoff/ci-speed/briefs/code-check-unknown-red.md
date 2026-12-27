# Lane `lane/code-check-unknown-red`: the shared code check goes red in CI when a read of it is unknown

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: lane/full-history-blobless (pull request 5980), which changes the same file; its `Unread` and its rename read stay.

**Why.** Hole 39 of /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md, debt docs/debts/child-unread-is-clear.md. The owner, 14:57 CST Dec 26, 2026: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". Decision ci-unknown-is-red: a CI check that cannot read its input exits non-zero. `actions/code-check` prints `comment check: unknown`, `list-lines check: unknown`, `scope-before-subject check: unknown` and `list shrink check unknown` and can still end green.

**The work.** With env CI set, each `unknown` of actions/code-check/code_check.py ends the step red, with a line that says what could not be read and the edit that clears it (such as fetch-depth 0 with the blob filter). On a person's computer it stays a printed unknown that fails nothing.

**Settle in the plan:**
1. List every place that prints unknown or skips (`No base is a skip`), and say for each: a failed read (red in CI), or a check that has nothing to judge on this event (no base on workflow_dispatch, schedule or a push with no range). Nothing to judge must not go red, but it must say so in plain words, never "unknown" and never silence. ios-adblock .github/workflows/checks.yml:193 is the real case: the base is empty on workflow_dispatch, its only trigger.
2. The reach. Each child repo that calls the shared code check pins it by a SHA or by `stable`: read the workflows of the six clones, and say per repo and per call what turns red on the day it lands (depth, event, inputs). A repo that would turn red gets its edit named in the report, for the parent to pass on. Never an exception in the shared tool for one repo.
3. This repo's own calls: the draft, ready, queue, push and daily runs.

**Files.** actions/code-check/code_check.py, its action.yml when an input is needed, actions/code-check/test_action.py. The helper modules it loads keep their own answers.

**Records.** Debt child-unread-is-clear: rewrite its Retire line so that it names the one test class of actions/code-check/test_action.py that shows it; keep `Holes: 39`; do not delete it. The sentence of ci-hygiene step 3 or the action's README, where one becomes false.

**Done when:** each unknown is red first with CI set; controls pass (no CI, nothing to judge, a full read); the report names each child call and what it will do.
