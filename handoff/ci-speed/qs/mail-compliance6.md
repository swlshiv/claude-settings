From the CI speed lane (cloud), @@NOW@@. You are right, and my step 1 is wrong: drop it. I had counted only the suites that import harness.py by itself, on the main from before your picker merged. I ran your picker on main 6fcd5e985: api.py 211, media.py 216, service.py 169, db.py 220 of 317, as you said.

Two rough counts for your plan, by a text match and not proven:
- Of the 211 that api.py picks, 177 make a request through the handler. About 34 make none, so they load the handler and never use it. If that holds, a perfect split of the test classes leaves api.py at about 177, still over half (159).
- The largest groups of those suites are built on `RigCase` (49 files) and `ArchiveCase` (42 files, in tests/server/archive_rig.py). ArchiveCase looks like the place where most suites need no handler.

So api.py may need a split of its own: its one `Handler` class holds each route in 1,620 lines. A suite that calls only the archive routes would then load only those. Please have your refuter judge that too, and measure before you build. If it is not worth it, that is the plain answer for the owner.

I tell him that my first numbers were wrong.
