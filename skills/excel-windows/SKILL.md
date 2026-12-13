---
name: excel-windows
description: Use in any repo that builds or tests an Excel workbook or a macro on Windows, before you start Excel from a script, before you write VBA or a workbook look, before you set a workbook's zoom or layout, or when the owner asks for a new Excel tool. Holds the one Excel-on-Windows standard every Excel repo is to follow, with a planned check named for each row.
---

Every Excel repo of the owner is to work the same way on the PC; no tool holds a repo to it yet. Excel starts hidden, a run stops only
its own Excel, and a workbook reads well on two screens. A macro showing no dialog under test is proposed, not ruled (see "Not yet ruled").
This page is the standard. A repo's own board or tracker stays in that repo: only Excel practices
live here (owner, 13:18 CST Dec 10, as relayed to the lane that wrote this page). Rulings and
their homes: decision `excel-on-windows`. Zoom and fit: decision `excel-view-zoom`.

## State of this page

Nothing on this page is checked by a tool yet. No `excel` probe group, no shared start path and no
shared Excel check exist on main (read 2026-12-10: `GROUPS` in `lint/compliance_probes.py` has no
`excel` entry). The "Checked by" column says `prose only` for every row. The "Planned check" column
names the check a later wave builds. A planned name is not a tool that runs. Read the repo's own
checks (the kit's `toolchain/`, OFCI's checks) when you need one today, and say in your report that
the check is the repo's own.

## The standard

Where a row enters: "agreed" means all the repos agreed. "Why shown" means a recorded incident or
measure backs it. "Owner ruled" means the owner ruled the row, as the master plan records it (owner
ruling 10 in decision `excel-on-windows`). A source repo's ruling is no law for the standard (owner,
10:56 CST Dec 4).

