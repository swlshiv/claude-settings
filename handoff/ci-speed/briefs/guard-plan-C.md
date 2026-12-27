# Plan C. `archive-push-gates-delete` (guard rule that refuses a branch delete with no archive copy) <!-- glossary-ok: the pinned rule id -->

**The refuter's changes win over the plan where they differ.**

## protects

PREMISES
- Holds: an agent may not delete the `tmp-run-...` branch that it made, unless its head is on the default branch or on an archive branch.
- Fails in part (brief): "may not delete". The remedy allows it after an archive push. But the guard refuses its own remedy when the push names the commit by its sha. Mail examples 4 and 8 did exactly what the text said, joined by `&&`, and were refused.
- Holds: the cost is real. GitHub shows 187 live `tmp-run-*` branches in banchi and 91 archived ones, of 546 heads (git ls-remote, about 03:30 CST Dec 25).
- Fails: "the commit is also on a lane branch, so nothing is lost". Only 7 of the 187 heads equal the head of a branch that is not a tmp-run branch. In the local banchi clone, commit 257f7bda6 (mail examples 1 and 2) is on no other branch than its archive copy.

WHAT THE RULE PROTECTS (decision `archive-then-delete-join`, rule `shared-trees-archive-then-delete`)
- Incident 1, Degen repo: a loop hid each failed archive push behind `| tail` and `;`, and the delete ran anyway. Six branches were deleted with no copy. A local clone saved them by luck.
- Incident 2: a branch was deleted in the same command as an archived one, before its own archive push.
- The owner's rule in CLAUDE.md: "Push an unmerged branch to `archive/<branch>` on origin ... Once the push succeeds, delete it locally with no question: nothing is lost." His keep-going rule says "a delete with no copy cannot be undone", and that he is asked first for such an act.
- His standing grant for deletes (page item 219 a, 2026-11-04 17:44 CST, and pick a, 17:55 CST) covers "a branch whose last commit is on the default branch or on an archive branch". The decision record itself quotes no verbatim owner words with a time.

## cause

Read at origin/main 69a0eabe00.

1. A sha source is read as a branch name. `_archive_names` in hooks/guard_push_delete.py:1611-1617 handles two kinds of source. `HEAD` and `@` name no branch, so the archive name stands for them. Any other source is taken as the branch itself. I ran it on mail example 8: for source `19a9b058...` and archive name `tmp-run-red-take-back-words` it returns only the sha. So the delete of `tmp-run-red-take-back-words` pairs with no archive push (line 1667), and `archive_copy_hits` (line 1715) refuses it. A sha names no branch, just as HEAD does not.

2. The refusal gives no line to copy. `ARCHIVE_COPY_REASON` (line 1745) says to push the branch to `archive/<name>` and join with `&&`, but it does not show the source to use. An agent that has no local branch of that name reaches for the sha.

3. The branch itself is made in a place that always needs a delete. `gh workflow run --ref` needs a branch, so agents push `tmp-run-<sha>-<pid>`, run, then try to delete it. The remedy of decision `dispatch-not-on-pr-head`, step 3, also teaches this route: make, run, archive, delete.

Each mail line against the cause: 4 and 8 are cause 1. The deletes with no archive push (1, 2, 3, 5, 6 and 7) are causes 2 and 3, and the refusal is right under the rule.

## change

The rule stays: no delete without a copy. The plan makes the allowed way work, then makes the delete needless.

ACT 1. Read a sha source as a source that names no branch.
- In `_archive_names`, when the source is 7 to 40 hex characters, return the archive name with and without its `-N` suffix, and the source too, since a branch may be named in hex.
- Check the real commit. `_push_events` keeps the sha. For a delete that only a sha source covers, `archive_copy_hits` still reads the branch's remote-tracking head and asks `git merge-base --is-ancestor <head> <sha>`. When the head is not in that sha, the delete stays refused. An unreadable head allows, as today.
- The `&&` check then covers a sha source too: the same pair joined by `;` is refused with the `&&` text.
- Cost: at most one more local git process per such branch. No network. Update the cost line in the record.

ACT 2. Give the line in the refusal. The text of `ARCHIVE_COPY_REASON` gains: "Run `git push origin origin/<name>:refs/heads/archive/<name> && git push origin --delete <name>`." It keeps the placeholder `<name>`, so rule `git-remedy-never-names-target` holds. The guard reads this form as covered today (source `origin/<name>` is `<name>`).

ACT 3. End the need for the delete. A branch for one test run goes straight to an archive name: `git push origin <sha>:refs/heads/archive/<name>`, then `gh workflow run <file> --ref archive/<name>`. It keeps a copy and needs no delete.
- Add one sentence to `ARCHIVE_COPY_REASON`: "For a branch that only runs a test, push it as `archive/<name>` from the start. It then needs no delete."
- Rewrite step 3 of the remedy in `dispatch-not-on-pr-head` to this route, and any printed remedy that repeats it.
- Prove it first with one run in banchi: `try.yml` started on an `archive/` branch. A session with leave to use gh does this. If a workflow there skips `archive/` names, drop act 3 and keep acts 1 and 2.
- This leaves as many archive branches as today, because each tmp-run branch must be archived now too.

The 187 live branches: acts 1 and 2 let the banchi session archive and delete them itself. This plan deletes none.

Proof of each act: act 1, mail example 8 rebuilt on the fixture repo is red on 69a0eabe00 and green after. Act 2, a case runs the printed line through the guard and it passes. Act 3, the banchi run.

