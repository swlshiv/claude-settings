# Pick: when does the lane lint of a repo with CI off run the ready rows?

**Setting.** Branch lane/ready-checks-at-merge (read it at its newest head; brief: ready-checks-at-merge.md in this folder). In a repo whose `merge.requiredChecks` is "none", the lane lint now also runs the repo's `merge.readyChecks`, and `merge N --confirm` counts only a PASS that says `Ready checks: PASS`. `merge N --ready` then skips the rows on a head whose PASS has that line. This closes the gap that a commit pushed after the ready mark merged with no test.

**The measured cost** (q_max's own logs, Dec 25, 2026): the rows take 197 to 227 s with no test step and 964 to 1,055 s with it, on two changes that touch many tests. A lane lint alone takes 101 to 117 s. Two of the four pull requests ran three lane lints, two ran one. Today the rows run once, at `--ready`. With the branch as it is, they run at each lint of a new head, so three lints cost about 32 minutes more than today on such a change. A normal app change was not measured.

**Options.**
- A. Merge the branch as it is, with the cost stated in the record.
- B. The lint of a DRAFT pull request skips the rows and says so; its PASS has no line and cannot carry a merge. The rows run at `--ready`, as today, and a whole ready pass there is what adds the line for that head. A lint of a pull request that is no draft runs the rows, as the branch does now. So the rows run once in the normal flow, and again only for a push after the ready mark, which is the gap.
- C. The rows run at each lint, but a row whose inputs did not change since the last PASS is not run again (a saved verdict per row).

**The session's lean: B.** Reason: it costs nothing in the normal flow and still closes the gap.

**What must hold in any option.** The one gate stays the lane-lint PASS on the live head (owner pick, page item 1025 b, 2026-12-07; decision private-repos-no-ci). No merge passes with rows that never ran on that head, a clean merge of main aside. No text says that something ran when it did not.
