# Load fix plan (Opus Plan, 19:50 CST Nov 25)

Audit: load-audit-1941.md. Refuter verdict appended below when it lands.

## Plan (word for word)

**Plan, PARTIAL on one point.** The main cause is fseventsd, which holds 45-46 GB of compressed memory (`top -l 1 -pid 550 -stats cmprs`, 19:47). Swap is 50.9 of 52.2 GB used. Freeing fseventsd frees almost all of swap. What makes it grow is unknown until a root run or a test after a restart. I read only and changed nothing. Before each act, re-read load, swap and fseventsd `cmprs` (for that order, see Measures at the end).

Premises (source kind, verdict):
1. Load is 72 (owner, 19:29). Unknown for 19:29. At 19:42 it was 32/38/41 (`vm.loadavg`).
2. Test temp lives in `~/Developer/claude-settings-test-temp` (brief). Fails. It is `$TMPDIR/claude-settings-test-temp` (lint/_test_temp.py:18).
3. Test teardown removes its temp folders (brief). Fails in part. `run_folder` (lint/_test_temp.py:88-94) sets up no removal when the process exits, so 803 of 837 folders sit empty. None is over an hour old, so the sweep works.
4. There are 132 worktrees (audit). Fails. `git worktree list` counts 123, and q_max has 1, not 15.
5. The banchi processes are orphans (audit). Fails in part. 1507 is the live launchd job `com.banchi.serve.147` and 64823 is its child. 1596 is a child of apartment-service. Only 1682 (parent pid 1, no job) is a candidate.
6. 22 CLIs, the oldest about 3 days (audit). Holds. There are 23 `claude` processes. Two are judges a few seconds old (hooks/decision_watch.py:647). Three are over 2 days old.
7. Swap is near full, and fseventsd holds 45 GB (audit). Holds. The load brake did not trip: it reads only `kern.memorystatus_level`, which was 32 (decision `machine-load-brake`, How it reads).

Measured file churn, non-root, files changed in 10 minutes: 43,027 in $TMPDIR. Of those, 27,795 are test temp and about 11,000 are merge-tool and test copies of the 2,613-file repo. Another 30,812 are in claude-settings worktrees and 7,109 in Degen worktrees. DerivedData was not counted, because a scan of it adds load.

Acts, ranked by load removed for the effort and risk:
1. Test that separates the causes. The owner closes the 3 sessions over 2 days old, then re-reads `cmprs`. If it drops, stalled clients are the likely cause; if it holds, event volume is. Owner. Undo: no. Measure: CLI count, swap, `cmprs`.
2. Free fseventsd's memory, per Q1. Owner, needs root. Undo: no. Measure: swap under 10 GB and load under 15; then `cmprs` per hour shows the growth rate, which is the cause measure.
3. Find which programs write files (the writers). Non-root, by place: the `find <root> -xdev -mmin -10 | wc -l` per area used above. Non-root, by process: Activity Monitor, Disk tab, Bytes Written (owner's screen). Per path, `sudo fs_usage -w -f filesys` is the owner's act. Measure: the top 3 writers named.
4. Make `run_folder` remove its own folder at exit. That is one home, not edits to 20 or more modules. Test practice P2 (red first through `bin/red-run`); P9 if any case is loosened. Consultant. Undo: yes. Measure: empty run folders go from 803 to 0.
5. Tests stop copying the whole 2,613-file repo when a smaller fixture would do. Copies seen: `merge-wt`, `merge-fresh`, `debt-retire`, and run folders of 13k files. 41 test files copy trees. Consultant. Undo: yes. Measure: the 10-minute churn count above.
6. Spotlight Privacy gets `~/Library/Developer/Xcode/DerivedData`. Owner. Undo: yes. Measure: mds_stores CPU, and the 710k indexed items.
7. Delete DerivedData folders whose workspace no longer exists. 83 of the 91 folders that name one point at a gone path. 154 of the 245 have no info.plist, so their state is unknown. Total is 114 GB. Consultant extends `janitor/sweep.py:3026` (`DEFAULT_BUILD_DIRS`), which today covers DerivedData inside a worktree only. Undo: no, it is build data that can be rebuilt. Measure: GB and folder count.
8. Fix the daily sweep's PATH. Its plist has none, so every repo logs `'gh'` not found and exits 1 (`~/.claude/janitor/launchd-sweep.log`). Consultant. Undo: yes. Measure: next 03:17 run exits 0.
9. Run the worktree sweep preview, then `--confirm`. Load gain is small, mostly disk. Consultant. Undo: in part.
10. Banchi pid 1682 only. Owner. Undo: no. Load gain is tiny.

Cause and guard (rule `building-mistake-names-its-guard`): items 1, 2, 7 and 10 are symptom relief only.
- fseventsd growth: cause unknown. Its guard is named after item 3.
- Empty test folders: `run_folder` removes its own folder at exit.
- Whole-repo copies: a practice line in decision `test-temp-standard`.
- Gone-workspace DerivedData: a janitor step.
- Sessions left open: the batch runner archives each lane after its merge (glossary), and Roles checks why these sessions were not archived. Unknown.
- Sweep's exit 1 hides real failures: the plist sets PATH, and a test pins it.

merge-practices: no merge change is planned. Each lane merges under M3 (a clean merge with base, on a green run or lane-lint PASS).

Owner questions:
- **Q1. Free fseventsd.** Goal: swap back, and Degen's compile gate open. Problem: only root can free it. Options:
  - a) `sudo killall fseventsd`. Gain: sessions survive. Lose: Spotlight may rescan; that it restarts by itself on Darwin 27 is unverified.
  - b) Reboot. Gain: sure to work. Lose: 23 sessions and the live Degen xctest.
  - c) Run `fs_usage` for 60 seconds first, then a. Gain: names the writers. Lose: about 2 minutes.
  - Recommend c.