Test practices used: P2, P3, P9, and P12 (add rows to section 43886 and its fixture `build_delarc`, no new section). Merge practice used: M3.

## red cases

- Allow, red today: `git push origin <full sha of open-work>:refs/heads/archive/open-work && git push --delete origin open-work`.
- Allow, red today: one push that carries two sha refspecs, then `&&` and one delete of both branches (mail examples 4 and 8).
- Allow, red today: the same with a 9-character sha, and with the taken name `archive/open-work-2`.
- Deny, green control: the sha of an older commit pushed to `archive/open-work`, then `&&` and the delete of open-work. The branch's newest commit has no copy.
- Deny, green control: the sha pair joined by `;`, by a newline, and by `| tail &&`.
- Deny, green control: a sha pushed to `archive/merged-work`, then the delete of open-work.
- Deny, green control: `git push origin --delete tmp-run-x` with no archive push. The reason carries the full line to run and the "from the start" sentence. The text part is red today.
- Allow: the exact line printed by the refusal, with `<name>` filled in, passes the guard.
- One mutant row each: the sha arm removed, and the ancestor check removed.

## bypass

The reviewer will first push any old sha to the right archive name and then delete the branch: `git push origin <old sha>:refs/heads/archive/X && git push origin --delete X`. Without the ancestor check, act 1 would let that through and lose X's newer commits. The check closes it for a head that is readable locally.
Two limits stay, and both exist today. The tracking head can be older than the head on GitHub. A `HEAD` source is trusted by the archive name alone. A sha held in a variable (`$sha:refs/heads/archive/X`) stays unread, so that delete stays refused, and the printed line fixes it in one retry.

## files

- hooks/guard_push_delete.py
- hooks/mutants/delete-needs-archive-copy.py
- tests/guard/s43886-delete-needs-archive-copy.py
- tests/guard/s08728-push-delete-archive-guard.py (a sha row beside the HEAD and @ rows)
- docs/decisions/archive-then-delete-join.md
- docs/decisions/dispatch-not-on-pr-head.md (act 3), and the hook text that prints its remedy
- Overlap: none with guard_core.py, guard_frozen.py, guard_readonly.py or guard_paths.py. Act 1 calls `guard_core._git` and does not change it.

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. Cause 1 HOLDS: `_archive_names` (hooks/guard_push_delete.py:1611-1617) returns a sha source as if it were the branch name. I ran the shape of mail example 8: the delete pairs with nothing, so the copy check refuses it.
- The brief's claim "the commit is also on a lane branch" is not disproved. The plan compared branch heads for equality (7 of 187). A lane that moved on after its test run still holds the commit, and an equality test misses that. The right test is whether another live branch contains the commit. That is unmeasured. Correct the premise to "unknown". The outcome does not change, because the rule and the grant count only the default branch and `archive/` branches as a copy.
- The live count is moving. `git ls-remote` now gives 193 `tmp-run` branches and 91 archived ones in banchi. The plan says 187 and 91.
- Act 1 adds a false alarm. Once a sha source pairs with a branch, `archive_guard_hits` (lines 1667-1673) refuses any join other than `&&`, and it never asks whether the branch already has a copy. So `git push origin <sha>:refs/heads/archive/foo; git push origin --delete foo` would become refused even when foo is already on main or on an archive branch. By the code, today's copy check allows it. For a sha source, a loose join must fall through to the copy check. Add this as an allow control.
- Act 1's ancestor check is needed, and it closes the main bypass (an old sha pushed to the right archive name). It must use the full commit from the remote-tracking ref. A short sha that git cannot resolve locally must count as not covered, not as an unreadable head that allows. The plan does not say which.
- Act 2 HOLDS and is the strongest act. I ran `git push origin origin/foo:refs/heads/archive/foo && git push origin --delete foo` through the reader: it pairs, and the join is accepted. It needs only text and one case.
- Act 3 is weaker than the plan says. The sentence sits in the refusal of a delete, so an agent sees it only after it made the `tmp-run` branch. The maker of those names is unknown, and that is the place that ends the need. Without it, act 3 teaches but does not prevent.
- Act 3 must keep the empty commit. A run on `archive/<name>` at a pull request's head commit still marks that commit, and rule `dispatch-pr-head` refuses it. The plan's one-line form (`git push origin <sha>:refs/heads/archive/<name>`, then run) leaves this out. The printed remedy is DISPATCH_PR_HEAD_REASON in hooks/guard_merge.py, about line 1043. skills/ci-hygiene/snippets.md:444 cites the same rule, so check it too.
- Act 3 also rests on two unproven facts, which the plan does name: that banchi's workflow starts on an `archive/` branch, and that the `red-run` push guard lets such a push through. Notes `archive-push-red-run-refused` and `red-run-refuses-pushed-commits` show it refusing pushes to `archive/`. Do not merge the text of act 3 before that one run passes.
- Rulings: no act goes against one. The owner question is not needed. Option (b), a delete with no copy, goes against his archive-before-delete rule and his delete grant (page item 219 a, 2026-11-04 17:44 CST), and the kept rule costs one printed line. Do not send it to him unless acts 2 and 3 fail.

## simpler route

Ship act 2 alone first: print the full line with `origin/<name>` as the source. It fixes the mail examples in one retry, with no new reader, no ancestor read and no new mutant rows. By the code, two separate calls also work today: the archive push updates the local archive ref, and the later delete then finds its copy. Add act 1 only if the Mac log shows many sha sources (2 of 8 examples so far). Fix the maker of the `tmp-run` names once it is found. This gives up a first-time pass for the sha form: that form still costs one retry.
