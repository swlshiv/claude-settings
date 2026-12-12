# Excel on Windows is a subdivision of claude-settings, shaped like the iOS one

## The ruling

Owner rulings of the Excel master plan, 2026-12-04 to 2026-12-10, US Central. Source: the planner's record `_excel-windows-master-plan` in the excel-ui-kit repo (`docs/decisions/`), which holds the owner's words and times. This record is the lasting home of the rulings that belong in claude-settings. It quotes an owner ruling with its time as the plan records it. It adds no quote of its own.

Status: records and skill page only. Nothing named "planned" below is built. Wave 1 of the subdivision writes these records, the skill `excel-windows` and the concept page `excel`. Waves 2 and 3 build the shared start path, the checks and the theme generator.

Scope (owner, 13:18 CST Dec 10, as relayed to this lane): only Excel practices come into claude-settings. A real Excel build, stays in its own repo.

### The rulings and the home of each

| # | Owner ruling | Home |
| --- | --- | --- |
| 1 | 10:08 CST Dec 4: Excel-on-Windows practices from the kit (excel-ui-kit) and OFCI (ofci-cap-interest) go to claude-settings. | This record; the practices are the rows of skill `excel-windows`. |
| 2 | 10:17 CST Dec 4: one session is the central planner. General Excel tests, CI and efficiencies go to it; the kit coordinator keeps only the board workbooks and decks. | Process only; no file holds it. |
| 3 | 10:56 CST Dec 4: a ruling in a source repo (kit, OFCI, 77-rollover) is no law for the shared standard. Per the plan's wording: it enters only when all the repos agree, or when its record explains why. Any other one goes to the owner. | Skill `excel-windows`, column "Entry"; and ruling 8. |
| 4 | 11:10 CST Dec 4: delivery is a PC install only, the iOS way. Nothing is copied or pinned into a consuming repo, except the look values ruling 14 allows. "Shared" means a shared machine resource. | This record, "Delivery" below. |
| 5 | 11:38 CST Dec 4: a dead run's hidden Excel from any repo may be stopped, but only one whose pid and start time the shared start path recorded. Any other hidden Excel is counted and named, never stopped. | Skill row "Dead run's Excel"; the stop is planned in wave 2. |
| 6 | 14:14 CST Dec 4: load is the load brake's job. There is no slot count. "a lease is only needed if excel has some processes that must be run at a limited amount else they break". | This record, "Load and leases" below. |
| 7 | 14:14 CST Dec 4: live formulas and who may write a workbook are left out of the standard. Each repo keeps its own rule. | Skill, "Left out". |
| 8 | 02:10 CST Dec 6: a standard-table row that not every repo can back comes to the owner as its own question. | Skill, "How a row enters". |
| 9 | 02:15 CST Dec 6: "upon verification its not stale i approbe that  sim manager takes it wide". Read as, by the planner, not the owner's words: the lease decision `lease` stands, and the packaged-app rule becomes a general Windows rule, written by the Sim Manager session. | Decision `lease`; the packaged-app rule is not on main (below). |
| 10 | 02:25 CST Dec 6 to 09:09 CST Dec 7: the row rulings. | Skill rows and "Advice, not scored". |
| 11 | 10:41 and 11:37 CST Dec 7: legibility is judged on two screen sizes only, 2560x1440 and 1920x1080. | Decision `excel-view-zoom`. |
| 12 | 10:15 and 11:37 CST Dec 7: the planner writes nothing into claude-settings yet. | Lifted by the owner's "go" at 13:26 CST Dec 10 for wave 1 (as relayed to this lane). |
| 13 | 13:25 CST Dec 7, with the 09:35 CST Dec 10 follow-up: view zoom and fit-to-window. | Decision `excel-view-zoom`; skill section "Zoom and fit". |
| 14 | 13:49 CST Dec 7: "yes that will be allowed", to the question whether a repo may commit a token block that a shared check binds to the shared theme. | This record, "Theme" below. |
| 15 | 13:49 CST Dec 7: 77-rollover "should take the kits pallette"; "if you wanna add it to your environment and/or spawn a subsession to go address that in 77-rollover's repo". Read as, by the planner, not the owner's words: a session in that repo may do the work, and it is the first repo to try the committed block. | Work in the 77-rollover repo; not a claude-settings file. |

Ruling 12 is a limit on the planner session, not a rule for others. The Sim Manager session's own work was never covered by it.

### Delivery

Ruling 4 and the shared-tool pattern of the repo agree. A child repo is to call a claude-settings tool from the PC install, and its GitHub run is to name a shared action at claude-settings' own form of pin, as the `all-jobs-passed` action (the one rollup check of a run) does (decision `action-pins-follow-sessions`, CI pins follow the session's tools; `opt-in-ci-templates-composite`, opt-in shared CI actions). The owner has not ruled that pin form for Excel (master plan, section "What claude-settings already does"). No tool is copied or pinned into a child. The look-value block of ruling 14 is the one carve-out. A repo that differs from a shared format changes to fit it (decision `uniform-over-variants`, a repo matches the shared format).

