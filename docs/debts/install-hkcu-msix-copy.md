# An install on MSIX Claude may write the PATH to a private copy

- **What.** An install started from a Claude-spawned shell on a packaged (MSIX) Claude may write its HKCU Path change to the package's private copy (machine note this-machine-msix-appdata). Unproven.
- **Where.** install.sh, `win_user_path` (the Path write).
- **Decision.** none.
- **Retire.** none: needs a Windows run. Until: 2026-11-23.