| Practice | Rule | Entry | Checked by | Planned check |
| --- | --- | --- | --- | --- |
| Hidden starts | Every child process starts hidden. | Why shown: visible Excels on the owner's screen, 2026-11-13. Backed in this repo by decision `spawns-use-no-window` (owner, 16:20 CDT Oct 19). | prose only | shared hidden-start scanner (wave 2) |
| Own-pid stop | A run stops only the Excel it started. | Agreed. | prose only | shared start path (wave 2) |
| Dead run's Excel | A dead run's hidden Excel may be stopped only if the shared start path recorded its pid and start time. Any other hidden Excel is counted and named, never stopped. | Owner ruled (11:38 CST Dec 4). The planner's design adds that the owner's visible Excel is never touched; that sentence is not in the ruling. | prose only | shared start path (wave 2) |
| Start settings | Alerts off on every automated start. | Agreed. | prose only | shared start path (wave 2) |
| Recovery cleanup | Remove the Document Recovery entries a dead Excel left. | Why shown: measured 2026-11-14. | prose only | shared start path (wave 2) |
| TEMP per run | Each run's Excel has its own TEMP folder. This also keeps Excel's diagnostic logs, about 16 MB per start, out of the shared temp folder. | Why shown: the kit's test was red on main before the fix; OFCI measured 38 GB of logs on 2026-12-08 (that session's own measure, handed up 12:51 CST Dec 10). | prose only | shared start path (wave 2) |
| Real-Excel proof | A claim about Excel's behaviour is proven in real Excel. | Agreed. | prose only | prose only |
| No dialog under test | Proposed only: see "Not yet ruled". | Not entered. | prose only | not planned |
| Excel off GitHub | Excel cases never run on a GitHub runner. | Why shown: the runner has no Office. | prose only | prose only |
| Byte copies | Tests work on copies. Originals stay read-only. | Agreed. | prose only | prose only |
| ASCII-only macro source | Macro files hold ASCII. Glyphs come from `ChrW`. | Why shown: the VBA editor reads the ANSI code page. | prose only | macro source check (wave 2) |
| No reserved names | No macro keyword as a name. | Why shown: a 77-rollover parameter named `Tab` hung Excel. | prose only | macro source check (wave 2) |
| Text stays text | Text written through Excel lands in a Text cell. | Why shown: 77-rollover D-034, "Sep 2023" became a date. | prose only | a real-Excel case; waits on the start path |
| Formula text check | A written formula passes the formula check. | Why shown: 570 cells stripped (kit decision `sheet-layout-contract`, the sheet layout rules). | prose only | prose only |
| No IFERROR in SUMPRODUCT | `IFERROR` inside `SUMPRODUCT` returns 0 silently. Do not write it. | Why shown: an OFCI incident. | prose only | macro source check (wave 2) |
| Round, then compare | Round a money difference before a cent test. | Why shown: an OFCI incident. | prose only | prose only |
| Accessibility read | A built workbook passes the accessibility check. | Why shown: the first run found 4 charts with no alt text. | prose only | workbook accessibility check (wave 2) |
| Tab delete | Before you delete a tab, list its macro links. | Why shown: a 77-rollover debt, a button lost. | prose only | real-Excel check; waits on the start path |
| No clipboard | A slide refresh uses no clipboard. | Why shown: Windows refuses the clipboard to every process while the PC is locked (measured 2026-10-16), and the owner reports clipboard errors when many sessions run (kit decision `slide-picture-path`, how a slide picture is made). | prose only | prose only |
| Option Explicit | Every macro module starts with `Option Explicit`. | Owner ruled (02:25 CST Dec 6). Scored when the probe lands. | prose only | `excel` probe group |
| Two signals | A workbook shows each state two ways, never by colour alone. | Owner ruled (02:25 CST Dec 6). Scored when the probe lands. | prose only | `excel` probe group |
| Macro text | Macro code is kept as text files in git. The compiled macro part is never edited by hand. | Owner ruled (02:35 CST Dec 6). Scored when the probe lands. | prose only | `excel` probe group |
| Watchdog outside the run | The watchdog that stops a hung test Excel starts outside the run's process tree. | Owner ruled (02:35 CST Dec 6). The shared start path will do it. | prose only | shared start path (wave 2) |
| Error to file | Every error handler in a shipped macro writes one line to one fixed log file. | Owner ruled (09:09 CST Dec 7), in the kit's form. A shim log stays only inside a stopgap shim. | prose only | prose only |
| Glyphs | A workbook uses only marks that both Calibri and Segoe UI have, never Wingdings. | Owner ruled (09:09 CST Dec 7). Scored when the probe lands. | prose only | `excel` probe group |
| Look values | Colours, font sizes and cell looks are pointers, never numbers typed in code. | Owner ruled (09:09 CST Dec 7): "the pattern will live in claude-settings and all child repos will point to the shared theme". Ruling 14 (13:49 CST Dec 7) lets a repo commit a token block that a shared check binds to the theme. Read as, by the planner: each repo keeps one token module of its own (kit rule `kit-look-defaults`, a kit-only rule). | prose only | theme generator and check (wave 3) |
| Zoom and fit | See "Zoom and fit" below. | Owner ruled 13:25 CST Dec 7. At 09:35 CST Dec 10 he named option 1 or 3; the planner picked 3, unconfirmed. | prose only | prose only (the layout cannot hold it) |

A row that is `prose only` in both columns has no check planned, because the practice is a way of
working, not something a script can read.

## Zoom and fit

Owner ruling 13 (decision `excel-view-zoom` holds the words). The layout kind of this subdivision
will list the two screen sizes as devices (the layout-kind lane of wave 1; not on main yet). It has no field for view zoom or for which tab fits to
window, so the rules sit here.

- Judge legibility on two screen sizes only: 2560x1440 and 1920x1080.
- Build at 100% view zoom. Check that a dashboard fits on 1920x1080 and that its text reads on
  2560x1440.
- A dashboard tab fits its table to the window (Excel's Zoom to Selection, the planner's reading of his words). A working tab never
  uses fit-to-window. It stays at 100% view zoom.