### Load and leases

Ruling 6 means Excel adds no slot count and no lease of its own. Load stays the job of the load brake (decision `machine-load-brake`). A lease is built only for an act that is proven to break when too many run at once. The master plan's audit (Explore agent, 14:19 CST Dec 4) found no such act: two hidden Excels each own their process, their TEMP and their copy. If an act is later proven to break, its lease lives in git (decision `lease`), and it does not copy the simulator lease tool's file lock. PowerPoint is the one act that breaks by design, since a second start returns the first instance; the kit's batch rule covers it, and the plan records no measured failure.

### The standard is in the skill

The standard table, with a "Checked by" name for each row, is in skill `excel-windows`. This record does not repeat it. A row's incident or measure is in the "Entry" column of that table.

### Planned, not built

Each item below has no file on main as of this record. A reader never takes a planned name as a tool that runs.

- The shared start path (wave 2): one command on the PATH that starts an own, hidden Excel, records its pid and start time, sets alerts off, runs the watchdog, removes Document Recovery entries, gives the run its own TEMP, and retries a busy start. Also its guard against a window-showing Excel start. The owner said "yes" at 13:26 CST Dec 10 to building that guard once the start path exists (as relayed to this lane). It stays repo-only until then ("repo-only for now", owner, 10:51 CST Dec 2, the kit's record `_hidden-starts`, lines 44 and 45).
- The checks that need no Excel (wave 2): hidden starts, macro source rules, workbook accessibility, as one shared action for a child's GitHub run.
- The `excel` group of the compliance probes (`lint/compliance_probes.py`, `GROUPS` at line 1826, which lists no `excel` today), and its line in skill `compliance-check`.
- The `excel` app kind and its two devices in `lint/layout.json` (the layout kind, a wave-1 lane). Today `app-kinds` holds `ios` and `web` only (`lint/layout.json` lines 115 to 129).
- The theme generator and its check (wave 3).

Known state, from this lane's brief: the brief calls commit `c6bc14008a` an Office entry guard. A read of it shows a test in the janitor's sweep tests (an ended Office entry must not share a reused pid). It is on branches only, not on main. Roadmap step `agent-owned-processes` (processes an agent owns) is todo and its PR 3300 (the step's closed pull request) is closed, per the lane brief; live state not read. The master plan's note on the packaged-app rule was read on main on 2026-12-10: main holds only the note line `install-hkcu-msix-copy` (an MSIX install copy, `docs/debts/notes.md` line 594), the machine-local note is outside the repo, and no general rule is on main. The skill points to the rule by name only after it lands.

### Theme

Ruling 14 allows a child repo to commit a token block that a shared check binds to the shared theme. Read as, by the planner, not the owner's words: it covers look values only. Each repo keeps one token module of its own; the rule against a second copy in one repo stands (owner, 10:51 CST Nov 13, kit decision `kit-look-defaults`, one token module per repo). The plan reads rulings 14 and 15 together as one set of values, the kit's palette colours and type sizes. The owner has not said so in those words.

Owner, 13:26 CST Dec 10, as relayed to this lane (a paraphrase, not a quote): the common best practices (zoom, fit-to-window, aesthetic and the like) are uniform and live in claude-settings. Compass's own colours are unique to the Compass workbooks and probably live in the child repos. The specifics come later.

### Deferred, not ruled

- Where the Compass colour values live, and how a shared check binds a child's token block to them. Status: deferred by the owner's own words above; a later plan holds the specifics. No ruling yet.

### Not settled

Each is the master plan's open list, read on 2026-12-10 and not re-measured:

- The marker a shared hidden-start scanner reads: the kit's `foreground:` comment or claude-settings' `nowindow:` comment (`MARK` in the no-window test).
- What a "screen" is for a workbook, and whether a hidden Excel can render a tab at a set window size.
- How claude-settings' own CI tests a tool that needs Office, since GitHub's Windows runner has none.
- Where the shared home lives, given Compass's rule that company code sits in the Compass GitHub organization. claude-settings' origin is `github.com/swlshiv/claude-settings`. The owner's call with IT.
- Whether a retry for a busy Excel clashes with decision `test-practices` (no retries for flaky tests). The kit's retry covers a busy or lost-connection error only, never a failed verdict.
- Whether each Excel repo keeps its own run-folder helper. The plan's session pick, not ruled: yes, as decision `test-temp-standard` says.

Outcome protected: a session that starts Excel on this PC meets one standard, never a copy of a source repo's habit, and never shows the owner a window.

Kind: process
Home: skills/excel-windows/SKILL.md
