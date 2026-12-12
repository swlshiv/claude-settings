# Refuter on swap-pressure-plan (21:44 CST Nov 25)

**Verdict: revise (ACCEPT WITH CHANGES).** The brief has extra parts. The "Points to attack" list is the orchestrator's view, the verdict scale differs from mine, and the plan came as a path, not word for word. I judged the plan on its own and also answered the points.

**Premises** (origin/main e300935d91):
- P1 holds. docs/plans/align-watchers.md (Q6) marks 309a open. I read pressure as a memory reading, so "memory and disk only" plausibly allows it. But the owner asked about swap, and the plan swaps in pressure. That needs his pick.
- P3 holds. Swap total reads 11264M now, at 21:5x.
- P4 holds (guard.py:5573-5575, :5519-5532).
- P5 holds. The commit-limit reading matches the Microsoft docs as I recall them; I did not check here.
- P6 holds, but its cite is wrong: hooks/lease.py does not exist. The tool is bin/lease, and docs/decisions/lease.md has no compile.
- P2 is unknown. It has no home.

**The ~140 Python processes:**
- Now 88. 27 have parent launchd, in bursts of 11 started at the same second. Each is about 6 MB and 0% CPU, with its cwd in a test temp `.../tagged` folder.
- They are the `TAG_HOLDER` sleep(300) fixtures from tests/guard/s05163-kill.py:222-223. They are idle, not load.
- The real fan-out is lane lints. Each runs up to 4 steps at once (bin/ci-job:808), and 5 lints means about 20 suites. That is CPU, which is ruled out. A lint cap would answer tonight more directly, but it counts processes, and decision machine-load-brake:7 says the brake counts none. It needs the owner.

**Is warn a real stall?** Unknown. There is one warn sample at 68% memory, and it fell to normal 2 minutes later. Now pressure is 1 (normal) with 10.1 GB swap and load 18/44/59. Nothing shows warn lined up with the lint overrun.

**Changes the plan needs:**
1. Desktop Agent at warn: the plan refuses an Agent call that leaves `run_in_background` out. That reverses the owner's 2026-10-22 ruling (decision machine-load-brake:8: "a memory spike must not stall a session that cannot choose a foreground form"). Bring it as an owner question under the stale-decision protocol, not as a non-blocking "Departs from". Pressure swings within minutes, so it would also refuse, then pass, then refuse again.
2. Act 0 must gate the lane, not the merge. The PSI and Windows lines are unmeasured, so the red tests cannot pin them.
3. Windows: from the docs as I recall them, `LowMemoryResourceNotification` fires near exhaustion only (about 32 MB per 4 GB, at most 64 MB). That is a critical level with no warn tier, so warn would exist on Mac and Linux only, which breaks "nothing depends on one platform". A simpler route is the commit-charge share, (TotalPageFile-AvailPageFile)/TotalPageFile, from the struct already read (guard.py:5441). It needs no new call.
4. Cloud is unstated. `load_hit` returns for cloud before busy (guard.py:5569), and the cloud ruling (decision, Cloud sessions) says full disk or memory over 95%, "and nothing else". Whether PSI files exist on GitHub-hosted runners and in cloud containers is unknown. A cgroup-v2 container's /proc/pressure may show the whole host, not the session.
5. Critical inside `load_full` reaches more callers than the plan lists:
   - running agents (guard.py:5610)
   - lane sessions (:5630)
   - lint starts (:5524)
   - the start flag (hooks/start_check.py:42)
   - bin/sim-lease, which calls `read_load` (:235, :275)

   The plan lists none of these or their tests. It also redefines the 2026-10-27 owner ruling, "Full only" (decision:17), which needs a grant.

**Gaps:**
- Missing: the owner pick between swap and pressure, cloud behaviour, and tests for the callers in item 5.
- Not needed: the brake-reads-cpu-load comparison. CPU is ruled out.

I started no background tasks and wrote no files.
