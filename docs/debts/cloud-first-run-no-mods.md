# A new cloud session can run its first turn with no mods

**What.** A new cloud session can start with no mods loaded. Claude Code installs the enabled mods in the background, behind the first turn. It does not load them into the running session. So the usage brake, a rule of the session-board mod, does not guard the first run. The account can reach its limit with no warning and no safe stop.

Seen in session_01MVD32Mzvq3Vxr3hmJF6ibV. It was made at 12:12 CST Dec 24, 2026. Its session-board mod was installed 21 seconds later. The mod wrote no store file for 24 hours. The first brake refusal came after the container restarted at about 13:54 CST Dec 25, 2026.

**Cause, read from code, not proven.** Claude Code waits for the mods only when the cloud `settings.json` holds `CLAUDE_CODE_SYNC_PLUGIN_INSTALL` and `CLAUDE_CODE_SYNC_PLUGIN_INSTALL_TIMEOUT_MS`. Function `cloud_settings` in `install.sh` adds both. Claude Code reads the file when it starts. Commit abe9e93c7ce (the keys commit) is dated 16:14 CST Dec 24, 2026, four hours after that session was made. Its environment snapshot likely predates the keys, so its first start did not wait. The refresh hook that `cloud_settings` also writes runs at SessionStart, after Claude Code has started, so it cannot load mods into that run. No code file in the repo names `installed_plugins` or `claude plugin install`. The background install is Claude Code's own.

**Where.** `install.sh`, function `cloud_settings`, and its SessionStart refresh hook. `cloud-setup.sh` runs `install.sh --cloud` when an environment is built, and the snapshot keeps the result.

**Decision.** `cloud-mods-before-launch` (the two keys; its Limits name the snapshot lag). `usage-brake` (the brake that the first run misses).

**Retire.** A new cloud session loads its mods before its first turn in every environment. Two ways close it:

- Rebuild the environment after commit abe9e93c7ce, so its snapshot holds the keys. This changes an environment's setup, so it needs the owner's grant.
- Have the environment's setup script install the plugins before Claude Code starts. Decision `cloud-mods-before-launch` rejects this for snapshot lag.

The runnable check so far is `hooks/test_install_src.sh`, case `cloud_settings2`. It shows the keys are written. It does not show that a live environment holds them, so no test here shows this debt closed.

Seen: 2026-12-25 x1
