# Lane `lane/ready-rows-once`: with CI off, the ready rows run once, at the ready mark

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too), then ready-checks-at-merge.md in this folder. This lane stands on branch lane/ready-checks-at-merge and lands together with it, in one pull request.

**Why.** That branch makes the lane lint of a repo with CI off run `merge.readyChecks` too. In q_max the rows take 197 to 227 s without a test step and 964 to 1,055 s with it, on two changes that touch many tests (q_max's own logs, Dec 25, 2026; a normal app change was not measured). A lane lint alone takes 101 to 117 s. Two of four pull requests ran three lints, so on such a change three lints would cost about 32 minutes more. The rows need to run once in the normal flow, and again only for a commit pushed after the ready mark. That is the gap.

**The pick** (this session's, Dec 26, 2026; a refuter read it at 071eec113b: "holds with changes"; the changes are below, and they bind):

1. **`lane_lint` on a DRAFT pull request, under "none" with `readyChecks` declared: skip the rows.** Print one line that says they are owed at `merge N --ready`. Its PASS comment has no `Ready checks: PASS` line, so `--confirm` does not count it. On a pull request that is no draft, the lint runs the rows, as the branch does now.
2. **`--ready` adds the line, and only for a head that lint has read.** After all rows pass, post the PASS with the line for the live head, but only when a PASS without the line names that head, or carries to it by the rules the join already uses (`lint_carried`: a clean merge of main on top, a replaced source included). When the linted head differs, the comment names it. With no such PASS, post nothing and say to run the lane lint first: `--ready` needs no lint PASS today, so a line posted alone would let a head merge that lint never read.
3. **Place.** Post after every row passed, and before the two tool paths that can leave the ready mark to a person: the claim stop and a failed `host.ready`. Use the login and the failed-post text that `lane_lint` uses. A failed post is said, and the pull request stays a draft or the text names the lane lint as the remedy: never a silent ready mark that `--confirm` then refuses.
4. **Readers** (`--reviewed`, `--audit-prs`, the ready batches): show a draft's PASS without the line as "ready rows owed", not as "no lint".
5. **Records.** Decisions private-repos-no-ci and lanes-run-no-full-ci-job, item 8 of actions/stamp/README.md, the "none" lines of skill ci-hygiene: when the rows run, the measured cost above, and what this gives up: on the default base `--ready` tests the head's own tree, while the lint of the older branch text tested the merge with main. Correct each sentence of the older branch that says the rows run at each lint.

**The one gate stays** the lane-lint PASS on the live head (owner pick, page item 1025 b, 2026-12-07; decision private-repos-no-ci). `--confirm` gets no gate of its own and runs no test.

**Red cases first:**
- a draft lint runs no row, posts a PASS without the line, and says that the rows are owed;
- `--ready` on a linted draft whose rows pass posts the line, and `--confirm` then counts it;
- `--ready` with no lint PASS posts nothing and names the lane lint; `--confirm` refuses;
- a clean merge of main between the lint and `--ready`: the line is posted for the live head, and names the linted one;
- a commit pushed after the ready mark: the lint runs the rows, and a failing one refuses;
- a ready mark set by hand, and the claim stop: `--confirm` refuses, or counts the posted line, never in between;
- a failed post at `--ready`;
- a draft returned to draft and marked ready again with the same head, and with a new head.
Controls: "first-proof", a check list, and "none" with no `readyChecks` keep today's text byte for byte. The mutant that drops the "a PASS without the line must name this head" test dies.

**Failure classes.** A text that says a row ran when it did not. A head that merges with rows that never ran on it, a clean merge of main aside. A second lint that the older branch did not need.
