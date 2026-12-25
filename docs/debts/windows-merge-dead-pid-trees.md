# Windows merge trees with a dead pid are kept

- **What.** On Windows the merge tool can keep a dead run's merge checkout.
  The cause is unmeasured.
  CI run 44874786597, a run of PR 3678 on Nov 21, 2026, had 8 failing cases (total unverified here). Its failed jobs were `checks`, `checks-windows-merge-2` and `checks-windows-merge-3`; `checks-windows-merge-4` passed (read from the run's job list). The case count per job is unverified.
  No case failed on Nov 22 or Nov 24.
  The failures are unexplained.
  The cause this debt first named is a holder check that climbs an ended ancestor.
  That cause came from review F2 on PR 3777 and was never measured on Windows.
  It does not explain these failures.
  On Windows, the failing class `StaleMergeTrees` fakes the process reader as an empty list, so the hold check never calls `_descends_from` (read from code).
  Harm: dead checkouts stay on Windows machines.
  The count on the owner's PC is unmeasured.
  Main shows no red, because its push runs skip the Windows merge shards (PR 3777 body).
  That is unmeasured on Nov 25.
- **Symptom.** On Windows the merge tool prints one line only when a scratch removal is partial: something survived it. The line names the path and `windows-merge-dead-pid-trees`. There are two cases.
  Folder: after `sweep_dead_folders` runs `rmtree`, the folder still exists, and the hold read had dropped an unreadable pid whose parent chain it could not climb.
  Tree: when git refuses the removal of a tree that was there, or the folder stays, `drop_worktree`'s refusal line, "could not remove the worktree ... The folder ... stays.", also names `windows-merge-dead-pid-trees`, but only when an unsettled refused pid stood behind the hold read (`sweep_dead_trees` in `merge/merge_trees.py` passes `debt` to `drop_worktree` only when `unsettled` is not empty).
  A partial removal marks the rare case. On Windows a live process's working folder cannot be deleted, so a folder in use survives `rmtree`. A full removal means that no process held it as its working folder; a holder whose open files allow delete-sharing is removed in full and prints nothing. A later "my checkout vanished mid-run" then traces to this debt in one read. The line marks the case. It does not prove the rare case happened.
  A line on every removal is not used. The unreadable pid list does not depend on the path, so on Windows nearly every dead-owner removal would print one. Measure: 247 of 255 unreadable pids landed unsettled at 09:30 CST Dec 1, 2026, and 246 of 257 at about 15:50 CST, each a read-only run of `processes_in` against a nonexistent path on the owner's Windows PC.
  Cost: at most one printed line per partial removal, in a process already running. No log file, no watcher.
- **Where.** The removal step is `drop_worktree` in `merge/merge_trees.py`, which `sweep_dead_trees` calls only for a tree that no live process holds (read from code). Two candidate causes below skip it: the short-name or case difference, and `pid_alive`.
  It ignores the return codes of `git worktree unlock` and `git worktree prune`.
  It reads the return code of `git worktree remove --force`, then runs `shutil.rmtree(tmp, ignore_errors=True)`.
  When that removal was refused on a tree that was there, or the folder stays, it prints one line naming the tree, git's exit code and git's first output line, and returns False. When `sweep_dead_trees` read an unsettled refused pid behind the hold check, that same refusal line also names this debt.
  A tree already gone prints nothing and returns True (`test_dropping_a_tree_that_is_already_gone_prints_no_line_and_returns_true` in `merge/test_merge.py`).
  Candidate causes, all unmeasured: read-only pack and object files that rmtree skips; an open handle from a scanner; a short-name or case difference in the temp path, so `sweep_dead_trees` skips the tree; `pid_alive` reads alive when `OpenProcess` is refused.
  The hold check is `held_by_live_process` and `_descends_from` in `merge/merge_trees.py`. The process reader is `janitor/sweep.py`.
  On Windows, the two scratch cleaners `sweep_dead_folders` and `sweep_dead_trees` read an unreadable pid as a holder only when its parent chain settles at the folder's dead owner (`windows_settled_only`, the form PR 4120 gave the test-temp sweep). An unsettled chain is no holder. Off Windows nothing changes. The gate is `os.name == "nt"` in `held_by_live_process`.
  The janitor's separate inline verdict is in debt `unreadable-pid-verdict-inline`.
  The climb came in with commit d638056337 (Nov 20).
  The loop fix in `_descends_from` returns None (unknown) when its walk revisits a pid, so a looped parent chain holds the folder. `test_a_parent_loop_stops_at_its_first_revisit` in class `DescendsFromTest` in `lint/test_find_copies.py` pins that exit.
  The loop fix explains no Nov 21 failure and retires nothing here.
  The Windows-only case `test_a_real_exited_merge_pid_on_windows_has_its_tree_removed` in `StaleMergeTrees` reads real processes. It has never run. Its first run is CI's Windows job.
  The Linux pins in `lint/test_find_copies.py` fake `_parent_pid` and `pid_alive`, so they prove the reading only on fakes.
- **Accepted gap.** On Windows an unreadable pid holds a folder only when its parent chain settles at the dead owner. A chain through an exited middle process reads None, so the folder is removed while that pid is still alive. Ruling 20a would keep that folder, since the exited middle leaves its link to the dead owner unread, but the code removes it. Off Windows the keep is unchanged. Owner, 08:59 CST Dec 1, 2026, question 21, pick 21a (as built, merge now; gain: done today; lose: that rare running tree can be removed mid-run): "this is fine and if we run into that rare bug, ideally we're easily able to surface from our own work that bug so it's like easy to know that it was this debt that was the cause".
- **Decision.** `leftover-temp-reap`, the nearest decision (a folder stays when its holder cannot be read; Windows checks cwd only).
  No decision names the merge tool's holder check.
- **Retire.** This debt stays open. It closes only when all three show.
  1. A Windows red run shows the real cause. `drop_worktree` prints one line when git refuses the removal of a tree that is there, or when the folder stays. `sweep_dead_trees` calls it only for a tree that no live process holds, so a held tree prints nothing. Still owed: a Windows run where a dead pid's unheld tree is refused or stays, so that line prints. The Windows-only case has never run. A local Windows session or CI can run it (see Ruling).
  2. The keep for a live, unreadable child of a dead owner must hold on every platform. Off Windows it does. On Windows it holds only when the chain settles at the owner, so an exited middle process fails it (see Accepted gap). Review F1 on PR 3777 (head dd56d6ef) tested a live, unreadable grandchild of a dead owner, and its folder was kept. On Windows that holds only while the middle process is live. The first fix, an ended ancestor reads False, was reverted because it let the sweep delete that folder.
  3. The Windows case test_a_real_exited_merge_pid_on_windows_has_its_tree_removed is green on a checks-windows-merge job of a PR run. The close cites that run with a Retire-run line.

## Ruling

Owner, 13:26 CST Nov 22, typed in session session_013NEJKz5AWFJhGvmCUoi6wQ: "given ure a cloud session currently on a linux computer id say just leave as a debt and ill take u local to resolve the rest". A local Windows session resolves it. Linux never shows the gap.

- Owner, 23:50 CST Nov 30, 2026, question 18 pick a: "18. a is approved that only makes sense of an answer inwould pick with my desired mandate of shared savings or learnings right?" Superseded by question 20.
- Owner, 23:59 CST Nov 30, 2026: "also in making that fix for the merge tool that wont break it for mac side right". Read as: the fix is Windows only, with a Linux-job test that pins Mac and Linux.
- Owner, 00:30 CST Dec 1, 2026, question 20 pick a: "20a is fine. Stepping out again and will check in in the monring". The option: the two cleaners use PR 4120's careful form; a process they cannot open is ignored only when its link to the folder's dead owner is ruled out. Gain: dead leftovers still get cleaned, and a checkout with a live child of a dead launcher is kept. Lose: a few dead folders stay until the doubt clears.
- Owner, 11:02 CST Dec 1, 2026: "did you send one planner to go check at least and verify".
