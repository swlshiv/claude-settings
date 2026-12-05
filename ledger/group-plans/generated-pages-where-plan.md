# Where the generated pages live (question 108): brief and plan on the split by kind

## Brief, word for word

Plan an answer to an owner question in swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings; read the default branch by `git fetch -q origin main roadmap` then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; switch no branch; edit nothing; write no scratch file outside your own subfolder of the scratchpad).
Context: the owner ruled that the three generated pages (docs/records.md, docs/catalog.md, docs/concepts/) leave PR branches ("c: move all three now (about 110 files)... approved", about 23:16 CST Dec 4, 2026). Read whole first: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md, generated-pages-move-refuter.md and generated-pages-move-picks.md (the picks file wins). I then asked him question 108, where the pages live: 108a a dedicated pages branch written by a CI job; 108b the roadmap branch written by CI; 108c no stored copy.
His reply, typed at 00:28 CST Dec 5, 2026, word for word: "can you explain why CI is the writer for pages branch, is it cuz CI generates these prose structures? if so, should it be like ephemeral stuff is one branch and more evergreen items are on another branch? so items like waiting page are one branch but i think the waiting page within the artifact is just one merged page within a larger artifact that had like rpeo plans, etc, should that now go into the evergreen branch? mayb esend a plan+refute on this?"
(The Mac lane already told him why CI writes: a script builds the pages from main's own files, so the writer must run after each change to main.)
Your task: plan how generated and record-like output should be split by kind across branches or stores, so I can put question 108 to him again with real options. Find out, by reading, and state with file and symbol:
1. Every kind of generated or machine-written output this repo keeps today and where each lives: the three pages; the waiting page and the larger one-page artifact it sits in (skill waiting-page, lint/layout.py waiting-page, .claude/layout-extras.json, the roadmap skill and its page block, waiting/items on the record branch); the roadmap branch's contents (plans, runner state, the ruled store, waiting items, briefs); the stable branch; lease refs; the ledger branch; anything else a tool writes outside PRs.
2. For each: who writes it (a session under a lease, CI, the merge tool), how often it changes, who reads it, and whether it is rebuilt wholly from other files (derivable) or holds facts that live nowhere else (a record).
3. What "ephemeral" and "evergreen" would mean here in those terms, and which outputs fall on each side. Say plainly where his picture differs from what the code does (for example whether the waiting page's data is in a git branch at all or in the artifact's own database).
4. Options for question 108 again, each with where the three pages go, what else moves (if anything), writers, the decisions that must change (runner-state-on-record's one writer, records-index-at-merge), files touched, and Gain and Lose for the owner. Include at least: (a) a dedicated branch for wholly derived pages, the roadmap branch unchanged; (b) two branches by his split, naming exactly what moves to each; (c) the derived pages rendered into the existing one-page artifact instead of any branch; (d) no stored copy. Recommend one and say why.
5. What in slices D and E of the build plan changes under each option, and what does not depend on the answer at all.
6. Risks, and anything unknown after reading.
Keep it under 180 lines. The ledger is public: no private repo names.

## Plan, word for word

**Recommendation: (d), no stored copy.** If the owner browses these pages on GitHub, take (a), a dedicated `generated-pages` branch with the roadmap branch unchanged. (d) is a subset of (a): slice D can be added later with nothing undone. His split by lifetime ("ephemeral" vs "evergreen") does not pick the branch. Two other facts do: who writes the branch, and whether a lost file can be rebuilt. The live data of his "waiting page" is not in any branch. It sits in the page's artifact database.

Read at origin/main 873264b645, origin/roadmap 3a5e010e4b, origin/stable 5a47ca99a4. Nothing written. I name the page by its glossary term, "the page"; "waiting page" is in its Not cell (GLOSSARY.md:64).

## Premises
- [owner, relayed] Ruling 111c moves all three generated pages off PR branches. **Holds as relayed** (picks file:6).
- [owner, his message] CI writes the pages because CI generates them. **Holds in part.** The generator is a script any process can run (`lint/hook_catalog.py`). CI is picked only because it runs after every change to main with no session awake.
- [relayed, Mac lane] The pages are built "from main's own files". **Incomplete.** Concept blocks also read the ruled store on origin/roadmap (`hook_catalog.py:73` imports `ruled_store`; `CONCEPT_BUILT` :790). The roadmap branch has no `.github/` (its tree root), so a push there starts no workflow.
- [owner, his message] Branches should split by lifetime. **Fails as the deciding fact.** The race comes from two writers on one branch, and the guard is keyed to the writer (`hooks/guard.py:202-206`, `guard_merge.py:3023-3034`, `RECORD_WRITER_TIER = "triage"`).
- [owner, his message] The waiting page lives in a branch. **Fails.** All its content lives in the artifact's database (`skills/waiting-page/SKILL.md:15-16`). The roadmap branch holds a backup copy, `waiting/` (`reference/copies-and-accounts.md`, "Keep a copy in the repo"). That copy last changed 2026-11-19.
- [owner, his message] The waiting page is one part of a larger page that holds plans. **Holds.** One page with a Questions tab (database) and a Status tab (the roadmap block, spliced into the page HTML; `reference/repo-pages.md:38-61`). The Status tab's Records view shows counts and the newest five entries per kind, linked to GitHub (`skills/roadmap/SKILL.md`, "Records and health").
- [read, build plan P11] The roadmap branch has been idle since Nov 26. **Fails.** Commit 3a5e010e4b (retire ruling r43) landed at 00:28 Dec 5 under `lease/triage`, also taken at 00:28.
- [read, build plan Q1(i)] A CI writer on the roadmap branch changes decision `runner-state-on-record` (the batch runner's state file, triage its one writer). **Holds.** Its "The ruling" section says "triage is the one writer". `plans/runner-state.json` does not exist on origin/roadmap.

## 1–2. What the repo writes outside PRs today

| Output | Where | Writer | Changes | Readers | Kind |
|---|---|---|---|---|---|
| `docs/records.md`, `docs/catalog.md` | main, via each PR | merge tool, ready pass (`merge.py` `rebuild_pages` :2869-2907) | every ready pass | people (`README.md:33`), sessions (`docs/map/hooks.md:3`), merge proofs until slice F | derived |
| `docs/concepts/*.md` generated block | main, via each PR | same ready pass | every ready pass | same | derived (from main plus the ruled store); hand text outside the block is a record (`check_silent_undo.py:970-983`) |
| The page: items, answers, groups, asks, meta, receipts | artifact database (`SKILL.md:52-56`) | page writer (triage holder), owner's clicks | per question | owner, owning sessions | **record**: owner answers exist only here until exported |
| The page: roadmap block | page HTML | page writer: `skills/roadmap/build.py --block`, then `splice.py` | each roadmap bake | owner | derived |
| The page: design mockups | page HTML `designData` (`SKILL.md:16`) | page writer | per design | owner | record |
| `roadmap/data/` (2,370 files: steps, topics, meta) | roadmap branch | triage holder under `lease/triage` | last Nov 26 | build.py, guard (step grants), sessions | record |
| `roadmap/rulings/` (470) | roadmap branch | triage holder | today | `lint/ruled_store.py`, session start, question judge, concept blocks | record |
| `waiting/` (1,842) | roadmap branch | page writer, `export_page.py` | last Nov 19 | rebuild after a lost page | record (backup copy) |
| `plans/` 378, `briefs/` 125, `designs/` 195, `artifacts/` 274, `handoffs/` 35, `roadmap/outbox/` 7, `roadmap/live/` 2 | roadmap branch | triage holder; a lane may push only its own `outbox/&lt;slug&gt;-handoff.md` (`guard_merge.py` `RECORD_FORM_TEXT`) | mostly Nov 9–19 | sessions | record |
| `roadmap/roadmap.html` | roadmap branch | `build.py` without `--block` (`build.py:255` `OUTPUT`) | last Nov 19, data Nov 26 | **none found**: the old roadmap artifact gets no more publishes (roadmap/README.md) | derived, already stale |
| `stable` | branch | CI: `stable.yml`, `actions/stable-mover/run.sh` | each green main run | installers, merge tool, the live `~/.claude` checkout | derived (pointer only) |
| `lease/&lt;name&gt;` (one held now: `lease/triage`) | branch, parentless commit | `hooks/lease.py` (:54 `REF_PREFIX`) take, give back, lift | per hat change | guards | state, no history value |
| `ledger/sim-manager`, `ledger/mac-lane` | branches | `bin/push-ledger` (Sim Manager); the Mac lane's writer is **unknown** | many times a day | owner, sessions | record |

Also outside PRs: `archive/*` (737, session archive-then-delete), `handoff/*` (25, old lane handoffs, last Nov 8), and CI's red-job PR comments. Local state (`~/.claude/state`, the compile-queue bare repo) never reaches origin.

## 3. What "ephemeral" and "evergreen" mean here
- **Ephemeral, said precisely, means derived.** It can be deleted and rebuilt from other files with nothing lost. Its history has no value. That covers the three pages, roadmap.html, the roadmap block and `stable`. Leases are short-lived state, not derived.
- **Evergreen means a record.** It holds facts that live nowhere else. That covers steps, rulings, plans, briefs, designs, artifact copies, the `waiting/` copy and the ledger. Waiting items are short-lived but are still records: once the page is lost, the copy is their only home.
- **Where his picture differs from the code:**
  - The waiting data is not a branch item. It lives in the artifact's database, and `waiting/` is a backup copy, 16 days stale.
  - The "larger artifact" is the same page. Its Status tab is derived and lives in the page HTML, not in a branch.
  - The roadmap branch already holds one derived file, roadmap.html. It went stale because nothing makes anyone rebuild it. Derived output on a record branch rots this way.

## 4. Options for question 108, asked again
**(a) Dedicated `generated-pages` branch, written by CI; roadmap branch unchanged.**
- Pages: an orphan branch, with links made absolute to main (pick 6). `pages.yml` runs on each push to main.
- Writers: CI alone. The roadmap branch keeps triage alone.
- Moves: nothing else. Variant: roadmap.html could move here too, but its builder reads roadmap data, which CI never sees on a push. Deleting it is simpler (see Next).
- Decisions: `records-index-at-merge` and `hook-catalog-page` are rewritten (needed under every option). `runner-state-on-record` is unchanged.
- Files: slice D's ~5, plus E's pointer lines.
- Gain: one writer per branch; pages stay one click away on GitHub. Lose: one more branch, a `contents: write` token, a caller workflow per child repo (Q2a), and a lag of one job run. Concept blocks lag ruled-store changes until the next push to main. Today they wait for the next ready pass, about the same.

**(b) Two branches by his split, read literally.**
- Evergreen = the roadmap branch keeps `roadmap/data`, `rulings`, `plans`, `briefs`, `designs`, `artifacts` and its `CLAUDE.md`.
- Ephemeral = a new branch takes the three pages, roadmap.html, `waiting/`, `roadmap/outbox`, `roadmap/live`, `handoffs/` and the future `plans/runner-state.json`. About 1,890 files move.
- Writers: CI and triage both write the ephemeral branch. That is the same two-writer race that 111c just ruled out of PRs.
- Decisions: `runner-state-on-record` (file path), `waiting-data-in-repo` and `copies-and-accounts.md` (copy branch), `session-tiers` (triage writes two branches), and `records-index-at-merge`.
- Files: all of D, plus:
  - `lint/layout.py` `record_branch()` (:545, a single key);
  - the roadmap-one-writer guard and its test;
  - `check_runner_state.py` recover;
  - `skills/project-ops/scripts/scaffold.py` and the record-branch templates (child repos);
  - the roadmap branch's `CLAUDE.md`;
  - a migration on the record branch.
- Gain: matches his picture. Lose: the largest build, a race again, and nothing any reader sees. **Not recommended.**
- Read by kind instead (derived vs record), (b) collapses into (a): triage stays the only writer of the roadmap branch, and `runner-state-on-record` does not change.

**(c) Render the derived pages into the page (the repo's one page).**
- Pages: a new block in the page HTML, or a wider Records view.
- Writer: the page writer at its wake. CI cannot publish an artifact.
- Decisions: `SKILL.md:15-16` gains a third in-page exception; `repo-pages.md` "Update the roadmap block"; `waiting-data-in-repo`; `records-index-at-merge`.
- Files: `skills/roadmap/build.py` or `hook_catalog.py` (block output), `splice.py`, `page.html`, `test_splice.py`, `tests/page.test.mjs`, `test_build.py`, `SKILL.md`, `repo-pages.md`.
- Gain: one place for the owner, no token, no branch.
- Lose:
  - This repo's extras say `"page-writer": "none"`, so pages go stale until a session wakes (the copy's 16 days show the risk).
  - The page is private while the repo is public. `README.md:33` and child repos cannot point to it or `git show` it.
  - Each child repo needs its own page and writer, and some have no record branch (build plan P5).

**(d) No stored copy.**
- Pages: none. A reader runs `python3 lint/hook_catalog.py --out &lt;dir&gt;` (slice A adds `--out`).
- Writers: none.
- Decisions: `records-index-at-merge` says "no stored copy"; `hook-catalog-page`.
- Files: E's pointer lines only (`README.md:33`, `docs/map/hooks.md:3`, `docs/concepts/README.md`). Slice D drops out. Slice G shrinks to a `.gitignore` line and a delete per child repo. Q2 and pick 6 go away.
- Gain: the smallest build, no token, no lag, nothing to go stale, and no program reads a stored page after F (per the build plan's F list).
- Lose: no index to browse on GitHub. A session pays one generator run: the concept part takes about 14 s with the roadmap fetch (refuter, `merge.py:2893-2898`); records and catalog are unmeasured. Concept hand text stays on main under Q3's default.

(The old 108b, the roadmap branch written by CI, is (b)'s race without (b)'s move. It also changes `runner-state-on-record`. Drop it.)

**Why (d):** it serves the outcome with the least moving parts, and it is a strict subset of (a). If a reader misses the browsable page, adding (a) later costs slice D and a caller workflow per child repo, and nothing is undone. The deciding fact is the owner's own: does he open `docs/records.md`, `docs/catalog.md` or the concept pages on GitHub? Put that sentence in the option text.

## 5. Effect on slices D and E
- **Same under every option:**
  - Slice A (narrow form) and slice C (narrow form).
  - In E1: delete the two pages, list them in `.gitignore`, layout kind `records-index` with `test_layout.py` and the compliance probe, `operating-model.md:69`, and the `Drops-lines:` lines.
  - E2's block emptying (gated by Q3), the record rewrite list apart from the sentence that says where pages live, and F's deletes.
- **D:** (a) as planned. (b) as planned, after a layout and guard slice and a record-branch migration slice under the triage lease. (c) becomes a page-block slice with no workflow. (d) is dropped.
- **E:** the pointer text and E's start condition "D green on one push". (a) and (b) keep that condition. (c) and (d) drop it, so E needs only "C on stable, A on main" (pick 3).
- **G and F:** G's contents follow D (a caller workflow, or none). F's start condition waits on G, so (d) shortens it.

## 6. Risks and unknowns
- Under (a) and (b), the concept blocks get no rebuild on a ruled-store push unless a `schedule` trigger is added. That is the builder's pick; the cost is one runner job per tick.
- Under (a), a window opens if E lands before D's first green run: no stored page exists. Keep D before E.
- Under (c), the pages are as fresh as the last writer wake, with no writer named for this repo.
- `waiting/` lags the live page by 16 days. Answers given since Nov 19 exist only in the artifact. This is separate from 108, but it is a record at risk.
- **Unknown:** whether the owner browses these pages; the generator's run time for records and catalog; the full set of child repos (no gh call named); the writer of `ledger/mac-lane`.
- I planned no test or merge change of my own, so I read neither `test-practices` nor `merge-practices`. The build plan's citations of them (P2, P11, P12) stand.

## Input Needed
- **Question 108, asked again:** (a) a `generated-pages` branch written by CI, (b) two branches by lifetime, (c) inside the page, (d) no stored copy. Recommend (d), or (a) if he browses the pages on GitHub. Slices A, C and the shared part of E1 go on meanwhile.

## Next
- A refuter gets this brief and plan.
- A follow-up for triage, not part of 108: roadmap.html is derived, read by nothing found, and stale since Nov 19. Delete it, or stop committing it (`skills/roadmap/build.py:255`; the roadmap branch's `CLAUDE.md` write chain). Either is undoable.
- Privacy: child repos are left unnamed and no artifact URLs are given. The roadmap branch's `CLAUDE.md` and the extras file name them, so do not quote either in the ledger.

Key files:
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\waiting-page\SKILL.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\waiting-page\reference\copies-and-accounts.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\waiting-page\reference\repo-pages.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\SKILL.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\build.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\layout.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\lease.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\runner-state-on-record.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\records-index-at-merge.md`
- `C:\Users\ShivamSemwal\Clones\claude-settings\.claude\layout-extras.json`

No background task was started.
