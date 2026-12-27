**Verdict: revise.** An ungraded listing plus a short CI text is the right size. The search is aimed at the wrong calls, one key premise fails, and part of the CI text already exists.

Read: worktree 2430b816a5, local origin/main ada1bcc2a4 (not fetched). Children at banchi 3346de2, q_max c0c2e13, degen 3ab8e75, home 9f603b6, mailaudit cd84016. I made no GitHub call. The brief holds no extra parts.

## Premises that fail
- **P3, "a scattered probe caused a real fault".** The fault was real, but scatter did not cause it.
  - The server never collected its ended child. Signal 0 succeeds on such a zombie (banchi `server/pipeline_routes.py:85-92`, `:329-340`). One home that used signal 0 would have had the same fault.
  - So step 4.4's "a second child" counts from a false first case. No fault from scatter is on record in what I read.
- **Section 1, "CI gets none of it. Nothing is importable".** This is too wide for CI. A child's CI already runs `bin/hang-shell` from the claude-settings copy that GitHub downloads (`skills/ci-hygiene/snippets.md`, "Hang stop in a child repo"), and it runs shared actions. The claim holds for shipped code. No act changes.
- **Section 2, the searches as printed.** In `git grep -E`, `\|` is a literal bar. Copied as printed, the pid and process-tree patterns match 0 files in all five children. Use several `-e` flags, as other `probes.md` rows do.
- **Section 2, "mailaudit prints nothing".** This is true only with a file-type filter, which the plan does not state. Without one, two notes under mailaudit `docs/design/design-churn/mockups/` match `UIPasteboard`.
- **Section 2, the pid row serves the goal.** The goal is an act that differs per system. Every banchi pid call is the same `os.kill(pid, 0)` with no system branch. It is duplicate code, not a system part.
- **Step 0, "#5950 merges first".** This is not needed. The three-level rule is already on origin/main (`docs/decisions/tool-names-one-table.md:16-24`). Only a cite of `check_one_home.py` would need #5950.

## Premises that hold
- **P1.** I reran it: 138, 35, 7, 2 and 1 hits. 8 are pid calls, all in banchi. The cloud rule finds none.
- **P2.** The home names in `lint/check_one_home.py` come from the parent's own modules.
- **P4.** `scripts/janitor.py:72-93` states its reason. `scripts/serve.py:2059` and `:2152` are waits. `identify/sweep.py:225` and `store/submissions.py:174` are true duplicates, and they disagree: when `ps` answers with nothing, the first says dead and the second says alive.
- **P5.**
  - degen has six clipboard blocks in five files. `HoldMenu.swift:34` already says "The one home of the pasteboard write", and `TelegramChatView.swift:267` claims the same for the chat.
  - q_max `harness/perf/lib.mjs:42` and `harness/specimen/verify.mjs:80` are two tree kills.
- **P6.** The plan is right not to act. The child line runs `bash -e` when no shell is named.
- **No hand marker.** Correct: `SKILL.md` makes an unread hand row `unknown` in strict.
- **CI gap.** q_max has 15 `runs-on` lines, all Ubuntu. Its debt `msys-call-only-windows-cases` records the green mutant.
- **P7 stays unknown.** joyous, ios-adblock and frag-head-beta are not on this machine.

## False alarms, measured (product files, tests left out)

| Child, act | Listed | True duplicates | False alarms |
|---|---|---|---|
| banchi, pid | 6 files, 16 lines | 2 files | 4 files; 8 of the 16 lines are comments or docstrings |
| q_max, process | 4 files | 2 files (`taskkill`) | 2 files (`Win32_Process`), which read the process table, a different act |
| degen, clipboard | 5 files | 5 files | 0 |

- Banchi's 8 real pid calls: 2 duplicates, 1 stated reason, 2 waits, 3 checks on a recorded process (`serve.py:408`, `reap.py:379`, `reap.py:512`). A generous reader could count `reap.py:379` as a third duplicate.
- **The search misses banchi's clearest system act.** `scripts/launchagent.py:21-49` is "the shared installer" (`backup-daily.py:84`). `scripts/demo-mirror-daily.py:323-349` repeats it nearly line for line. `scripts/serve.py:2204-2254` writes a third form.

## Simpler route
Search for the names of system tools, one act per name, and list a name only when two or more product files hold it.

- Names: `launchctl`, `taskkill`, `Win32_Process`, `UIPasteboard`.
- Result on the five: banchi 1 group (4 files), q_max 2 groups, degen 1, home 0, mailaudit 0. Three of the four groups hold a true duplicate. `Win32_Process` is the doubtful one.
- Leave out `UIApplication.shared` and `NSWorkspace.shared`. They hit 7 degen files for mostly unrelated acts.
- It gives up banchi's pid pair. Report that pair once, by hand.
- These names are also tuned on known children, so they prove little about a new one.

**Doing nothing** is close. The duplicates in the known children are already found, and a listing adds nothing for them. It pays only for the three unseen children and for later code. That justifies one bullet, not three files.

## Gaps
- **One verdict per act cannot describe a mixed group.** Banchi's pid group is two duplicates, one stated reason and several different questions. Print a verdict per file, or name the pair.
- **Step 4.2 has no unit.** "Most of its listed groups" means nothing with one group per act. Count files.
- **Step 4.3 can hardly cancel.** Three of five children already give a "same question" group, so only the owner's refusal cancels it.
- **The trial cannot run here.** It needs three repos that this machine lacks. Say who reads them, or do not make PR A wait for it.
- **Two of the ci-hygiene lines exist.** `platforms.md:26` already says a second platform may run weekly or by hand, outside the required check. `platforms.md:83` already says "not proven by CI", for browser runs. Widen those lines and do not add a section that repeats them.
- **The listing leaves no trace.** It is not in the scorecard, and strict never prints it. A child is told only when a session runs the whole skill. The plan should say so.
- **Not needed:** a `probes.md` section and an `arrives.md` line. `Caution`, the plan's own model, lives wholly in `SKILL.md`.
- "Keep it there" stays unmet, and the plan says so honestly. That is the owner's call.

## Slices I would build, in order
1. **No pull request: give the owner the known finds as lane picks.** Child edits need his word.
   - degen: use `HoldMenu.pasteboard` as the one home.
   - q_max: one `killTree`.
   - banchi: `demo-mirror-daily.py` calls `launchagent.py`.
   - banchi: one pid reader for `sweep.py` and `submissions.py`, with one answer for an empty `ps`.
2. **PR, ci-hygiene, `platforms.md` only.** Widen lines 26 and 83 to any system part. Add two lines: pass the system in as an argument, so Linux tests each branch; a fake proves the caller, never the part.
3. **PR, compliance-check, one bullet in `SKILL.md` beside `Caution`.**
   - Use the system-tool names above, `-e` flags, a stated file-type filter and tests left out. Give a verdict per file and no grade.
   - Proof at pinned SHAs: it lists banchi's `launchctl` files and q_max's two kills, and prints nothing on home and mailaudit.
4. **First run on the three unseen children, where they can be read.** Delete the bullet if none gives a true duplicate and the owner takes no lane from slice 1. Drop any name whose listed files are mostly false alarms.
5. **No grade** until a child records a fault that scatter itself caused. Banchi's zombie does not count.

Slices 2 and 3 do not depend on each other or on #5950.
