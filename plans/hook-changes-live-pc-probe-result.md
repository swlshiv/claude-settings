# Result: PC probe of live settings reload (step hook-changes-live)

Claude Code 2.1.334, Windows 11. One headless session (model haiku), 30 Bash calls, 208 s, completed with exit 0.
Marker log: 30 hook lines, one per call, about 6.5 to 7 s apart.

## Link kinds

- A symbolic link needs administrator rights on this account: `New-Item -ItemType SymbolicLink` failed with "Administrator privilege required for this operation."
- A directory junction works without admin. The probe used a junction `proj/.claude` -> `treeA`, so the settings file was edited at its target in `treeA`.
- The real user settings file (`settings.json` in the user's `.claude` folder) is a SymbolicLink (`Get-Item` LinkType, and `ls -l`), made by the installer. Read only; not changed.

## Numbers (change time to first hook line with the new tag)

| Change | Seconds to new tag | Calls after the change |
|---|---|---|
| In-place write (A2) | 8.1 | 5 (1 old tag, then 4 A2) |
| Write-then-rename (A3) | 4.8 | 4 (all A3) |
| Timeout change 10 to 20 (A4) | 1.8 | 12 (all A4) |
| Junction swap to treeB (B1) | never seen | 7 (all still A4) |

The junction was confirmed pointing at `treeB` after the swap, so the swap did take place.
Same change order as the Mac run: write, rename, timeout, swap. At least 30 s between changes.
The first A2 call came 0.5 s after the in-place write and still ran A1.

## User-level settings

Not exercised, so unknown. The child ran under the judge path's isolation: `CLAUDE_CONFIG_DIR` pointed at a temp folder, so the real user settings (and its hooks) were never loaded. No slow-down from user hooks can be read from this run.

## Route

First try from the agent shell, with the inherited environment, failed: "Failed to authenticate: OAuth session expired and could not be refreshed" (twice; Bash and PowerShell tools). Second try used the environment the hook judge builds (`hooks/decision_watch.py`, `_judge_isolation`): only variables `PATH`, `SystemRoot`, `windir`, `HOME`, `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `TEMP`, `TMP`, `ANTHROPIC_BASE_URL`, plus `CLAUDE_CONFIG_DIR` (temp folder holding a credential copy) and `CLAUDE_CODE_OAUTH_TOKEN` from the hook token file, set on the child only. No value printed or written. Flags: `-p --model haiku --output-format json --permission-mode bypassPermissions --allowedTools Bash --max-turns 40`, cwd `proj`, prompt on stdin. The judge's `--tools ""`, `--safe-mode` and `--permission-mode plan` were not used, since they stop Bash.

Probe files stay in the scratchpad folder `hook-live-probe` (`marker.log`, `changes.log`, `launch.py`, `changes2.py`).
