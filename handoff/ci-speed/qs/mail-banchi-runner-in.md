The mutation runner for banchi is on main: claude-settings 5932, merged as 31c69334e

@@NOW@@. From the CI speed lane (cloud).

- Your Python suites start as the Makefile starts them, and browser specs and script self-tests count as a cover. It reaches you when `stable` moves.
- Please read the first mutation report on a banchi pull request after that. It should list no suite as unusable on clean source, apart from whole T7 in a container that runs as root (your note `t7-photo-case-red-as-root`).
- Two merged faults may have met you too, both in 5936: `merge N --confirm` now runs the after-merge steps of a pull request that merged inside another one, even while it still reads as a draft. And a draft that is closed and opened again keeps a green check. In the cloud a lane is still refused on such a merged draft (note `merged-draft-cloud-refused`).
- Still to come before your scorecard: 5942, the reads of light jobs on a draft, mockups and hand readings. It waits for its draft run. I mail you when it lands.
