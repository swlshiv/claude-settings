# PR 4126 trace line: verify and plan (Plan agent, 11:10 CST Dec 1, 2026)

## Task brief (word for word)
Task: verify one measured claim about draft PR 4126 of swlshiv/claude-settings and plan the form of its printed trace line. Read only; no build, no branch switch in C:\Users\ShivamSemwal\Clones\claude-settings (fetch, then read `origin/` refs with `git -C`, and the PR with `gh pr view 4126 --repo swlshiv/claude-settings --comments` and `gh pr diff 4126 --repo swlshiv/claude-settings`).

Background. On Windows the merge tool's two scratch cleaners remove leftover scratch folders. `held_by_live_process` (merge/merge.py) decides whether a live process still holds one. The owner ruled (08:59 CST Dec 1) that a folder may be removed even when a process could not be read and its parent chain could not be climbed, and asked: "this is fine and if we run into that rare bug, ideally we're easily able to surface from our own work that bug so it's like easy to know that it was this debt that was the cause". The lane built one printed line per removal naming the path and the debt `windows-merge-dead-pid-trees`, fed by an `unsettled` list.

The claim to verify (lane finding F3, PR comment 7316272289): on this PC, 247 of 255 unreadable pids land in `unsettled` on a dead-owner removal, and the unreadable list does not depend on the path, so the line prints on nearly every Windows scratch-cleaner removal, not only in the rare case.

Do:
1. Read the PR's code and say whether the claim follows from it: what makes a pid "unreadable", why the list is path-independent, and whether 247 of 255 is plausible on a normal Windows session (which processes are those: system, other users, protected). You may run a read-only probe of process readability on this PC if the code has one you can call without writing; otherwise mark it unmeasured.
2. Judge against the owner's outcome and rule verification-cry-wolf-guard-is-spent (a signal that fires when nothing is wrong is spent).
3. Plan two or three forms, each with what a reader sees when a checkout really vanishes, its noise per day (measured or unmeasured), and its cost: (a) per removal as built; (b) once per sweep with a count; (c) a narrower trigger that prints only when the unreadable process could plausibly hold THIS folder (for example its start time is after the folder's creation, or it is in the session's own process tree, or it is not a system process), if the code can tell; any simpler route you find.
4. Recommend one, with the red test that would prove it and the one bounded proof command.

Rulings as arguments: the settled form is Windows only and the Mac must not change (gate near merge/merge.py:3320); watching must cost less than what it watches; a log needs a named reader.

Report cap: 40 lines. Premises first, each marked measured, read or assumed, with file and line.

## Plan (word for word)
**Verdict: claim F3 holds, and the line as built is spent.** A fresh probe on this PC gave 243 of 262 unreadable pids unsettled against a dead owner, close to the lane's 247 of 255. Comment 7316272289 did not appear in `gh pr view --comments` (only four review-record comments did), so I read the claim from the PR's debt-record diff.

**Premises**
1. **Read:** a pid is "unreadable" when `process_cwd` returns None, meaning `OpenProcess(QUERY_INFORMATION|VM_READ)` or a PEB read failed (`janitor/sweep.py:1256-1340`, list built at `:2599-2627`).
2. **Read:** the path is used only for the `inside` test; the unreadable list never touches it, so it is path-independent by construction (`janitor/sweep.py:2620-2626`).
3. **Read:** a pid lands in `unsettled` when its climb returns None and it is alive (`merge/merge.py:3332-3338`). The climb returns None at the first parent missing from the table (`:3229-3246`).
4. **Read:** the line prints whenever `unsettled` is non-empty after a removal (`merge/merge.py:3347-3351`, callers `:3369`, `:3392`).
5. **Read:** the Mac cannot change. `settled_only` needs `os.name == "nt"` (`merge/merge.py:3323`), and darwin returns an empty unreadable list (`janitor/sweep.py:2609-2613`).
6. **Measured (11:10 CST Dec 1):** 722 pids, 262 unreadable, 243 unsettled. I replicated the climb inline against local main's `janitor/sweep.py` (45fbe228af) with `python -B`; `merge.py` itself was not run.
7. **Measured:** of the 243, 239 cannot be opened even with limited query rights (user unknown), 1 is session 0 with user unknown, and 3 are own-user (`ctfmon.exe`, `DefenderSessionHelper.exe`, `logioptionsplus_appbroker.exe`). Creation time was readable for 4 of 243. The 239 are presumably system or protected processes; that is assumed, the probe cannot name them.
8. **Measured:** six pids settled False (0, 4 and four others, whose chains presumably end at pid 4 or 0).
9. **Measured:** two back-to-back reads with different paths differed by 37 pids (262 vs 273). I take that as process churn, not path dependence (premise 2).
10. **Measured:** one full read took 0.64 s. 24 cleaner-pattern folders sit in `%TEMP%` now. Removals per day are unmeasured.
11. **Assumed:** a real holder is a child of the merge tool, so same user and same integrity. Its cwd is normally readable, and it is then caught as `inside` and the folder kept.