- A working tab is checked for readable text only. No Windows scaling value is set, and no check
  asks whether a working tab fits a laptop without sideways scroll. This is the planner's pick of
  option 3, which the owner has not confirmed (he wrote "1 or 3"). An edit here undoes it.
- Laptops count (the planner's reading of his question "people may use this on their laptops, yes?"), and most people open Excel on 27 inch 1440p monitors (owner, 13:25 CST Dec 7;
  his words are in decision `excel-view-zoom`).
- Print scale is a separate setting from view zoom.

## The uniform look and the Compass colours

The common practices are to be the same in every Excel repo, and they live in claude-settings: zoom, fit,
two signals, glyphs, no colour typed in code, and the like. Compass's own colours are unique to the
Compass workbooks and probably live in the child repos (owner, 13:26 CST Dec 10, as relayed to the
lane that wrote this page; a paraphrase). Their specifics are planned later. That is a deferred
item in decision `excel-on-windows`, not a ruling. Until it lands, take no colour value from this
page, and copy no token into a second module of a repo (kit decision `kit-look-defaults`, one token module per repo).

## Advice, not scored

- Locate by name. Code finds a cell by a defined name or a header, not a fixed address. The kit's
  ruled board ranges are not a gap (owner, 02:25 CST Dec 6).
- Short paths. Keep a test's file paths short. Windows sometimes deals with long file paths badly
  (owner, 02:35 CST Dec 6).

## Left out of the standard

- Live formulas, "auditability is valuable when free / relevant to the end-user otherwise it's
  noise" (owner, 14:14 CST Dec 4). Each repo keeps its own rule.
- Who may write a workbook. Each repo keeps its own rule.
- Printed-quality slide pictures. Stays the kit's rule for its board deck (owner, 09:09 CST Dec 7).
- A slot count or a lease for Excel. Load is the load brake's job (decision `machine-load-brake`).
  A lease is built only for an act that breaks when too many run at once, and none is proven
  (owner, 14:14 CST Dec 4; decision `excel-on-windows`, "Load and leases").

## How a row enters

A source repo's ruling is no law for the standard (owner, 10:56 CST Dec 4). A row enters when all the
repos agree, or when a record explains why. A row that not every repo can back comes to the
owner as its own question (owner, 02:10 CST Dec 6). Never add a per-repo exception to the table
(decision `uniform-over-variants`).

## Not yet ruled

- No dialog under test. The master plan lists it as a row that enters, on a design the owner has not read; this page departs from the plan and holds it back until he has. The design: a dialog call sits only in a screen procedure,
  and a test calls a core that shows nothing. The owner has not read it (open item in the plan).
  Turning alerts off covers only Excel's own alerts, not a message box or a file picker.
- The marker a shared hidden-start scanner reads. The kit marks an allowed visible start with a
  `foreground:` comment. claude-settings marks it with a `nowindow:` comment. One must be picked.
- What a "screen" is for a workbook, and whether a hidden Excel can render a tab at a set size.
- How claude-settings tests a tool that needs Office, since GitHub's Windows runner has none.

## Starting Excel today

No shared start path exists yet. Until it does, start Excel the way the repo does, hidden, with its
own pid recorded, and never from a Bash tool call that writes under AppData. The Bash tool of the
packaged Claude app writes a copy of AppData that the owner's terminal does not see (machine note
`this-machine-msix-appdata`, machine-local, outside this repo). The general Windows rule is not on
main yet (read 2026-12-10; decision `excel-on-windows`). An agent that must run PowerShell for an
Excel step follows decision `agent-powershell-tool`. A repo's Excel tests keep their temp files in
one run folder (decision `test-temp-standard`).

## What this page does not cover

- A shared theme file with Compass colours. Deferred.
- A starter for a new Excel repo, and the shared start path's scripts. Planned, not built.
- Any workbook build. Each stays in its own repo.
