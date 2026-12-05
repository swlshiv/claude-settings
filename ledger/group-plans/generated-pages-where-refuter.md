# Where the generated pages live (question 108): the refuter's verdict

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-where-plan.md

## Plan, word for word

**Verdict: revise.** The recommendation can stand: (d), or (a) if the owner browses the pages on GitHub. Three things need fixing in the option text first: one cited file does not exist, one reader is missing, and one cost the plan calls unmeasured is on record. One framing also overstates the case against (b).

Extra parts: none. The file holds the brief and the plan under a ledger heading, and I judged only those. I read main at 482ff89f72. Main moved from 873264b645, but only by an ios-apps merge, so nothing cited here changed. The roadmap branch is at 3a5e010e4b and `stable` at 5a47ca99a4.

## Premises
- **111c moves all three pages off PR branches.** Holds (picks file, line 6).
- **CI writes the pages only because it runs after each change to main.** Holds. The generator is a plain script.
- **Concept blocks also read the ruled store on the roadmap branch.** Holds. `hook_catalog.py:73` imports `ruled_store`, and `merge.py:2893-2898` fetches the roadmap branch before the concept write. The roadmap branch has no `.github/` folder.
- **"The race" decides it, and the guard is keyed to the writer.** Partly fails.
  - The guard `roadmap-one-writer` judges only a session's `git push` (`guard.py:202-206`, `guard_merge.py:3024`). A CI push is outside it.
  - What changes under (b) is the "one writer" sentence in decision `runner-state-on-record` (the batch runner's state file, line 5). No guard is at stake.
  - Two writers on separate paths of one branch cost a retry when a push is refused for being behind. That is not the PR page clash 111c removed. The plan says (b) brings back "the same two-writer race that 111c just ruled out of PRs", which overstates it to the owner.
- **The page's live content is in the artifact's database, and `waiting/` is a backup copy.** Holds (`skills/waiting-page/SKILL.md:15-16`, and line 27 says when the copy is made).
  - `waiting/` last changed 2026-11-19 (2c1a483799).
  - "Answers given since Nov 19 exist only in the artifact" assumes such answers exist. That is unknown.
- **The roadmap branch is not idle.** Holds. 3a5e010e4b is from 00:28 Dec 5, and `lease/triage` is held.
- **`plans/runner-state.json` is absent from the roadmap branch.** Holds.
- **Nothing reads `roadmap.html`.** Holds as far as I could find: only `build.py:15,253,255` names it. Its last commit is cbc0c9e3cd, Nov 19.
- **The page's Records view does not read `docs/records.md`.** Holds. `build.py` `records()` (:696) reads the record folders, so (d) does not break the Status tab.
- **Cites I spot-checked:** `layout.py:545`, `merge.py:2869`, `GLOSSARY.md:64` and `layout-extras.json:41` (`"page-writer": "none"`) all hold.

## Gaps (they change the file lists or cost lines, not the pick)
1. **`docs/concepts/README.md` does not exist on main.** `git ls-tree` lists 28 pages and no README. Option (d)'s "Files" and section 5 cite it. The build plan's slice E does too.
2. **A reader is missing: `agents/reviewer.md:93`.** It tells a round-1 reviewer to "Grep `docs/decisions/` and `docs/records.md`". Under every option, slice E must re-point or drop that line. Under (d) the file is absent or ignored, so the grep silently finds nothing.
3. **The generator costs are measured.** `docs/decisions/records-index-at-merge.md:62-64` gives about 15 s for the catalog, about 14 s for the concept write after one fetch of the roadmap branch, and a 0.56 s median for a records-only run. (d)'s Lose line and the Unknowns should cite these. A reader under (d) pays about 30 s for every page.

## Simpler route
None simpler than (d). Moving main by CI push is barred (`git-main-only-by-pr`, and the ruleset bypass covers PRs only). A Pages deployment would give a browsable view with no branch, but it adds a repo setting and a different token. (a) is the simpler browsable route, so the plan's pair is right.

## Acts the plan adds that the task does not need
None that matter. The roadmap.html follow-up is rightly split out as triage work. (b) correctly collapses into (a) when read by kind.

## Fix before asking question 108 again
- Correct (d)'s file list: drop the README, add `agents/reviewer.md:93`.
- Put the measured times into (d)'s cost line.
- Reword (b)'s Lose line: it breaks the one-writer decision and needs a retry or lease design. It does not bring back 111c's clash.

Files:
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-where-plan.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\agents\reviewer.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\records-index-at-merge.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\runner-state-on-record.md`

I started no background task.