- **Q2. DerivedData.** Goal: stop Spotlight and disk load. Options:
  - a) Privacy entry plus the janitor delete. Gain: quick. Lose: nothing a live tree uses.
  - b) Degen builds into each worktree with `-derivedDataPath`, so the build data goes with the tree. Departs from: Xcode's default location. No Degen script sets it; the only hits are in notes. Gain: the cause ends. Lose: a Degen script change.
  - Recommend a now, b queued for Degen Coordinator.
- **Q3. Idle sessions.** Which sessions do you close? The three over 2 days old are claude-settings, home and Degen `waiting-export-handback`. The six Degen sessions in worktrees are about 5 hours old. Recommend the three oldest first.
- **Q4. The load brake reads no swap.** It stayed open with swap 97% full. Options: a) add a swap reading to the brake; b) leave it. Your 19:09 ruling bans size budgets; is a brake reading a budget? Recommend asking before a lane opens.

Measures, in order: `sysctl -n vm.loadavg vm.swapusage`, then `top -l 1 -pid 550 -stats cmprs`.

Files: `/Users/shivinate/Developer/claude-settings/lint/_test_temp.py`, `/Users/shivinate/Developer/claude-settings/janitor/sweep.py`, `/Users/shivinate/Library/LaunchAgents/com.claude-settings.janitor.daily-sweep.plist`.

## Refuter verdict (Opus, 19:52 CST): ACCEPT WITH CHANGES
- Re-measured 19:51: load 89.6/79.0/61.6; swap 55.8 of 56.3 GB; fseventsd cmprs 46 GB; CPU 0.15% idle; disk free 93 GB. My read at 19:52: load 57.3/71.6/60.9, swap 50.3 of 51.2 GB, disk free 94 GB. Swap size moves both ways.
- fseventsd restart is safe: com.apple.fseventsd.plist sets KeepAlive, so launchd restarts it. Whether Spotlight rescans is unknown.
- Sessions resume from their transcripts after a reboot or close; only in-flight agents and the live xctest are lost.
- A client that stops reading events is the likelier cause than event volume.
- Teardown is worse than stated: decision test-temp-standard requires removal, but about 23 of 57 lint callers never rmtree (853 folders).
- Simpler route: one owner root act now, 60 s of fs_usage then killall fseventsd, then read cmprs growth per hour. A reboot is the simple answer if the restart does not free swap.
- Re-rank: Act 4 (run_folder cleanup) and Act 8 (sweep PATH) are guard work, not load relief; move them last. Add an act for the python@3.15 stubs. Q4 (brake reads no swap) becomes a note, not an owner question.

## Queue (in open-work)
- Owner, now: Q1 root act (fs_usage 60 s, then sudo killall fseventsd; reboot if swap stays full). Q2 DerivedData: Spotlight privacy now, Degen -derivedDataPath queued. Q3: close the three sessions over 2 days old.
- Consultant, after the past-ruling fix: test teardown removes run folders (test-temp-standard); tests stop copying the whole repo; janitor deletes DerivedData of gone workspaces; sweep plist PATH; python@3.15 stub reap; worktree sweep.
- Degen Coordinator: -derivedDataPath per worktree (after owner Q2).
- Note: the load brake reads no swap (decision machine-load-brake:23).
