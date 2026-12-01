# A builder probe wrote the owner's real Xcode preferences

**What.** Between 02:55 and 03:15 CST on 2026-11-29, a builder probe ran `defaults write com.apple.dt.Xcode IDECustomDerivedDataLocation ...` with `CFFIXED_USER_HOME` set. That setting does not isolate preferences, so the write reached the owner's real Xcode prefs. The builder deleted the key seconds later. The key was absent before and is absent after, and no `xcodebuild` ran in between. The same night, an earlier probe also hit real state (debt `no-rm-xcode-library`): two probes against the owner's real machine state in one night.

**Where.** `hooks/guard.py`. No rule asks before a `defaults write` or `plutil` on a real `com.apple.*` domain.

**Decision.** `gone-workspace-derived-data` (the DerivedData reap, whose probe made the write).

**Retire.** A `defaults write` or `plutil` on a real `com.apple.*` domain asks before it runs. A case in `hooks/test_guard_protected.py` shows it closed.

Seen: 2026-11-29 x1
