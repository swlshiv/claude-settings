# Mac-wide load audit, 19:41 CST Nov 25 (owner ask 19:30, relayed by Degen Coordinator)

Explore agent (Haiku), read only. Nothing was killed or changed. At 19:41, sim-lease showed 1-min load 34.4, 15-min 42.4, and no simulators booted.

**Finding:** the load looks like memory pressure, not one leaked process. Swap use is 48,007 of 49,152 MB. fseventsd's footprint is 45 GB, 44 GB of it compressed. kernel_task runs at 321% CPU. The likely chain, not proven: fseventsd grows, swap fills, kernel_task works hard, load rises. No thermal warning was found.

| Process group | Owner | CPU-min, %CPU | Footprint | Cause if known | Fix or session |
|---|---|---|---|---|---|
| kernel_task | system | 2,469, 321% | n/a | likely memory compression and swap | owner |
| fseventsd | system | 888, 120-157% | 45 GB (44 GB compressed) | unknown; fs_usage needs root | owner |
| Spotlight (corespotlightd, mds_stores, mds) | system | 920, 3-16% | small | indexes Xcode DerivedData (710,643 items); worktrees are not indexed | owner: add DerivedData to Spotlight privacy |
| Claude app, helpers and CLIs (about 30) | Claude desktop | 739 (CLIs 238) | 1.9 GB largest | 22 CLIs, oldest 2 days 23 hours; 22 rea-agents pairs near 0% | owner: close idle sessions |
| Python (about 150 processes) | mixed | 37, 133-263% total | 1.0 GB | 11 of the top 12 run in claude-settings test-temp or agent worktrees | claude-settings Consultant |
| python@3.15 test stubs (22) | claude-settings | low each | 2.3 MB each | started on each test run; none older than 3 min, so not proven to pile up | Consultant: reap them in test teardown |
| xctest | Degen | 14 | 1.4 GB | a live Degen test run | Degen Coordinator |
| python@3.12 stubs (2) | banchi | 28, 3 days old | 9 MB | no parent left | owner |

Worktrees: 132 across 8 repos (claude-settings 68, degen 39, q_max 15, home 5, mailaudit 4, ios-adblock 1).

Unknowns:
- What writes so much that fseventsd grows: this needs a root run of `fs_usage -w -f filesys`. One candidate: claude-settings-test-temp grew from 797 to 799 entries in 20 s.
- The process count fell from 1,213 to 906; cause unknown.
