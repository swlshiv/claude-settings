# A clash of guard section numbers is red before ready

## The ruling

Question: how does a branch learn that another branch took the same guard test section number? Ruling: the step `Record slug length` joins `merge.readyChecks` in `.github/stamp.json`, and the fault names every file on the number and the next free one. The step already refuses two section files on one `# section <n>` number over the whole tree (`lint/check_record_slugs.py` `section_faults`, header read by `lint/_guard_sections.py`). It ran in the CI run only, so a draft that went ready on a tree older than main met no clash.

Limit: the ready step does not read the section files of other PRs as held numbers. So if two PRs are both marked ready before either lands, both pass the step. The merge tool closes that window at `merge N --confirm`. Both reads sit in `merge/merge.py` and read the header through `lint/_guard_sections.py`.

- `section_clash` runs before the claim, any wait and any push. It reads the base tip's section files and refuses a head that adds a section file whose number the tip holds.
- `queue_clash` runs at enqueue, under the merge lock. It also reads the section files each merge-queue entry ahead adds, and refuses a head that adds a number an entry ahead holds. A rename counts as an add, so a renumbered section file holds its new number. A file holds no number if an entry renames it away, deletes it or only edits it.
- A file the head renames away or deletes holds no number, and a head that only edits a section file adds none.
- A read that cannot run, or a missing guard runner, refuses as UNKNOWN with nothing claimed, pushed or enqueued (rules `verification-report-unknown-reads` and `git-red-main-reverts`).

Section numbers stay unique and ties are out (owner, 21:46 CST Dec 16, 2026). The enqueue check is the fix chosen for the queue (owner, 22:56 CST Dec 16, 2026).

What stays open:

- A clash that appears after the check. The lock ends with the enqueue call, and a branch outside the queue is not read. The enqueue check compares the head with the entries ahead only, never with main. Main may take a number after `section_clash` ran, in the same confirm run. That number passes the enqueue. Such a clash shows only as a red run.
- A header-number edit. A branch may edit the `# section <n>` line of an existing section file to a number that another PR holds. That branch adds no file. So neither merge-tool read sees the edit, and no queue case covers it. Three checks still catch it. The name-versus-header fault (`lint/_guard_sections.py` `faults`, read by `hooks/test_guard.py` `load_sections`) fires because the file name keeps its old number. `Record slug length` is in the ready checks of `.github/stamp.json`. The merge-group run turns `code` and `guard` on for `tests/guard/*` (`.github/scripts/ci-scope.sh`). The PR's own run can skip them. A line-1 `# section <n>` edit reads as a comment-only change (`lint/comment_only.py`). So after a green head, `ci-scope.sh` turns every test flag off, and `Record slug length` does not run. The fix is to count a section-folder line-1 header as code in `lint/comment_only.py`. It is not built here.
- A cloud session, for an entry past the queue's build window. It reads the entries from their queue branches, and a later entry has none (decision `merge-lock`).
- A hand renumber after a refusal. The refusal names the free number, and the branch renames its file and header by hand.

- The ready run takes the tree the draft step would push, after it has merged main. A branch whose sibling already landed is red there, and the second branch renumbers before it is marked ready.
- An unreadable read is red in the ready run, never a pass. The step sets `CI` on its own `env:` in `.github/workflows/checks.yml`, so `lint/check_record_slugs.py` exits 1 on UNKNOWN there, as decision `ci-unknown-is-red` has it in CI. A local run of the script with no `CI` stays exit 0 on UNKNOWN, as that decision rules.
- The fault reads `section number N is on 2 section files (a.py, b.py); the next free number is M`. M is one above the highest header in the folder, so on the merged tree it is free.
- `hooks/test_guard.py` `load_sections` reads the same fault text, so a run of the guard suite names the same pair.

## Incident, risk and cost

Incident: 2026-11-20 23:15 CST, PRs 3755 and 3756 each took section 43723 as the next free number on main. Again 2026-11-22: open PRs 3781 and 3784 each took 43725. Each branch counted from its own checkout, and nothing read the other. Risk kind: named incident. Harm: a red run after the first lands, and a renumber by hand on the second.

Sections could take the number from the merge tool's claim, which numbers record files at merge (`.github/stamp.json`, decision "One shared parser, not four claim tools"). That is not done: a section file's number is inside the file and its name, and the claim commit rewrites cites in `*.md` only. The merge tool refuses the clash instead, and the branch renumbers by hand.

Cost: the ready run and the lane lint run the whole step, not the section read alone: one read of the section folder on disk with no outside call, then the reads the step always makes (a diff and a merge base against origin/main, and a show of each changed note or debt file, a count that grows with the diff and is unmeasured). The merge tool's check at each confirm makes five git reads (counted from `section_clash`, not pinned by a test): two diffs (added and deleted section files against the base tip), one ls-tree of the tip's section folder, and two cat-file calls (the tip's section files, the head's added ones). The ls-tree and the cat-file calls run only when the head adds a section file. The enqueue check (`queue_section_clash`, called from `queue_clash`; counted from the code, not pinned by a test) adds, inside the merge lock: one diff of the head's added section files, and when the head adds one, one cat-file call for the head's files, one diff per entry ahead and one cat-file call per entry that adds a section file. The ls-tree of main's folder and its cat-file call run only on a clash. No fetch runs. The added lock time is unmeasured. No process is left running and no file is written. Not pinned beyond `lint/test_check_record_slugs.py` and the `ClaimSectionNumber` cases in `merge/test_merge_claim.py`.

Reader: the draft step's `fail Record slug length` line, the CI step of the same name, and the merge tool's refusal at confirm (a clash, or UNKNOWN when a read or the guard runner fails).

Kind: process
Home: merge/merge.py
