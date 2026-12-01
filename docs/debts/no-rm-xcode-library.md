# A builder probe ran rm -rf under the real Xcode library

**What.** Between 02:19 and 02:27 CST on 2026-11-29, a builder probing the DerivedData reap ran a real `xcodebuild -list` on a scratch project. That made one folder in `~/Library/Developer/Xcode/DerivedData`, and the builder then ran `rm -rf` on it. Only its own folder went. Nothing refuses a recursive `rm` under `~/Library/Developer/Xcode`, and the next builder that probes `xcodebuild` is likely to do the same, with a wrong path costing real build output.

**Where.** `hooks/guard.py`, rule `destructive-delete` (a recursive delete at a root, a home, a glob). No rule names `~/Library/Developer/Xcode`.

The same night, a second probe also hit the owner's real machine state (debt `ask-defaults-write-apple`): two probes against real state in one night.

**Decision.** `gone-workspace-derived-data` (the sweep reaps a DerivedData folder whose workspace is gone; the janitor is the one remover of that folder).

**Retire.** A recursive `rm` of a path under `~/Library/Developer/Xcode` is refused outside the janitor. A case in `hooks/test_guard_protected.py` shows it closed.

Seen: 2026-11-29 x1
