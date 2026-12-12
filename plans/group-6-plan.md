Group 6 plan: four lanes can start now. The compile queue has to wait for the git lease tool from group 1, lane 3b. The mutant scratch-copy gripe is already fixed on main and should be closed. PR 3789 is in the wrong group.

**Premises** (every check read code at origin/main 6ada05f809, 2026-11-24)
- P1 [notes] "The brake is a start gate, not a write limit." Source: queue:39. **Fails in part.** Agents and lane sessions are already refused at full on each write (hooks/guard.py:5588 `running_agent_hit`, :5608 `lane_session_hit`). This holds: nothing refuses or queues a compile, and the full disk floor is 5 GB (guard.py:5401).
- P2 [notes] Prior work is open drafts 3771 and 3789. Source: queue:42. **Holds, but 3789 is misfiled.** Both are open drafts. 3789 changes the detached-launch rule (docs/decisions/detached-launch-refused.md), not the brake.
- P3 [notes] Nothing deletes mutant scratch copies. Source: gripes:90. **Fails.** Since 98a5afaae5 (2026-11-20 20:25 UTC), agents/reviewer.md:13,15, test-author.md:33 and builder.md:62 all name `bin/red-run`. Red-run removes its copy on exit (red-run-copies-in-temp.md:17).
- P4 [notes] PR 3774 is the mutant fix. Source: owner-decisions:116. **Fails.** It was closed unmerged on 2026-11-23 at 23:23 UTC. Its role-file wording is already on main.
- P5 [read] Nothing reaps DerivedData left by removed worktrees. **Holds.** The sweep reaps only `<worktree>/DerivedData` (janitor/sweep.py:3024). No file on main reads `Library/Developer/Xcode` (git grep found nothing).
- P6 [ruling] One lease family in git, Duos included. Owner 20:36 CST, owner-decisions:271. **Holds.** Nothing on main builds it yet: sim-lease still keeps a local file (sim-lease-tool.md:12). This supersedes Phase 2 item 1 of the ideas file, which put compile leases in sim-lease's local file.
- P7 [ruling] A running agent waits in the compile queue. Owner 10:33 CST, owner-decisions:81. **Holds.** Machine-load-brake.md:17 is rewritten in place.
- P8 [ruling] One shared disk floor; slots counted from CPUs; values device-tunable and measured on this Mac. Owner 14:30 CST 11-23 and 11:08 CST, owner-decisions:73-84. **Holds.** Debt `build-disk-guard` (no low-disk guard refuses a build) waits for the measured values.
- Simpler routes the facts open: close the mutant item. Fix DerivedData at its cause (a worktree `-derivedDataPath`) as well as the sweep.

**1. Items**
- **A. Load brake (compile and disk-recovery cases).** Real on main: yes, as P1 says.
  - Disk recovery is real for agents and lanes. The brake lets a cleanup through only for the owed compaction audit (guard.py:5703, :8501), not in :5588 or :5608.
  - Class: a defect, plus two stale records: machine-load-brake:17 and ios-apps SKILL.md:71.
  - A1 (cleanup at a full disk): at a full disk only, :5588 and :5608 pass any call that `audit_cleanup_form` accepts (guard.py:5662). That covers the named sweep and `rm -rf /tmp/...`. Files: hooks/guard.py, tests/guard/s39497-load-brake.py, machine-load-brake.md.
    - Mistake: a lane or agent at a full disk cannot run the sweep. Harm: work stalls until the owner types an override (duo-z, 11-20).
    - Red test: an agent's sweep `--confirm` at 4 GB free is refused on main and passes after the change. Controls: `rm -rf ~/x` at full is still refused, and memory over 95% still refuses.
    - Per the owner's 10:42 CST ruling, the PR carries the guard.log count of `load-brake` refusals against real catches.
  - A2 (brake values from per-host config): read memory 85/95 and the disk share and GB values (guard.py:5398-5401) from per-host config. Today's values stay the defaults, so no verdict changes. One reader sits beside `read_load` (:5470).
    - Red test: a planted config value flips a verdict (owner 11:08; P11).
    - Unknown: no per-host config file exists on main. The consultant picks one and says where.
  - A3 (measurement, not code): on the owner's Mac at a quiet time, run DegenKit builds 1, 2, 3 and 4 at once, cold and warm. The owner grants the slot share and the floor. Then a one-line config change, and debt `build-disk-guard` retires.
  - A4 (compile queue, after the git lease tool):
    - A `compile` kind, `lease/compile-<host>-<n>`, with n taken from the CPU count times the share in config. The take reads the same disk floor as the brake.
    - A guard refuses `xcodebuild`, `swift build` and `swift test` run outside the lease tool. It follows the sim route-rule pattern (decision sim-test-is-the-one-boot-path) and reuses the xcodebuild word parser at guard.py:6950.
    - A cloud session reads `os.cpu_count()`; whether that honours the container's CPU limit is unmeasured.
    - Rewrites machine-load-brake:17 and SKILL.md:71.
    - Red test: a bare `swift build` is refused on the new head. With slots taken, a take waits and then exits 1 naming the holders. CPU count and disk are faked.
  - Drop the gripe's fall-rate term: no ruling asks for it. `start_session` stays with debt `start-session-load-unbraked`.
