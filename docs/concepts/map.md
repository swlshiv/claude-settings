# Concept: map

Map covers the plain-English code map in docs/map. Each member is a ruling or record that sets what docs/map/ holds, how the map checks keep it true, or where the map skill lives. A record whose rule shares the map check's grammar is listed whole. The list under "Rulings" is generated from the members below and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: map-facts-are-checked
- record: map-lists-record-named
- record: map-skill-lives-here
- record: map-tested-by-line
- record: stale-cites-at-merge
- ruling: r34

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 38366d1a5f4adbeb75c698813475ed0278b1799d

Built from records commit 1ced3835a4a8e18054eb6354a7a90d73dd6c4663

- owner, 2026-11-11T11:35:00-06:00: `"i more or less don't understand what i've built and how well built it is as i care about how it acts in the front end but there's a fuckton of backend; yes i think build it -- let me know if that should be part of the standing artifact or no; unknown; it's not very pretty and i cant tell if its exhaustive, but for a temporal table i think it's fine as is for now"` — store r34, step owner-health-tab
- record, 2026-10-30: Map facts are checked, ruling text: `Owner, 2026-10-30 16:09 CDT.` — map-facts-are-checked, no step
- record, no date: "Names." — map-lists-record-named, no step
- record, no date: "Records." — map-lists-record-named, no step
- record, no date: "MAP1." — map-lists-record-named, no step
- record, no date: "MAP10." — map-lists-record-named, no step
- record, no date: "Code files." — map-lists-record-named, no step
- record, no date: "map-show." — map-lists-record-named, no step
- record, no date: "Format version 6." — map-lists-record-named, no step
- record, 2026-10-16: The map skill lives in claude-settings, and a host pins the install link, ruling text: `` Owner, 2026-10-16: `skills/plain-english-map/` in claude-settings is the one home of the skill. `` — map-skill-lives-here, no step
- record, no date: "The line." — map-tested-by-line, no step
- record, no date: "Optional." — map-tested-by-line, no step
- record, no date: "MAP11." — map-tested-by-line, no step
- record, no date: "No new config key." — map-tested-by-line, no step
- record, no date: "Format version 5." — map-tested-by-line, no step
- record, 2026-11-01: A PR that removes a name also fixes each prose line that names it, ruling text: `The ste-lint CI step refuses a pull request that leaves stale prose of one kind.` — stale-cites-at-merge, no step
<!-- concept-rulings:end -->
