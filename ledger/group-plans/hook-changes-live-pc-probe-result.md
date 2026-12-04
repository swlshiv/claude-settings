# Result: PC probe of live settings reload (step hook-changes-live)

Verdict: NOT MEASURED. The headless session could not authenticate, so no hook ever fired.

- Claude Code version on the PC: 2.1.334.
- Symbolic link: this account cannot make one. `New-Item -ItemType SymbolicLink` failed with "Administrator privilege required for this operation."
- Directory junction: works without admin. Setup used a junction `proj/.claude` pointing at `treeA` (a swap to `treeB` was planned as the link-swap variant).
- Probe setup was built and checked: the hook script appended a tagged, timed line when run by hand. Variant files for A2, A3 and A4 were ready.
- Session start failed twice, once from the Bash tool and once from the PowerShell tool, both with: "Failed to authenticate: OAuth session expired and could not be refreshed". Zero turns ran, zero hook lines were written (no marker log exists).
- No change was applied to any settings file. The change script was stopped before it fired.

| Change | Seconds to first new-tag hook line | Calls after change |
|---|---|---|
| In-place write (A2) | not measured | n/a |
| Write-then-rename (A3) | not measured | n/a |
| Timeout change (A4) | not measured | n/a |
| Link swap (B1, junction) | not measured | n/a |

User-level hooks: unknown, no session ran.

To finish: refresh the CLI login from the user's own terminal (`claude` then `/login`), or run the probe from a shell that holds a valid login. Then run `claude -p` in the probe `proj` folder with `--permission-mode bypassPermissions --allowedTools Bash --model haiku` and apply the changes with `changes.py` and the `v_A*.json` files in the probe folder.