- **B. Mutant and red-run copies:** not real on main (P3). A stale record: re-point gripes:90 and owner-decisions:112. One residue is a note only: `hooks/mutate_shared.py:602` SCAFFOLD_SKIP lacks `.build`, but it copies only claude-settings.
- **C. Xcode DerivedData:** real (P5). A defect.
  - Fix: add `derived_data_pass(confirm)` beside `leftover_temp_pass` (sweep.py:2214). Call it under `not session_end` (:3809) and only on Darwin.
  - It reaps a folder when the `info.plist` `WorkspacePath` no longer exists. It keeps the folder when:
    - the plist cannot be read;
    - a live process runs inside (`_live_process_inside`);
    - the path is under an unmounted `/Volumes`;
    - the folder is under an hour old.
  - Files: janitor/sweep.py, janitor/test_sweep.py, janitor/GUIDE.md (leftovers table), build-dirs-reaped-at-agent-end.md.
  - Red test: a fixture root with one orphan is reaped under `--confirm`, and each keep control survives. The fixture copies a real `info.plist` from this Mac (P8), because the key name comes from the gripe and is unmeasured.
- **PR 3771 (lane lint refused at 4 per CPU):** rebuild on main; it is 825 commits behind and has no tests. Reuse `mutate_load_per_cpu` (merge/merge.py:3765) as the one load-average reader.
  - Rule: lanes-run-no-full-ci-job:25, owner 20:56 CST Nov 18.
  - Red tests by a test-author: 3.9 per CPU starts, 4.0 refuses, and `cpu_count` None goes ahead.

**2. Lanes**
- Start now, in parallel:
  - `brake-cleanup-pass` (A1)
  - `brake-host-config` (A2)
  - `derived-data-sweep` (C)
  - `lane-lint-load` (3771)
- Merge A1 before A2, because both edit guard.py:5383-5640 (M3, clean merge).
- Then A3, once A2 is on main and no lane builds.
- Then `compile-queue` (A4), after group 1's lease tool lands on main. That tool widens `GitLock` (merge/merge.py:1015) onto `refs/heads/lease/*` (role plan :84). Unknown: no group schedules the lease tool yet. If group 1 does not, A4 builds it first as its one home and moves the Duo leases there.
- Practices this plan uses: P1, P2 (red runs through `bin/red-run`), P8, P11, and P5 (no timed test without asking; A3 is not a test). M3, M5 (keep every lease push's output), M7 (notes in their own files).

**3. Owner questions** (none blocking)
- Departs from: the triage lock refuses a take when it cannot read the lock (role plan :44). When git cannot be read (offline, network drop), should a compile take:
  - (a) grant, as the brake does on a failed read (machine-load-brake, "A read error counts as normal") and as debt `build-disk-guard` Retire bullet 2 argues; or
  - (b) refuse?
  - Recommend (a) for the compile kind only. A4 builds (a) meanwhile.

**4. Drop or close**
- Close the mutant gripe (B).
- PR 3774: already closed; nothing to carry.
- Move PR 3789 to group 5 (local checks before a ready run). It is 852 commits behind; rebuild it there.
- Drop the gripe's fall-rate term, and drop "write limit" from its title, which is stale per P1.

**5. Risks**
- A1 loosens a guard. Its net value is judged against main's refusal of an agent's sweep at full.
- A4 adds a git round trip on each build start and give back. Pid reaping only works on the holder's own host.
- A4: a wait has to finish within the 600 s Bash limit.
- A4: the cloud CPU count is unmeasured.
- C: `WorkspacePath` is unmeasured. A wrong delete only costs a cold rebuild.
- A3 loads the owner's Mac. Run it only under a lease of the Mac or when no lane runs.
- Until the lease tool lands, sim-lease-tool.md:12 (Duo leases in a local file) contradicts the 20:36 ruling. Rewrite it in place in that lane.

Files: /Users/shivinate/Developer/claude-settings-consultant-queue.md, /Users/shivinate/Developer/claude-settings-gripes-owner-decisions.md, /Users/shivinate/Developer/claude-settings-role-definitions-plan.md, /Users/shivinate/Developer/claude-settings-gripes-load-brake-ideas.md