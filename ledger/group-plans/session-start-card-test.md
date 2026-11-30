# Session-start card test (the owner's act), written 10:44 CST Nov 30, 2026

For: the owner, on his Windows computer, at a quiet time. No session runs these steps: they turn off a session's own hooks for a few minutes.

## Why

The desktop app shows "Allow Claude to start the session?" on every local session start, even in Bypass. Measured 10:15 CST Nov 30: four of four starts from the Windows Sim Manager needed his press (install at d161a76ce6). Decision `start-session-not-pretooluse` (the session-start card) says the app raises the card when a PreToolUse hook's matcher covers the start tool.

Two suspects on main:
1. The guard matcher's catch-all for MCP tools (`settings.json` line 269, added by c18132c88a on Nov 25). By regex it excludes the start tool; the app may still count it as covering.
2. The audit hook that runs after each session start (`settings.json` line 399). The decision lists "Whether a PostToolUse hook on start_session raises the card" as unknown since Nov 14.

## When

Run it when no lane has a ready pass, a merge or a session start going. The installed settings file is a link into `C:\Users\ShivamSemwal\Clones\claude-settings-live`, which the merge tool and the start-up reinstall both read. Unknown: whether a running session re-reads the file mid-run, and whether a reinstall puts the file back during the test. Ask the Sim Manager for a quiet moment.

## Steps (PowerShell; each block is one line; proven on a scratch copy 10:28 CST Nov 30)

Step 1. Back up the file outside the checkout and remove the catch-all:

```powershell
cd C:\Users\ShivamSemwal\Clones\claude-settings-live; Copy-Item settings.json $env:TEMP\settings.cardtest.bak -Force; $t = [IO.File]::ReadAllText("$PWD\settings.json"); $n = $t.Replace('|mcp__(?!ccd_session__start_session$).*"', '"'); if ($n -eq $t) { 'NOT FOUND, nothing changed' } else { [IO.File]::WriteAllText("$PWD\settings.json", $n, (New-Object Text.UTF8Encoding($false))); 'catch-all removed' }
```

Step 2. Open a new session in Bypass mode, in any folder. Tell it: "start a new session that says hello". Note: card or no card.

Step 3. Check the edit was still in place. This should print ` M settings.json`:

```powershell
cd C:\Users\ShivamSemwal\Clones\claude-settings-live; git status --short settings.json
```

Step 4. Only if the card still showed: also turn off the audit hook, then repeat steps 2 and 3:

```powershell
cd C:\Users\ShivamSemwal\Clones\claude-settings-live; $t = [IO.File]::ReadAllText("$PWD\settings.json"); $n = $t.Replace('"matcher": "mcp__ccd_session__start_session"', '"matcher": "mcp__ccd_session__start_session_off"'); if ($n -eq $t) { 'NOT FOUND, nothing changed' } else { [IO.File]::WriteAllText("$PWD\settings.json", $n, (New-Object Text.UTF8Encoding($false))); 'audit hook off' }
```

Step 5. Put the file back. After the copy this should print nothing:

```powershell
cd C:\Users\ShivamSemwal\Clones\claude-settings-live; Copy-Item $env:TEMP\settings.cardtest.bak settings.json -Force; git status --short settings.json
```

## What to tell the Sim Manager

- Card or no card after step 1.
- Card or no card after step 4, if you ran it.
- What step 3 printed each time.

## Reading the result

- No card after step 1: the catch-all is the cause. Fix: one lane changes the matcher so no regex covers the start tool, and its test (`lint/test_settings_matcher.py`, class `StartSessionNotPreToolUse`), which passes today, learns the app's reading.
- Card after step 1, none after step 4: the audit hook is the cause. Fix: the start checks move to the started session's own start check (decision `start-checks-after-call`).
- Card after both: neither hook; the cause is in the app. Record it on the decision and on the public bug it names.
- Step 3 printed nothing: the file was put back during the test, so that run proves nothing.