**Against the owner's outcome and the cry-wolf rule**
- The owner asked that the rare bug be easy to trace to this debt. A line that fires on every removal (243 candidates each time) cannot tell the rare case from the normal one.
- The debt record's own Symptom text already concedes that the line's presence "does not prove the rare case happened".

**Forms**

| Form | What the reader sees when a checkout vanishes | Noise | Cost |
|---|---|---|---|
| (a) Per removal, as built | The same line as on every other removal | One line per removal; rate per day unmeasured | Zero extra reads |
| (b) Once per sweep with a count | "N removals, 243 unsettled", with no path unless listed | One line per sweep that removes anything | A few lines of code; still fires when nothing is wrong |
| (c) Narrow trigger | One line naming path, debt, pid and image name | 0 on this PC (assumed; folder-relative start times unmeasured) | About 15 lines plus one limited `OpenProcess` per dropped pid, well under the 0.64 s read; no file |
| (d) Line on the victim side | The run whose tree is gone names the debt itself | Unmeasured, not designed | A second lane |

- **(c) trigger:** print only when a dropped pid is own-user (`is_current_user_process` is True, `janitor/sweep.py:1689`) and was created at or after the folder's creation time.
- **(c) reader:** no standalone creation-time function turned up; `_is_orphan_windows` (`:1469`) reads creation times inline, so a small reader is needed.
- **(c) why both tests:** own-user alone leaves the 3 login-time processes, which would still print on every removal. The start-time test removes them unless the folder predates login.
- **(c) miss:** a holder running elevated or as another user reads user unknown and stays silent. Accepted under premise 11; state it in the debt record.
- **(d):** it is the only form whose reader is the session that lost the checkout; in (a) to (c) the line prints in the cleaning session's output.

**Recommendation: (c).** It is the only form that stays silent when nothing is wrong and still names the debt. Keep the filter inside the `settled_only` branch so premise 5 holds. Note (d) in the debt record as the follow-up.

- **Red test** (test-author, `lint/test_find_copies.py` beside `:797-853`): `test_removal_under_refused_pids_of_unknown_user_or_started_before_the_folder_prints_no_debt_line`. It is red on 43f600df because the line prints today.
- **Companion test:** an own-user refused pid started after the folder prints one line naming path, pid and `DEAD_PID_DEBT`.
- **Existing tests:** the four one-line cases at `:797-819` need their fake pid made own-user and late-started. The off-Windows cases at `:850`, `:853` stay as they are.
- **Proof command** (runner form assumed, not checked against the repo's convention): `python -B -m unittest lint.test_find_copies -k debt_line`

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py (3277-3392 on `origin/win-cleaners-settled`)
- C:\Users\ShivamSemwal\Clones\claude-settings\janitor\sweep.py (1256, 1469, 1689, 2599)
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\test_find_copies.py (467, 623-877)
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\debts\windows-merge-dead-pid-trees.md (Symptom and Accepted gap)

## Refuter verdict (11:16 CST Dec 1): revise (Sim Manager's summary; full text in the session transcript)
- P4 fails (merge.py:3368, :3391, :3590-3595 on origin/win-cleaners-settled): the line prints only after a FULL removal. On Windows a live process whose current folder is inside the target, or that holds a file open without delete-sharing, stops rmtree and `git worktree remove` from finishing. So in the rare case the folder partly survives and none of forms (a), (b), (c) prints, while files are still deleted under the live process. `drop_worktree` prints its own refusal line with no debt name; for a folder nothing prints.
- P11 pulls against (c): a same-user descendant is unreadable mainly when 32-bit or elevated; `_process_cwd_windows` reads 64-bit processes only (janitor/sweep.py near :1260).
- Simpler route: move the debt name to the partial-removal path. Trees: add `windows-merge-dead-pid-trees` to the refusal line `drop_worktree` prints when it returns False. Folders: in `sweep_dead_folders`, one line when the folder still exists after rmtree. About 6 lines, no new reads. Gate on `unsettled` non-empty, or no gate. Noise: the partial-removal rate, unmeasured (the 24 cleaner-pattern folders in %TEMP% may be these). Gives up: holders whose open files allow delete-sharing.
- Red test: a fake rmtree that leaves the folder, one refused pid whose chain does not settle: one line naming path and debt; none today. The debt record's Symptom text: the line marks a partial removal.
- Form (d), a line on the side that lost its folder: drop; that process is an orphaned descendant with no code of ours in it.
