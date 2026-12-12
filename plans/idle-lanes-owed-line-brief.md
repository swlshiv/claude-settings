# Brief: the "idle-lanes pass is owed" line prints only when a pass is owed (question 80, option 80d)

Branch: `idle-lanes-owed-line` (new, from origin/main). One draft PR.

## The ruling

Owner, 20:19 CST Dec 3, 2026, by Mac mail f479dc6dbb7c, on question 80, option 80d:
"approved i guess?". Option 80d as put to him: "print the line only when the list of idle lanes
that the pass would act on is not empty. Gain: silence on a normal merge, a line you can trust
when it shows. Lose: when the live file cannot be read at all, the line is replaced by one
'could not read' line, so a broken read is still said, but an owed pass behind a broken read is
not named."

Home: decision `session-tiers` (the sentence that the code cites through `IDLE_CITE`); rewrite
that sentence in place with his words, the option and the time.

## The defect on main

merge/merge.py `idle_lanes_after_merge` (about :9035-9094) runs right after a merge lands (call
at about :6875). It calls the live file stale unless its read time is later than the merge
commit's time (about :9079), which no file can be at that moment, so the owed line prints on
every merge (131 merges since Nov 30). When the live file is older than 60 minutes or has no
sessions list (skills/roadmap/build.py `STALE_LIVE_MINUTES` about :185, checks about :887 and
:893-894), merge.py about :9088 prints the owed line in its "reads unknown" form.

## The change

1. After a merge, print the owed line only when the list of idle lanes the pass would act on is
   not empty. An empty list prints nothing.
2. When the live file or the lane list cannot be read, print exactly one line that says the read
   failed and names what could not be read. Never print "owed" for a failed read, and never
   print nothing for it (a read that could not run is unknown, not clear).
3. Add NOTHING else: no change to `merge --idle-lanes` itself, to who may run it, to the
   60-minute rule in build.py, or to any role check.

## Red cases first (red on origin/main)

Prior test: merge/test_merge.py has the idle-lanes notice cases (one sets readAt to the merge
time plus 1 s, about :1472). Extend or re-point those; a case that expects the owed line after
a merge with no idle lane is stale under this ruling: re-point it, red then green.
(a) merge lands, live file read before the merge, no idle lane: no owed line. (red on main)
(b) merge lands, one or more idle lanes the pass would act on: the owed line prints, and names
    the count or the lanes as main's line does.
(c) live file unreadable or missing: exactly one "could not read" line, no "owed" word.
(d) live file older than 60 minutes or with no sessions list: say which of (b) or (c) the code
    can honestly give (if the idle list cannot be built from it, it is (c)); pin that.
(e) the merge's own exit code and its other output do not change in any of these.

## Limits

- Touch merge/merge.py only inside `idle_lanes_after_merge` and its message constants;
  PR 4250 touches merge.py lines about 2978-3190 and hats PR 1 touches hooks/guard_merge.py and
  lint/report_guard.py: stay clear of both.
- Do not touch decision `test-practices`, rule `roles-each-layer-proves-once` or the spawn
  guard's brief checks (the Mac parent's PR 4255).
- Run merge/test_merge.py's touched cases only (by `-k`), through `verdict`. Never the whole
  `cheap-lints`, never a whole heavy suite.
- Comments say what and why; no history. Public repo: no secrets or personal data.

## Done

Test author: the cases red on origin/main with the red run in the commit trailer. Builder: all
green; the record sentence rewritten; `check_ruling_kind` and the rules-and-records check pass.
Report in 12 lines or fewer.
