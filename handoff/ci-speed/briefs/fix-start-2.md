# Fix the fix check's findings on lane/child-start-lines, then round 2

Read common.md, start-lines.md and fix-start.md first. The fix check at 396d2d05f81855c3a0679a7f490fd509e13e3c6e was a FAIL for one test fault. F1 to F7 are fixed in the code. Keep every earlier commit of the lane.

## F8, blocks, for the test-author: the fixture cannot commit nothing

hooks/test_session_start.py, `make_in_shape` (near lines 1037 and 1097): its second call writes files identical to HEAD, so `git commit` exits 1 and the subtest "an installed copy of a child in shape" never runs. Commit with `--allow-empty`, or only when something is staged. The subtest must then run and pass at 396d2d05f8. Prove that it still goes red when the installed copy prints a child repo line for a child in shape: show it with a mutant through red-run, not by hand.

## F10, for both: a reason above the step counts

`lag_pins` in lint/compliance_probes.py accepts a reason on the pin's line, or in the comment block directly above that line. Two real files put it one place higher: degen .github/workflows/checks.yml:242 and testflight.yml:62 have the comment block directly above the step (`- name:` or `- uses:` or `- run:`) that holds the pin. Accept that place too: the comment block that sits directly above the first line of the same step. A block above another step, above the job, or separated by a blank line and another key does not count.

A reason must still say why the commit is fixed. testflight.yml:62 says so without the word "pinned" ("fetched at a full commit sha ... so a change there reaches this job only by a commit here"). Read the words that LAG_WHY accepts today. Add the smallest honest form that this real sentence meets, such as "at a full commit sha" or "at a fixed commit". A comment that only names the file or the step is no reason.

Cases (extend the pin case of class ChildLag): the two real shapes clear; a block above the step before it does not; a comment above the right step that gives no reason does not.

## F9, for the builder: a false reason in three places

docs/decisions/strict-run.md (near line 36), skills/compliance-check/SKILL.md ("The strict command") and the strict paragraph of the module docstring of lint/compliance_probes.py say that each lag item is graded by another group or is a fact outside the child's tree. That is false: no other group reads "a merge there runs no test", `readyChecks` or a pinned commit. Say what is true, in one sentence each: strict does not count the `lag` group yet, and those three items have no other reader, so read them in the start line or with `lag`. Change nothing else in SKILL.md: PRs 5793 and 5806 edit the paragraph beside it.

## Proof

ChildLag, SessionStartChildRepoTests, and cases N1 to N3 of hooks/test_cloud_setup.sh pass. `lag` on the six child clones before and after: only degen's two pin lines may change.
