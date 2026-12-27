# Picks for the refuter (17:59 CST Dec 24, 2026)

Goal: skill compliance-check is right for every child repo, and as much of claude-settings as possible reaches a child by itself. Briefs: start-lines.md, child-quiet.md, lint-names.md, fair-ios.md, fair-ci.md, test-pick.md in this folder, common.md first. Findings: ../qs/comp-items.md and ../qs/delivery.json (`merged.proposals`, `proposalVerdicts`).

For each pick: does a ruling of the owner or a decision forbid it, is the premise true on origin/main, is there a simpler route, does it cost more than it saves?

1. xcode-<N> passes `ci runner` when N is newer than the pinned image's Xcode (fair-ios 1). A test written today pins the opposite.
2. `excel` is n/a in a repo of another kind with no VBA and no macro workbook (fair-ios 2).
3. The old notes file is an optional layout kind (fair-ios 3), though decision one-layout-every-repo lists it as core.
4. Web-only design items are n/a in a Swift-only repo (fair-ios 5).
5. A light `run:` step in a draft lint job passes draft-skip, with the limit stated (fair-ci 1).
6. The lag line at session start and its items (start-lines 1); it is not counted by strict.
7. The any-repo grants line at session start (start-lines 2), a pointer with names, in place of moving the grants into the root CLAUDE.md.
8. The lane lint pass prints what it did not run and refuses nothing (lint-names).
9. The `shared` row of test-pick. degen's api.py picks 211 of 314 suites, and a refuter and the other session say the reach is real, through one base class. Options: (a) the row passes when the picked suites really reach the file, which the check would have to prove itself; (b) the row stays a miss until the owner grants a line in lint/compliance_exceptions.json (decision strict-run, lane 2, not built); (c) the row becomes a note. My lean: (b), because his words were "strict like named exception items", and one granted row is cheaper than a reach prover.
10. New hand rows in the skill, because each costs a reading in every repo. I plan exactly these: main blocks deletion and force-push (inside the existing branch-protection row); no workflow or script merges a pull request outside the merge tool (inside main-by-pr); a child runs the shared checks that fit it: ste-lint, code-check, zizmor, claude-md-cites (one new row); a repo with `requiredChecks` "none" runs its tests at ready (one new row); a folder-only CLAUDE.md section is a path-scoped rule (one new row); a child agent file has no Haiku pin (one new row); root `.tool-versions` (one new ci-hygiene audit item); no check step is made green by `continue-on-error` or `|| true` (one new ci-hygiene audit item).
11. The order: these six lanes and the skill text land first, then a targeted pass over the child repos.
