# Concept: excel

Excel workbooks and macros on Windows: how a session starts Excel, the one Excel standard every Excel repo is to follow, view zoom and fit, and the planned shared Excel checks. A ruling or record belongs here when its subject is starting, stopping or testing Excel on the PC, or what a workbook must look like to every Excel repo. A repo's own workbook (a board, a tracker) is in its own repo, the iPhone and simulator work is on `ios-sims`, and the load brake and the leases are on `load-and-leases`. Each ruling or record that governs Excel is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`. The standard itself is skill `excel-windows`.

## Members

- record: excel-on-windows
- record: excel-view-zoom
- record: agent-powershell-tool
- record: spawns-use-no-window
- record: test-temp-standard

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 3f1a0d1304b362d304f7c0189e9250cf4483b057

Built from records commit 2f5d43a22ca8103629780c40bf3fd1ed2693baa1

- record, 2026-12-04: Excel on Windows is a subdivision of claude-settings, shaped like the iOS one, ruling text: `Owner rulings of the Excel master plan, 2026-12-04 to 2026-12-10, US Central.` — excel-on-windows, no step
- record, 2026-12-10: A workbook is judged on two screen sizes, at 100% zoom, and dashboards fit to the window, ruling text: `` Owner rulings, US Central, as the Excel master plan records them (excel-ui-kit repo, `docs/decisions/_excel-windows-master-plan.md`, rulings 11 and 13). `` — excel-view-zoom, no step
- record, no date: An agent runs PowerShell with the PowerShell tool, ruling text: `With Claude Code's PowerShell tool.` — agent-powershell-tool, no step
- record, 2026-10-19: Helper programs start with no window, ruling text: `Owner, 2026-10-19 16:20 CDT: helper programs that hooks, mods and tools start use the "no window" option.` — spawns-use-no-window, no step
- record, 2026-10-22: Test temp files live in one run folder per test run, ruling text: `Each test run writes temp files only in its own run folder, under one temp root per repo, and removes that folder at teardown.` — test-temp-standard, no step
<!-- concept-rulings:end -->
