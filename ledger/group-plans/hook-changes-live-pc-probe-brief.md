# Brief: does a running session on the PC pick up a changed project settings file? (measure only)

Step `step:hook-changes-live` (the Mac Sim Manager builds it; owner go 02:05 CST Dec 4, 2026, relayed by Mac mail 285917bacc8a). The Mac measured on Claude Code 2.1.335: an in-place write and a write-then-rename of the settings file were each picked up by a running session in about 3 s, a timeout change in 5 to 9 s, and a link swap was never seen. Run the same probe on this Windows PC and report the numbers. Edit nothing in `C:\Users\ShivamSemwal\Clones\claude-settings`, nothing under `~/.claude`, and no real settings file.

## Setup (all inside one new folder under the session scratchpad: `C:\Users\ShivamSemwal\AppData\Local\Temp\claude\650500ca57419506\fcd74fd0-e16f-4087-8b1b-a1b41ce392eb\scratchpad\hook-live-probe\`)

- `treeA\settings.json` and `treeB\settings.json`: each holds one PreToolUse command hook on Bash that appends one line to a marker log in the probe folder: a tag naming its tree and variant (for example `A1`), and the time from `~/.claude/bin/now-central --full` or Python's clock with seconds. The hook prints nothing and exits 0. Give the hook a `timeout` value so a timeout change can be one variant.
- `proj\.claude\settings.json`: a link to `treeA\settings.json` (try a symbolic link with `New-Item -ItemType SymbolicLink` or `mklink`; if this account cannot make one, say so with the error text, and run the two write variants on a plain file instead; do not ask for admin).
- Record `claude --version`.

## The probe

Start ONE headless session in `proj` that makes a Bash tool call about every 5 s for about 3 minutes (for example `claude -p` with a prompt that asks for 30 separate Bash calls of `python -c "import time; time.sleep(5)"`, with a permission mode or allowed-tools flag that lets Bash run in that throwaway folder only; read `claude --help` for the flags; Haiku or Sonnet, the cheapest that follows the instruction). Run it in the background. While it runs, at noted times:
1. In-place write: overwrite the linked target's content so the hook tag becomes `A2`.
2. Write-then-rename: write a temp file with tag `A3` and rename it over the target.
3. Timeout change: change only the hook's `timeout` value and the tag to `A4`.
4. Link swap: re-point `proj\.claude\settings.json` to `treeB\settings.json` (tag `B1`).
Leave at least 25 s between changes. If one session cannot cover all four, use a second session and say so. Keep the total to at most 3 short sessions.

## Report

From the marker log: for each change, the seconds from the change to the first hook line with the new tag, or "never seen" by the session's end, with the count of calls after the change. Also say whether the user-level settings (the real `~/.claude/settings.json`, which is a symlink into a checkout on this PC) fired its own hooks in the probe session, and whether that slowed the calls. Write the result to `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-changes-live-pc-probe-result.md` (pushed to a public branch: no secrets, no tokens, no user name, no home paths; name files by file name only). Then delete nothing: leave the probe folder for a reader.

Never print another process's arguments. Install nothing. No registry writes. Reply to me in 12 lines or fewer with the four numbers, the CLI version, the link kind you could make, and the result file's path.
