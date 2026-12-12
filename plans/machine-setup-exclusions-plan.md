# Durable indexer and watcher exclusions (Opus Plan, 20:43 CST Nov 25)

Owner ask 20:37: "how are we gonna save this long term -- and like for windows/cloud?"

## Plan (word for word)

PARTIAL: the plan below fully covers the Mac. Windows and cloud are proposed slices and are unverified. The main finding is that the Mac stall comes from how builds are made, not only from a missing Spotlight exclusion: 245 folders (114 GB) sit in `~/Library/Developer/Xcode/DerivedData`, and only 4 of them belong to a checkout that still exists.

**Premises** (holds / fails / unknown)
1. The file-change service grew to 48 GB because Spotlight was indexing build output. Source: owner's report. **Unknown.** Nothing measured it, and excluding folders from Spotlight may not stop that service logging the writes.
2. `~/Developer` was already excluded from Spotlight and `~/Library/Developer` was not. Source: owner. **Unknown.** The exclusion list can only be read as root.
3. Xcode build output lands where Spotlight indexes it. Source: brief. **Holds.** Read today:
   - 45 folders come from this repo's own test-temp runs. Which test wrote them is unknown.
   - 37 come from agent worktrees that no longer exist.
   - 154 have no `info.plist`, so their writer is unknown.
   - The degen `Makefile:147` and the ios-apps template both pass `-derivedDataPath build`. So other callers write there: the simulator build tool, which has no derived-data option, and plain `xcodebuild -list` or `-showBuildSettings`.
4. The three owner rulings of Nov 25 (10:48, 19:09, 19:26). Source: brief only. **Unknown:** none of them has a home in `docs/`.
5. A start check can confirm the setting on every platform. Source: brief. **Fails** in two places:
   - `hooks/start_check.py:19` promises it starts no process.
   - On Windows, a non-admin likely cannot read Defender's exclusions (unverified).

**Homes** (each extends an existing one, no new concept)
- Folder list: one root text file read by both `install.sh` and `install.ps1`, following `hooks/guard-set.txt` (`docs/map/homes.md:16`). Clone roots come from `janitor/sweep.py:156`, not a copy. Temp and Xcode lines carry an OS tag. Name unknown: `GLOSSARY.md` has no term for it.
- Practice rules: a new decision (slug ≤32 characters) that records the three Nov 25 rulings. It must merge first, per rule `output-answer-has-a-home`.

**Steps, in order**
1. RECORDED: the decision above, plus a debt for the unknown writers.
2. Xcode derived data goes inside the worktree, so it leaves with the worktree:
   - `install.sh` writes Xcode's "Relative" Derived Data setting, after the owner says yes once. This covers the simulator build tool and Xcode itself, which a Bash guard cannot reach.
   - Risk: Degen's project sits in `native/`, so its data would land in `native/DerivedData`. The reap list (`sweep.py:3026`) may only match `DerivedData` at the worktree root, so that path may not be reaped.
3. `janitor/sweep.py` gains a step that removes a DerivedData folder whose recorded workspace path is gone. It judges by orphan status, not size. A folder with no `info.plist` is kept until its writer is known.
4. Mac, Spotlight: `install.sh` prints the folders missing from Spotlight Privacy, and the owner adds them. Xcode's own `.noindex` folders show the naming works, but `Products`, `Logs` and `SourcePackages` are not covered by it. Whether `.metadata_never_index` still works is untested.
5. Windows (unverified): `install.ps1` prints one admin command per folder, `Add-MpPreference -ExclusionPath` covering clone roots, `%TEMP%\claude`, `~\.claude` and the npm and pip caches. Windows Search exclusion via the not-indexed attribute and a Dev Drive are candidates to test, not claims.
6. Cloud: not applicable. There is no indexer or antivirus to set, and the load brake (decision `machine-load-brake`) already covers the disk. A cloud indexer is unverified but unlikely.
7. Start check: `hooks/start_check.py` reads Xcode's preferences file directly, starting no process, and flags only a confirmed miss. Spotlight and Defender are checked in the installers, not at start, because those reads need root or admin.

**Owner's acts**
- Mac: the Spotlight Privacy entries (System Settings, or sudo), the one-time yes for Xcode's Derived Data setting, and a yes for the one-time delete of today's 114 GB.
- Windows: every Defender exclusion or Dev Drive step, run from an elevated PowerShell.

**Measures** (yes/no checks, no size checks)
- An agent build creates no new folder under `~/Library/Developer/Xcode/DerivedData`.
- `xcodebuild -showBuildSettings` puts `BUILD_DIR` inside the worktree.
- `mdfind -onlyin` returns nothing for each listed folder.
- The janitor preview lists 0 orphan folders after a clean run.
- On Windows, an elevated `Get-MpPreference` lists each folder.
- New tests go red first through `bin/red-run` with a green control beside them, and fail for the named cause (test practices P2 and P3).

**Conflicts with the 19:09 "no size budgets" ruling** (stale-decision protocol; waiting for the owner's grant, not dropped):
- Debt `build-disk-guard` plans a 20 GB build threshold.
- The ios-apps skill's "Disk floor" bullet says to keep 15 GB free and check before each build.

**Next:** a refuter reads this plan (decision `plan-refuter`). The Windows and cloud slices need a Windows session to verify them.

## Refuter verdict (Opus, 20:45 CST): ACCEPT WITH CHANGES
- Step 2's risk fails: a bare DerivedData name matches at any depth (sweep.py:3026; decision build-dirs-reaped-at-agent-end already reaps in-worktree DerivedData). Cite that decision.
- Step 4 contradicts premise 2: install.sh can't read the root-only exclusion list; probe with mdfind -onlyin per folder.
- Unknown: whether xcodebuild and the simulator build tool honour Xcode's Relative setting (measure 2 tests it).
- Simpler: drop step 3 (orphan DerivedData sweep) until measure 1 goes red; drop step 7 (start check), since install rewrites it on merge reinstall.
- Gaps: DerivedData untracked in primary checkouts (add gitignore line to the ios-apps template and each iOS repo); name where the owner's one-time yes is stored, skip under --cloud; the folder list cannot be a plain text file if clone roots are computed (say how install.ps1 gets them); Windows Search and Dev Drive have no measure.
- Owner: yes to Xcode Relative DerivedData; yes to one-time delete of today's 114 GB; stale-decision on debt build-disk-guard (20 GB threshold) and ios-apps Disk floor (15 GB) vs the 19:09 no-budgets ruling.
