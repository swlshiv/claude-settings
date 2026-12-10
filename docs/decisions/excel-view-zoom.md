# A workbook is judged on two screen sizes, at 100% zoom, and dashboards fit to the window

## The ruling

Owner rulings, US Central, as the Excel master plan records them (excel-ui-kit repo, `docs/decisions/_excel-windows-master-plan.md`, rulings 11 and 13).

1. Two screen sizes (owner, 10:41 and 11:37 CST Dec 7): "readability should be measured on a 2560x1440 screen ... and 1920x1080 are the only ... that shd matter in excel legibility"; "yea file it in the plan". Only 2560x1440 and 1920x1080 count for how legible a workbook is.
2. Zoom and fit (owner, 13:25 CST Dec 7): "approved", on the planner's recommendation, quoted to the owner: "build at 100% zoom, check fit on 1920x1080 and readability on 2560x1440, and use fit-to-window only on dashboard tabs, never on working tabs". Asked whether laptops count, the owner wrote: "uh i mean people may use this on their laptops, yes? most often people will have excel open on 27 inch monitors though that are usually 1440p". Asked for Windows scaling values, he wrote at 13:49 CST: "i thought we'd be doing it of the resize to table thing".
3. The follow-up (owner, 09:35 CST Dec 10), given three options: 1) dashboard tabs fit to window, and working tabs are checked for fit at set Windows scaling values; 2) every tab fits to window; 3) dashboard tabs fit to window, and working tabs are checked for readable text only. He wrote: "I feel like 1 or 3 are the correct answer?".

Read by the planner, not in the owner's words: "zoom" is Excel's view zoom. "Fit-to-window" and "resize to table" are Excel's Zoom to Selection. Option 2 is out.

Session pick, not ruled (planner, 2026-12-10; undone by an edit here): option 3. A dashboard tab fits its table to the window, so its fit holds on both screens at any Windows scaling. A working tab stays at 100% view zoom and is checked for readable text only. No Windows scaling value is set. Nothing checks that a working tab fits a laptop without sideways scroll. The owner has not confirmed this pick; he named 1 or 3.

## Where it lives

- The rule is in skill `excel-windows`, section "Zoom and fit". The layout has no field for view zoom or for which tab fits to window: `lint/layout.json` keeps `devices` and `app-kinds` (lines 93 to 129) and nothing else about a view. The layout kind (the layout-kind lane of wave 1, not on main yet) will list the two screen sizes as two devices of an `excel` app kind. Zoom stays in the skill because the layout cannot hold it.
- The global rule to check each screen at every size and theme it ships in (`CLAUDE.md`, rule `verification-screens-verdict`) then reaches a workbook through those two devices. What a "screen" is for a workbook is open (record `excel-on-windows`, "Not settled").
- The master plan notes two places where the kit departs from these rulings (one tab at 115% view zoom, and a 1366x768 pop-up target at 125% Windows scaling). That is the kit coordinator's to weigh. This record rules nothing on them.

Outcome protected: a person who opens a dashboard on a 27 inch 1440p monitor or a 1080p screen reads it with no sideways scroll, and a working tab keeps the zoom the person set.

Kind: process
Home: skills/excel-windows/SKILL.md
