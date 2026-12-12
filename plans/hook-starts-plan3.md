# Plan 3: cut hook process starts (step warm-hook-process), 00:30 CST Dec 5, 2026

**Point.** Use the sample of all 97 transcripts and count starts by what each route cuts per event. The routes rank D1, then C, then a sim_boot_record route, then B. D2 follows D1 after D1 is measured.
- **Route D1** (the guard's agent-call git reads from files) removes about 7,260 git starts. This is counted from code and not measured.
- **Route D2** (the guard's write-call git read from files) removes about 670 more.
- **Route C** (a narrow config_watch row on shell calls, plus a guard refusal) removes about 5,900 starts.
- **sim_boot_record** off the shared Bash matcher, per system, removes about 6,000. The shared per-word `if` route saves at best about 1,000 (Q-S).
- **Route B** (combined Stop) removes 2,456 in the five-member form, or 3,684 with all seven. It waits on Q-B.

The catalog section records every start, generated from code. A warm server still does not pay before these routes. Afterward it could take about 46% of what remains, so reopen it after the re-measure.

## Premises

Format from decision `premise-format` (each fact names its source kind).

- P1 [notes] Main and stable are at cdf51707ba, with PR 4300 (the fork-free python wrapper) and PR 4313 (SubagentStart runs one hook). Source: brief. Checked 2026-12-04 23:58 CST. **Holds for the base; main has moved.**
  - origin/main is now 5a47ca99a4, and stable and the live pin are at 0fa84e0e36.
  - These files are unchanged since cdf51707ba: `settings.json`, `hooks/git_reads.py`, `hooks/config_watch.py`, `lint/hook_catalog.py`, `mods/`.
  - `hooks/guard_core.py` and `hooks/stall_watch.py` changed, but not on any line this plan cites. All cites are at cdf51707ba.
- P2 [measured] The per-event starts are: Bash 7, Edit .py 4, Read of a non-.md file 0, Agent spawn 13, Stop 17. Source: warm-hook-plan3-measures.md. Checked against `settings.json` handlers 2026-12-04. **Holds.**
- P3 [measured] No hook started git. Source: measures. **Fails as a fact about real use; it holds only for those runs.**
  - `C:\Users\ShivamSemwal\.cache\hookmeasure\runs\r_bash1\work` has no `.git` at or above it (ls, 23:5x CST Dec 4).
  - Every measured call came from the main session, with no `agent_id`.
  - The guard's agent-call reads (`agent_worktree_home`, guard_checkout.py:249) and the write-call read (`other_checkout_hit` → `clone_checkouts`, guard_checkout.py:701) cannot fire there. Neither can the Stop members' repo reads (rule `verification-green-proves-only-its-fixtures`).
- P4 [read] sim_boot_record starts 1 bash per Bash call on each of Pre and Post on Windows. Source: settings.json:381-385 and :552-556. Both rows match `Bash` and open with `command -v xcrun … || exit 0`. **Holds.**
- P5 [notes] Two `git --exec-path` starts appear in the Bash window, source unknown. **Unknown.** No hook code names `--exec-path`; my grep of hooks/ and mods/ found nothing.
- P6 [read] session-board runs git at each turn end. Source: mods/session-board/hooks/register.mjs:331-339. **Holds.** The mod is enabled (settings.json `enabledPlugins`).
- P7 [notes] Route C can refuse the spawn and drop the revert. Source: plan 2's refuter. **Fails as stated.**
  - The PostToolUse shell run is the only place an approved shell cap write gets explained and re-baselined. `explained_path` recomputes the explanation from that same call (config_watch.py:468-500).
  - Stop passes no tool, so nothing is explained there (:471-472).
  - With no row, the Stop sweep reverts an owner-approved shell lift. The refusal would block every spawn until then.
- P8 [notes] Route D2 needs each worktree's HEAD, `<common>/HEAD`, and a detached-HEAD fixture. Source: refuter. **Holds.** `clone_worktrees` returns the branch ref per checkout (git_reads.py:191-213), and guard_branch_worktree.py:236 reads it.
- P9 [notes] A combined Stop entry could share one git result. Source: refuter. **Holds, but the gain is nil.**
  - The only read two members share is the cwd's repo top. feedback_guard gets it by git (feedback_guard.py:477); report_guard gets it by a stat walk (report_guard.py:1732).
  - A stat read removes the git read with no combined entry. No other git read repeats across members.
- P10 [ruling] The sim recorder should not run where it does nothing, and the shared route comes first. Source: owner, 11:46 CST Dec 4. Home: open-sheet line 157, with no record home yet. **Holds.**
- P11 [ruling] All starts are recorded live in one place, like the generated pages. Source: owner, 11:46 CST Dec 4. **Holds.** "Extend lint/hook_catalog.py, no second page" is the Sim Manager's reading in brackets on the sheet, not the owner's words.
- P12 [read] decision `hook-if-filters` (the `if` filters) keeps sim_boot_record and prose_judge unfiltered until two conditions hold. Source: hook-if-filters.md, "Reopen". **Holds.**
  - lint/test_settings_matcher.py:1429-1440 pins it.
  - Condition 1 (the Windows churn fixes) has partly landed with PR 4300. Condition 2 (the memory monitor) is unknown.
- P13 [ruling] Stop, PostToolUse and SubagentStop hooks are advisory and fail open. Only the PreToolUse guard and rm_prompt_answer fail closed. Source: decision `guard-hooks-fail-closed`, and hooks/test_wrappers.py:83 (`ADVISORY_EVENTS`). **Holds.**
- P14 [read] No Stop member exits 2 or sets `continue`. Source: a grep of the 7 members at cdf51707ba. **Holds.** The only hit is stall_watch.py:2129, which is its watch mode.
- P15 [read] Two Stop members make model calls: report_guard.py:3817 (the past-ruling judge) and feedback_guard.py:1490 (the repeat judge). Both are conditional. **Holds.**
- P16 [read] `command-hook-timeout` is 600 s (limits.json:24). Ruling 86e (600 s for hooks that make a model-judge call) gives it only to judge hooks (:31). **Holds.**
- P17 [measured] 317 of 3,024 Bash calls (10.5%) in session 9a5547d4 and its 96 agent transcripts hold `<<`. Six name a sim recorder word. Source: a `python -I` one-liner over the jsonl, 23:5x CST Dec 4. **Holds, roughly:** `<<` also catches here-strings and quoted text, so any heredoc count from it is an upper figure.
- P18 [read] Each `if` holds one pattern, and a heredoc command starts every `if` hook (hook-if-filters.md probe (c)). **Holds.**
- P19 [read] The glossary check reads tagged banned words in paths, and `entry (this sense)` is one of them (GLOSSARY.md:12-13, :41). **Holds.** So plan 2's `hooks/combined_entry.py` fails it. This plan's constant is `PLATFORM_EXITS`; `lint/check_glossary.py` passes it against GLOSSARY.md (checked Dec 5, 2026).
- P20 [read] `_git_common_dir` (guard_checkout.py:456) reads files alone and returns '' on a miss. `_checkout_root_by_stat` (guard_core.py:2613) reads stat alone. Both spawn no git. Source: the two bodies at cdf51707ba. **Holds.**
- P21 [ruling] Owner ruling 111c (about 23:16 CST Dec 4, 2026): move `docs/records.md`, `docs/catalog.md` and `docs/concepts/` off PR branches. Source: generated-pages-move-picks.md, "Owner ruling that governs". **Holds as relayed.** Where the pages live is question 108, open with the owner.
- P22 [notes] The Sim Manager's picks of 00:19 CST Dec 5, 2026, are not owner rulings. Route B waits, as one step (B). Q-S gains the shared per-word `if` option. Route D is split into D1 and D2. Route 1 waits on the pages move. The rollout order is set under Rollout overall. Source: the Sim Manager's picks. **Holds for this plan.**

## Sample and counting

- **Events.** Session 9a5547d4 (Dec 3) plus its 96 agent transcripts:
  - Bash 3,024 (main 109)
  - PowerShell 240
  - Edit or Write of a non-.json file 657
  - Edit or Write of a .json file 16
  - Read of a .md file 75
  - Agent 134
  - SendMessage 191
  - Stop 307
- **These are floors.** Plan 2 counted the main transcript only.
- **Starts per event are measured where P2 measured them.** PowerShell (guard 2 plus config_watch 2) and SendMessage (2) are counted from settings.json, not measured.
- **Today's total is about 32,400 hook starts**, before git:
  - Bash 21,168
  - Stop 5,219
  - Edit or Write 2,628
  - Agent 1,742
  - PowerShell 960
  - SendMessage 382
  - Read .md 150
  - .json writes and Skill about 120
- **Guard git, counted from code (unmeasured):**
  - 2 per guarded agent call (git_reads.py:131 and :137, reached through the memo `_common_dir`, guard.py:4274). Route D1 covers these.
  - 1 per write or cd-move call in any session (git_reads.py:199). Route D2 covers this.
  - The sample has 3,631 guarded agent calls and at least 673 file writes, so at least about 7,935 git starts: about 7,262 (D1) and about 673 (D2).

## Routes

Landing order is set under Rollout overall.

### 1. Catalog section "Process starts" (the owner's ask)

**Waits on the pages move.** Per generated-pages-move-picks.md, the catalog moves in slice E1 of generated-pages-move-build-plan.md (picks items 4 and 5). E1 starts when slice C is on stable and slice A is on main (picks item 3). Slice A is the generator's output root, in its narrow form (picks item 1).
- Where the pages live is question 108, open with the owner. It blocks slices D and E.
- The picks name the default shape for the pages branch: an orphan branch, with links made absolute to main (picks item 6). That default goes into question 108's option text.
- Until question 108 answers, this route names no page path and writes no code.

- **What it adds.** A new section in `docs/catalog.md`, written by `lint/hook_catalog.py`. There is no second page. It has two tables.
  - **Starts per call.** It has one row per fixed call:
    - Calls: Bash plain, Bash with a heredoc, PowerShell, Edit .py, Edit .json, Read .md, Agent, SendMessage, Stop, SubagentStop, UserPromptSubmit.
    - Columns: hooks started (that is, bash starts), python starts on Windows, python starts on Mac and Linux, `claude -p` starts, and git sites reachable.
  - **Start sites.** One row for each call in hook code that starts a process: program, file:function, and the leading args. Every git site is marked "conditional". The page gives no git number per event, because that depends on repo state.
- **One home.**
  - Move `handler_rows`, `pre_tool_covers`, `command_text`, `if_matches` and `starts_for` (lint/test_settings_matcher.py:398, :1170-1248) into a new `lint/hook_starts.py`. The catalog and the test then both import it.
  - Add a `PLATFORM_EXITS` constant there: the hooks whose row exits in bash on a platform (sim_boot_record without xcrun; stall_watch Pre in the foreground on MINGW).
- **Scanners.**
  - .py: `ast`, which hook_catalog already imports. It finds calls to the start helpers (`_git`, `_run_git`, `git_run`, `git_out`, `_nowindow.run`/`Popen`, `subprocess.*`) whose first list item is a string constant or `resolve_program("<name>")`.
  - .mjs and .tsx: `mask_js` (lint/find_time_pinned.py:1021) first, then `$.process.run([`.
  - Reach comes from the static import graph of each registered script.
- **"Live" is ambiguous; I read it as generated from code.** The owner's words say "like how pages are made automatically". A measured column would need a counter on each tool call, which rule `outcomes-mechanize-rules` bars (it reads on demand, never per tool call). The harness in `~/.cache/hookmeasure` stays an on-demand measure.
- **Cost.** 0 per event. It runs only when the page is built.
- **Tests (red first: test-practices P2, P3, P8, P12).**
  - `lint/test_hook_catalog.py` gets new rows:
    - a fixture settings file with known hooks gives the known counts;
    - a `_git(where, "rev-parse")` site is listed;
    - git named only in a comment or docstring is not;
    - a `.mjs` file with `'git'` inside a template literal or comment is not listed (rule `building-scanner-respects-strings`).
  - P11: `test_hook_platform_exit.py` checks each `PLATFORM_EXITS` row against the real row run.
  - Checked reader for the numbers (rule `verification-checked-reader-for-numbers`): a case runs the Stop and Bash rows through `testing/cost_probe.py` `children()` and asserts the page's python counts.
- **Order.** Lands after slice E1, on the moved catalog. It lands before C2, route 4 and B: all three edit `lint/test_settings_matcher.py`, and this route moves helpers out of it. It also edits `lint/hook_catalog.py` and its test, which slice A edits too.
- **Failure modes.**
  - A start site the scanner misses: a call through a wrapper name not in the helper list. The start-site row then lies. Mitigation: the helper list is a constant, and a test fails on any `subprocess`/`_nowindow` call in a hook module the scanner cannot classify.

### 2. Route D: the guard's git reads from files, in two PRs

**D1: agent calls (being built now, as its own PR).**
- **Scope.** The two git starts of each guarded agent call (git_reads.py:131 and :137, via guard_checkout.py:249 and :199) go to file readers: `_git_common_dir` (guard_checkout.py:456) for the common dir, and `_checkout_root_by_stat` (guard_core.py:2613) for the checkout root. Each is called where it is. No function moves.
  - Edits: `hooks/guard_checkout.py` at the call sites (:249, :199), and the tests.
  - No edit of `hooks/guard_core.py` while PR 4326 (an open pull request) is open.
- **Empty answer means ask git.** `_git_common_dir` returns '' on a miss. An empty answer means "ask git", never "clear". D1 falls back to git, not to clear, when:
  - `GIT_DIR`, `GIT_WORK_TREE` or `GIT_COMMON_DIR` is set;
  - a `.git` file lacks `gitdir:` or names a missing folder;
  - `<common>/config` holds `bare`, `worktree =` or `worktreeConfig`;
  - any read errors.
  - The per-process memo stays.
- **Who gains.** `agent_worktree_home`'s guarded calls (guard_checkout.py:249, :199).
- **Saving per event (counted, unmeasured).** An agent's guarded call: −2 git (−1 outside a repo, where `--show-toplevel` fails). Sample: 2 × 3,631 = about 7,260 of the 7,935 counted git starts.
- **Gap closed.** Under load, a file read cannot time out into "unknown → allow" (guard_checkout.py:249-255). That closes the gap the Dec 3 incident showed.
- **Measure.** Re-run the harness on an agent's own Bash and Edit calls (`agent_id` payload) in a git fixture with a linked worktree. D2 waits on this measure. The busiest event has not been measured before this.
- **Tests.**
  - An agent's Bash call in a linked worktree costs 0 git. This is a new case, or an extension of tests/guard/s04342-two-worktrees-one-branch.py if that file holds the count (P12, extend before add). It does not extend tests/guard/s03975-branch-worktree.py:412, which is `base_copies_read_cost_case`: it tests `dirty_paths_are_pushed_copies`, not an agent's call. The case is shown red on cdf51707ba through `bin/red-run` before the fix (2 git starts).
  - Extend tests/guard/s04342-two-worktrees-one-branch.py with a differential table: the file read of the common dir equals git's answer. Compare as sets, because the order callers depend on is unknown.
  - Fixtures (D1): a relative `gitdir`; a drive-form `gitdir`; a missing `commondir`; bare (falls back); `core.worktree` (falls back); `GIT_DIR` set (falls back, and the git call is counted).
  - Existing worktree-home cases stay green (P11).
- **Failure modes.**
  - A file answer that differs from git gives a wrong worktree-home or other-checkout verdict: either a refusal of a correct move, or an allow.
  - This is a guard change, so it gets the guard review rounds.
- **Rollout.** One PR, now. It touches no file that route 1, C1 or route B touches.

**D2: write and cd-move calls (after D1 is measured).**
- **Scope.** `clone_worktrees` (git_reads.py:191-213) reads by file: `<common>/HEAD`, and each `<common>/worktrees/<name>/gitdir` and `HEAD`. The common dir comes from one file reader. D2 moves that reader to `hooks/git_reads.py` as its one home (rule `building-one-home-per-capability`), and guard_checkout.py imports it there. D1 does not move it.
  - It falls back to git, never to clear, on the same list as D1.
  - It keeps the per-process memo.
- **Who gains.** `other_checkout_hit` (guard_checkout.py:701) and `guard_branch_worktree.py:236`. The reads at guard.py:1438, guard_readonly.py:282 and janitor/agent_end_reap.py:288 gain only where they reach `clone_worktrees`. That is not traced here.
- **Saving per event (counted, unmeasured).** A write or cd-move call: −1 git. Sample: about 670 (673 file writes).
- **Tests.**
  - A differential table: the file read of each worktree's branch ref equals git's answer. Compare as sets. It extends tests/guard/s04342-two-worktrees-one-branch.py (P12).
  - Fixtures (D2): primary on a branch; primary detached; worktree detached (P8); a prunable worktree (folder gone).
  - The D1 fallback fixtures (bare, `core.worktree`, `GIT_DIR`) also run here.
- **Failure modes.** A wrong branch ref gives a wrong other-checkout verdict. This is a guard change, so it gets the guard review rounds.
- **Not in D1 or D2.** The stale_install prompt reads (about 3 starts, `local_sha` HEAD, `origin/stable`, merge-base when behind) stay as they are. Refs by file (`head_sha_by_file`, :356) are not planned. Named so none drops.

### 3. Route C: config_watch's shell row, narrow, plus a guard refusal

**Waits on Q-C.**

- **C1, the guard.** Step 9d2b sits after `lift_passed_hit` (guard.py:3955). It refuses an Agent, Task or Workflow spawn while a watched settings file's **cap reading** differs from config_watch's baseline.
  - It compares readings, not digests (Decision 7, config_watch.py:42-45).
  - A file with no baseline is not refused, which matches today's allow on first sight.
  - The reader goes in a new stdlib-only `hooks/cap_baseline.py`, which takes `store_dir`, `store_key`, `digest`, `read_file` and `load_baseline` from config_watch.py:201-275.
  - It is added to `hooks/guard-set.txt`, as `cap_deadline.py` is at :12. The guard cannot import config_watch, which loads the whole guard (:115-127).
  - **The refusal names a remedy within the turn.** A Bash call that matches the row's `if` runs the sweep, which reverts the change and clears the refusal. Without that remedy, every spawn is refused until Stop. The refusal text names no forbidden target (rule `git-remedy-never-names-target`).
- **C2, settings.** Split settings.json:473-478 into:
  - `Bash` with `if: Bash(*SUBAGENT_MODEL*)`;
  - `PowerShell` with `if: PowerShell(*SUBAGENT_MODEL*)`;
  - `MultiEdit`, unchanged. MultiEdit is not a tool in 2.1.334 (probe d2).
- **Why the narrow row covers approvals.** An explained shell write needs `guard.cap_change(raw)`, which needs the case-sensitive key `CLAUDE_CODE_…SUBAGENT_MODEL` in the text (guard_model_cap.py:45-48). So every approved shell write still reaches the row, and Stop keeps sweeping.
  - Gap: a key written only after an unquoted `#` reaches no `if`. The cost is a visible revert at Stop.
- **Saving per event.**
  - Bash 7 → 5. Post wall drops by config_watch's share: 0.90 s Post median, with config_watch at 0.66 s median per hook.
  - PowerShell 4 → 2 (counted).
  - Sample: 2 × (3,024 − 317 heredocs) + 2 × 240 ≈ 5,900.
- **Tests.**
  - `hooks/test_config_watch.py`, which already holds the spawn deadline cases, gets new cases:
    - a cap reading that differs from the baseline: spawn refused, for Agent and Workflow;
    - controls: no baseline; a non-cap key changed; equal.
    - Red on cdf51707ba.
  - `lint/test_settings_matcher.py`:
    - `COUNT_CALLS` (:1115) Bash target 5 → 3, together with route 4;
    - a case that every `cap_change`-true shell fixture matches the row's `if` pattern, built from `AGENT_CAP_KEY` (rule `building-allow-list-is-the-constant`). This is a model of the harness, not proof of harness behaviour: it checks that the fixtures carry the pattern text. It cannot see the harness strip a leading `VAR=` or skip text after `#`.
  - Rewrite the "Unfiltered route kept" row of hook-if-filters and the docstring at config_watch.py:31-36.
- **Rollout.** C1 first, then C2. Otherwise a window opens where an unnamed shell cap write is neither reverted nor refused.
- **Failure modes.**
  - An unnamed shell cap write (`cp`, a script) now stays until Stop or a .json Edit. Spawns are refused meanwhile. That is stricter than today's revert-and-allow, so it opens no safety hole.
  - A `claude` started from Bash in that folder reads the unasked cap until Stop.

### 4. sim_boot_record (Q-S)

**Waits on Q-S.** The options are in Q-S.

- **The shared per-word `if` route comes first.** It is option (a) in Q-S, per the owner's word of 11:46 CST Dec 4: "a per-system route is allowed when forced, the shared route first".
  - Heredocs alone start the ten rows: 2 × 10 × 317 = 6,340, an upper figure (P17, P18), against 6,048 today. That is break-even.
  - Best case: about 1,000 starts saved (the refuter's estimate). Beyond that, unknown.
- **Mac.** On a Mac it is worse: each matching hook also starts python. Today a Mac runs 2 bash and 2 python per Bash call (the python check of `BASH_GUARD`, sim_boot_record.py:43).
- **Saving per event, for the per-system route (Q-S (b)).**
  - Bash 5 → 3 on Windows and in the cloud. Sample: −6,048.
  - A Mac Bash call outside an iOS repo: −4.
- **Tests.** Re-point, red then green:
  - `UnfilteredHooks` (test_settings_matcher.py:1429);
  - `SimBootRecord` in lint/test_hook_platform_exit.py (rows on Pre and Post);
  - `MOVED` (test_wrappers.py:82) if the rows leave.
  - If Q-S (a) is chosen, also:
    - a case that each row's `if` matches exactly the commands `BASH_GUARD` matches (the per-row argument);
    - a `declines`-style check, a row that starts the hook and the hook declines, as config_watch's two Edit rows have (settings.json:483-495).
    - A row that matches two words starts the hook twice, so each row needs its own argument.
- **Failure mode (any route that moves the Bash row).** A boot the hook no longer sees goes unrecorded, so the sweep keeps that device booted. The cost is RAM, never a wrong shutdown (decision `sweep-shuts-down-idle-simulators`, ruling 2).

### 5. Route B: a combined Stop entry (Q-B)

**Waits on Q-B.** It is one step, B, in one PR: the script with its tests, the settings switch, and the re-points. The wall measure is taken before the switch merges.

- **New `hooks/stop_members.py`.** It holds `MEMBERS`, one constant, in this order:
  1. `reread_check --stop`
  2. `config_watch`
  3. `precompact_handoff --nudge`
  4. `ruling_home`
  5. `stall_watch --stop`. It runs last: it makes a `gh api` call (stall_watch.py:1863), and hang-prone members run last.
  - Under Q-B (b), where `feedback_guard` and `report_guard` go among the hang-prone members is open. Both make model calls (P15).
  - `reply_judge` keeps its own async row (settings.json:180-182).
- **How it runs each member.** `runpy.run_path(path, run_name="__main__")`, with `sys.argv`, stdin and stdout swapped and `SystemExit` caught. After each member it restores `sys.path` and drops the modules the member added (stall_watch imports report_guard, :2102).
  - A member that raises prints one stderr line naming itself.
  - A missing member script prints a stderr line, and the rest still run.
- **Merging outputs.**
  - Block if any member blocks.
  - Join reasons in member order. Join `systemMessage` and `additionalContext` with newlines.
  - Cut text through `hook_text.fit` only where its limits row is enforced (hook_text.py:5). The Stop rows are not enforced, so no cut.
  - Exit 0 (P14).
  - The harness's own join of two Stop blocks is unknown. Probe it with the stub harness from hook-if-filters and copy it.
- **Watchdog.** One daemon thread, started before member 1. It fires at the first of two times:
  - the current member's own old timeout (from the settings rows into `MEMBERS`);
  - the entry row's limit less `ready-hook-cleanup`. That is 598.8 s under a 600 s row (command-hook-timeout − ready-hook-cleanup, as the guard's ready budget is derived). Under (a)'s 90 s row it is 88.8 s.
- **When it fires.** Under a lock, it writes the merge of the finished members to the real stdout as UTF-8 and flushes, because `os._exit` skips the flush. It prints one stderr line naming the cut member and the skipped ones, then calls `os._exit(0)`.
- **Watchdog cost record** (in decision `stop-members-one-process`, plus the docstring): 1 thread per Stop process, 0 process starts, 0 files, and it ends with the process. A test proves it: `cost_probe.children()` sees no start from the watchdog, and one extra thread is alive.
- **The settings row.** Advisory wrapper. Its timeout is the entry row's limit:
  - (a): 90 s, the sum of the five old rows (settings.json:136, :154, :163, :172, :200: 10, 20, 20, 30, 10). No 600 s row covers a non-judge member.
  - (b): 600 s. It holds two model-judge members, which ruling 86e (600 s for model-judge hooks) covers.
  - If `stop_members.py` is missing, it prints one stderr line, as call_judge does at settings.json:345.
- **Saving per event.**
  - (a): Stop 17 → 9. Sample: −2,456.
  - (b): 17 → 5. Sample: −3,684.
- **Wall time is unknown.** Today the Stop wall is 0.69 s median, run in parallel. The sum of the five members' per-hook medians is 1.96 s, and each median includes a bash and a python start. So serial in one process lands somewhere between those two. Measure it with the harness before the switch merges.
- **Refusals and the brief's limit.** The brief's limit is "a combined entry never turns a member's refusal into a pass." Neither (a) nor (b) meets it. A hung member drops the members after it for that Stop, and their refusals then become passes. Running hang-prone members last shrinks that loss. It does not remove it. The departure is recorded in Q-B.
- **Tests.**
  - New `hooks/test_stop_members.py`: no existing case covers a combiner (P12).
  - For each member, its verdict alone equals its verdict inside the entry, on these fixtures:
    - block, message only, silent;
    - crash, `SystemExit`, missing member;
    - two blocks;
    - reasons near a cap;
    - a member that never returns (it waits on an Event that is never set, with a test-written short deadline, P5): the finished members print, and the rest are named.
  - Mutant: dropping a member turns its case red (P3, P9).
  - Starts per Stop: extend `stand_in_run` (test_wrappers.py:889) over every Stop row. Want 4 python starts under (a); cdf51707ba gives 8.
  - Re-point S10 (test_stall_watch_stop.py:625) and `STOP_SCRIPTS_AFTER_SWAP` (test_settings_matcher.py:630).
  - `check_hook_stubs` counts the `MEMBERS` scripts as called.
- **Failure modes.**
  - A hung member drops the members after it for that Stop, and the brief's limit is not met (above).
  - Under (b), the two judge calls run back to back, and stall_watch and report_guard both add their correction tail (report_guard.py:345-348). That needs a dedupe.

### Rollout overall

- One PR each.
- **Landing order.**
  1. D1, now, on its own PR. D2 after D1 is measured.
  2. C1 after Q-C. C1 touches guard.py and new files, none of them D1's or route 1's.
  3. Route 1 after slice E1 and question 108.
  4. C2 after C1 and route 1. C2, route 4 and B each edit `settings.json` and `lint/test_settings_matcher.py`, so they go one after another, in that order.
  5. Route 4 after Q-S and C2. It also edits `hooks/test_wrappers.py:82` (`MOVED`).
  6. B after Q-B and route 4. B's re-points (test_settings_matcher.py:630, test_wrappers.py:889) are in B, not in a separate step.
- Scripts land before the rows that name them: C1 before C2, and B's script in the same PR as its row.
- After each PR, re-measure the five events through `verdict` with the same harness and confirm the catalog numbers.
- **What a running session sees.**
  - `~/.claude/settings.json` links to the live pin, so a change reaches sessions once stable moves.
  - Project settings reload in 1.8 to 8.1 s (hook-changes-live PC probe). The user-settings link case is unknown.
- **Merge practices** (decision `merge-practices`):
  - M3: a clean merge with main, plus a green run or a lane-lint PASS.
  - M6: a fix check per finding.
- **Review.** Routes D1, D2, C1 and B change a guard verdict or program logic, so each gets a fresh reviewer.

## Git-start list (counted from code, cdf51707ba)

| When | Site | Starts | Route |
| --- | --- | --- | --- |
| Each guarded call from an agent | `_read_common_dir` (git_reads.py:131, :137) via guard_checkout.py:249/:199 | 2 (memoized per process) | D1 → 0 |
| Each write or cd-move call, any session | `clone_worktrees` (git_reads.py:199) via guard_checkout.py:701 | 1 | D2 → 0 |
| Guard rules on git-shaped commands | guard_merge, guard_paths, guard_push_delete, guard_shared_tree, guard_pointer, guard_review_log, guard_core.py:2127/:2534, guard_branch_worktree.py:236 | conditional, unknown | D2 covers only the :236 list |
| Agent end (SubagentStop) | agent_end_reap.py:288 (`primary_checkout`, no memo), :523 (`status`), `worktree_live_session` | 3 or more | D1 or D2, by the read used → 1 or more |
| Stop | feedback_guard.py:477 (toplevel per folder), :696, :775, :1301, :1683 | conditional; the page and inbox paths | :477 → stat read (P9) |
| Stop | ruling_home.py:415, :432 | only on a turn that wrote a memory file | none |
| Stop | report_guard `last_commit_epoch` (report_guard.py:2120 → git_reads.py:322) | only for a stamped rewritten decision, up to `REWRITE_CAP` | none |
| Stop, not git | stall_watch `gh api` (stall_watch.py:1863), report_guard `gh api` (:3484), reply_judge `claude -p` | conditional / 1 | none |
| Prompt | stale_install: `local_sha` HEAD, origin/stable, the clone's origin/stable (:162), plus merge-base when behind (:170) | about 3 | Not in D1 or D2. Refs by file (`head_sha_by_file`, :356) not planned |
| Session start | session_start.sh (fetch, merge, ls-remote) | about 16 first time (measured) | out of scope |
| Mods, each turn end, attach, and every 5 min idle | session-board register.mjs:339 (1); desktop-statusline register.tsx:123-124 (2, desktop only) | 1 to 3 | none |
| Mods, on their own command | plain-diff register.mjs:118-121 | 3 | none |
| Mods, each main turn end (not git) | decision-watch register.mjs:151 (1 python), finder at :128 the first time | 1 or more | none |

Sharing a git result inside a combined Stop gains nothing beyond the stat read of the repo top (P9).

## Warm-server finding

- **After the routes** (C, sim, B (b), D1 and D2), the per-event starts left are:
  - Bash 3 (guard 2, stall_watch Pre 1)
  - PowerShell 2
  - Edit or Write 4
  - Agent 13
  - SendMessage 2
  - Stop 5
- **Sample after the routes:** about 16,100 starts. Advisory hooks a server could take hold about 7,500 (46%):
  - stall_watch 3,024
  - prose_judge 1,314
  - Agent hooks other than the guard and the judge's `claude.exe`, 10 per spawn: 1,340
  - SendMessage 382
  - Stop 1,228
  - reread_check 150
- **Under B (a):** about 17,300 left, with about 8,700 takeable (50%).
- **Compared with plan 2.** Plan 2 said 2,400 of 5,000 (48%). The share holds; the absolute counts are larger because agents are now counted.
- **It still does not pay now.**
  - Routes C and 4 alone cut about 12,000 with no new process.
  - The largest block left is the guard's own 2 starts × about 3,900 guarded calls (about 7,800). It stays out of reach until the first plan's Q2 (the guard's failure mode).
  - The per-start CPU cost and the transport are still unmeasured. Q1 to Q3 stay parked.
  - Reopen after routes C, 4 and B are measured.
- **Largest measured item nothing here touches:** call_judge's `claude.exe` start, 3.40 s median Pre wall per Agent spawn, with a mock reply.

## Out of scope (named so none drops)

- Route F (combine call_judge and blind_brief): open issues are in plan 2's refuter (three matchers; the deny and ask merge).
- The SubagentStop pair (agent_end_reap and the SubagentStop guard, both advisory, 2 starts each): could be combined as in B. Not planned.
- A prose_judge `if` filter (2 per Edit or Write, 1,314 in the sample): decision `hook-if-filters` keeps it unfiltered.
- stall_watch Pre on Windows (1 bash per Bash call, 3,024 in the sample): an `if` cannot read `run_in_background`. No plan.

## Not to claim without a measure

- Seconds saved by D1 or D2. A git start took 3.47 s once under load, Dec 3.
- The serial Stop wall.
- The per-start CPU cost under the antivirus.
- The heredoc share outside this one session.
- Any per-day count.

## Questions for the owner

Each question blocks one route only. Q-B blocks route B. Q-C blocks C1 and C2. Q-S blocks route 4. Route 1 waits on question 108 (where the pages live), not on these three. D1 waits on none of them.

**Q-B. How the Stop hooks run in one process.**
- Goal: fewer starts per Stop.
- Problem: one entry has one timeout, and the members run in series. Stake: the Stop wall, and the verdicts of the members after a hung one.
- Based on: read, settings.json:130-200 and the Stop rows' timeouts (:136, :145, :154, :163, :172, :181, :191, :200); measured, Stop 17 starts and 0.69 s median; read, limits.json:24 and :31.
- Departs from: settings.json Stop rows. Each member's own timeout becomes a watchdog deadline in `MEMBERS`, under one entry row. Under (a) that row is 90 s, so no 600 s row covers a non-judge member, and ruling 86e (600 s for model-judge hooks) is not reached. A hung member still drops the later members for that Stop, where today they run. Neither form meets the brief's limit "a combined entry never turns a member's refusal into a pass" (route 5). Whether any check ties hook timeouts to limits.json rows is unknown: the refuter's grep found none.
- (a) Recommended. Combine the five fast members; report_guard, feedback_guard and reply_judge keep their rows. The entry row is 90 s, the sum of the five old rows, so no timeout is invented. Hang-prone members run last, with stall_watch last.
  - Gain: −8 per Stop (−2,456 in the sample); no model calls in series.
  - Lose: a serial run of five; the hang loss above.
- (b) Combine all seven synchronous members. The entry holds two model-judge members, so its row is 600 s, which ruling 86e covers.
  - Gain: −12 per Stop (−3,684).
  - Lose: the two judges run back to back, and a dedupe is needed for the repeated correction tail; the hang loss above; where the two judges go among the hang-prone members is open.
- (c) No combined entry.
  - Gain: no risk.
  - Lose: 17 starts per Stop stay.

**Q-C. Narrow config_watch's shell row and add a spawn refusal.**
- Goal: 2 fewer starts per Bash and PowerShell call.
- Problem: the row is the second layer against a shell cap write. Stake: an agent spawned under an unasked cap.
- Based on: read, config_watch.py:31-36 and :468-500; read, guard_model_cap.py:45-48.
- Departs from: hook-if-filters' "Unfiltered route kept" row for config_watch (Bash and PowerShell), and config_watch's "restore happens before the next tool call can spawn one". An unnamed shell write is reverted at Stop, and spawns are refused until then.
- (a) Recommended. Narrow rows, plus guard step 9d2b, with Stop still sweeping.
  - Gain: about 5,900 starts in the sample, and about 0.6 s off each Bash call's Post wall.
  - Lose: a guard change, so the guard review rounds; a `claude` started from Bash sees the unasked cap until Stop.
- (b) Keep the row.
  - Gain: no change.
  - Lose: 2 starts per shell call stay.
- The refuter's form, with no row at all, is not an option: Stop would revert every approved shell lift (P7).

**Q-S. The sim boot recorder on Bash.**
- Goal: no recorder start where it can do nothing (owner, 11:46 CST Dec 4).
- Problem: each Bash call starts the recorder twice on Windows, and the hook schema I read has no platform key. Stake: the record of a boot started from Bash.
- Based on: measured, 2 bash per Bash call on Windows; read, sim_boot_record.py:43; decision `sim-test-is-the-one-boot-path` rulings 4 to 6; the owner's word of 11:46 CST Dec 4, "a per-system route is allowed when forced, the shared route first".
- Departs from: decision `sweep-shuts-down-idle-simulators` ruling 1 (a Bash hook records each boot). It is departed from in options (b), (c) and (e). Option (a) departs only if its per-row arguments fail. Option (d) does not depart.
- (a) Recommended, per the owner's word. The shared per-word `if` route. One `if` per word of `BASH_GUARD` (sim_boot_record.py:43) on the shared row, each with a per-row argument and a `declines`-style check, as config_watch's two Edit rows have (settings.json:483-495).
  - Gain: at best about 1,000 starts in the sample (the refuter's estimate). Heredocs alone start 2 × 10 × 317 = 6,340 (an upper figure, P17) against 6,048 today: break-even.
  - Lose: a per-row argument to write and check for each word; a row that matches two words starts the hook twice; no saving near the 6,048 that (b) gives.
- (b) The per-system route, allowed only when (a) is forced. Move the Bash part of both rows into the iOS repos' project settings (skill `ios-apps`); keep the MCP row shared.
  - Gain: −2 per Bash call on Windows and in the cloud (−6,048 in the sample), −4 on a Mac outside iOS repos.
  - Lose: one PR in each iOS repo, which is work in other repos and needs your yes; a boot started from Bash outside an iOS repo goes unrecorded and stays booted.
- (c) Drop `Bash` from the shared matcher and rely on the guard's boot rules and `bin/sim-test --record`.
  - Gain: the same cut, with one edit.
  - Lose: boots inside fastlane, flutter, react-native, tuist or expo go unrecorded everywhere.
- (d) Fold the sim recorder's Pre row into stall_watch's Pre row.
  - Gain: −1 per Bash call; no change to the record.
  - Lose: half the cut; two hooks in one row.
- (e) A per-platform settings file written at install (the "when forced" case).
  - Gain: −2 on Windows only.
  - Lose: settings.json stops being one linked file.

## Files

- Repo, read at cdf51707ba: `C:\Users\ShivamSemwal\Clones\claude-settings\.claude\worktrees\silly-mendel-cfa24a\`
  - `settings.json`
  - `hooks\git_reads.py`, `hooks\guard_checkout.py`, `hooks\guard_core.py`, `hooks\guard.py`, `hooks\guard_model_cap.py`, `hooks\config_watch.py`, `hooks\cap_deadline.py`, `hooks\guard-set.txt`
  - `hooks\sim_boot_record.py`, `hooks\stale_install.py`, `hooks\feedback_guard.py`, `hooks\ruling_home.py`, `hooks\limits.json`
  - `hooks\test_wrappers.py`, `hooks\test_config_watch.py`, `hooks\test_stall_watch_stop.py`
  - `lint\hook_catalog.py`, `lint\test_hook_catalog.py`, `lint\test_settings_matcher.py`, `lint\test_hook_platform_exit.py`, `lint\check_hook_stubs.py`, `lint\find_time_pinned.py`, `lint\report_guard.py`, `lint\check_glossary.py`
  - `testing\cost_probe.py`
  - `tests\guard\s03975-branch-worktree.py`, `tests\guard\s04342-two-worktrees-one-branch.py`
  - `mods\session-board\hooks\register.mjs`, `mods\desktop-statusline\hooks\register.tsx`, `mods\decision-watch\hooks\register.mjs`, `mods\plain-diff\hooks\register.mjs`
  - `docs\decisions\hook-if-filters.md`, `docs\decisions\guard-hooks-fail-closed.md`, `docs\decisions\sweep-shuts-down-idle-simulators.md`, `docs\decisions\sim-test-is-the-one-boot-path.md`
  - `GLOSSARY.md`
- Measures: `C:\Users\ShivamSemwal\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_cb618494-6d72-432c-b078-37e33b67a146\warm-hook-plan3-measures.md`
- Sample: `C:\Users\ShivamSemwal\.claude\projects\C--Users-ShivamSemwal-Clones-claude-settings\9a5547d4-762c-4492-94e2-fdfdea934018.jsonl` and its `subagents\`
- Refuter's verdict on this plan: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\hook-starts-plan3-refuter.md`
- Order dependency (pages move): `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md`
- Pages move picks, which govern the order dependency: `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-picks.md`

Next: D1's PR now. Q-B, Q-C and Q-S go to the owner. Route 1 waits on question 108.
