# Plan: cut process starts on the Windows PC

## Brief, word for word

Your brief is the file C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\process-starts-windows-brief.md. Read it whole and follow it. Read only; write nothing; start no heavy run.

## Plan, word for word

Point: do the cheap cuts first. They need no new process. The shell wrappers and the guard's duplicate git reads cost about 6 to 10 starts per agent Bash call on Windows, by a count from the code that is unmeasured on Windows. A warm hook process can only remove what runs behind the wrapper, and it carries real risk. Build it only after the cheap cuts are measured.

**Premises** (kind, verdict)
- Each process start is scanned, so cost grows with starts (measured, brief): holds by the brief's sample. The cost per start is unmeasured.
- A warm process needs the owner to change `outcomes-mechanize-rules` (ruling): **fails, in part.** Ruling 3.15 already allows a waiting process whose record shows it costs less than it saves (`docs/decisions/session-messages.md:52`). The doorbell uses that path (`.claude/rules/hooks.md`, doorbell paragraph). The owner called the rule stale at 14:20, so a new sentence is proposed below.
- No new hand-written limit (ruling `outsider-fixed-numbers`): holds. Also, `_git` stops a git read after a hand-written 10 s (`hooks/git_reads.py:30`). That number has no row in `hooks/limits.json`.
- The CPU queue makes heavy runs take turns (ruling 9a): unknown. Nothing on main mentions `cpu-queue`; it lives only in draft PR 4192.
- A guard must still refuse when a helper is dead (`verification-recovery-independent-of-state`): holds. Today a guard that times out or crashes fails open (`docs/decisions/guard-hooks-fail-closed.md:10`).
- Stale record: `docs/decisions/hook-if-filters.md:5` says the `if` field filters `config_watch`. `settings.json` holds no `"if":` key. Its reopen condition is "Windows process-churn fixes have landed" (:9), which is this work.

**1. Starts per tool call on Windows** (`settings.json` on origin/main 4a80e2fe69; counted from code, unmeasured)
- Each python hook wrapper costs 3 starts: bash, the fork for `c=$(command -v python3)`, and python. It costs one more fork when python3 resolves to WindowsApps (e.g. `:133`, `:473`).
- **Bash call, about 14 to 15 starts plus the guard's git:**
  - PreToolUse: guard `:323` (3); `stall_watch` `:333` (2 to 3; it forks `$(uname -s)` only to exit on MINGW); `sim_boot_record` `:383` (1; it exits when there is no xcrun).
  - PostToolUse: `config_watch` `:473` (3); `ci_wake` `:483` (4, from bash, `$(cat)`, and the `printf | grep` pipe, before python is reached); `sim_boot_record` `:494` (1).
- **Edit or Write, about 9 plus git:** guard `:323`, `prose_judge` `:363`, `config_watch` `:473`.
- **Read:** 3 (`reread_check` `:393`).
- **Agent:** 9 (`:323`, `:343`, `:353`), then 6 at SubagentStart (`:416`, `:425`) and 6 plus reap children at SubagentStop (`:302`, `:311`).
- **Prompt:** 6 (`:436`, `:441`) plus 2 to 4 git reads (`docs/decisions/stale-install-cost.md:35`).
- **Stop:** 24 (8 entries, `:133` to `:197`) plus the git reads of `feedback_guard` and `ruling_home` (count unknown).
- **Git starts per guard call:**
  - Any call from an agent: 4. `worktree_home_hit` calls `agent_worktree_home` (`hooks/guard_checkout.py:412`). That calls `primary_checkout` (2 rev-parses, `hooks/git_reads.py:97,103`), then `read_agent_home` calls `git_common_dir` (the same 2 again, `guard_checkout.py:199,253`). `_git` keeps no memo (`git_reads.py:25-33`).
  - Any call that can write or `cd` to another checkout: 1 more, `git worktree list` (`guard_checkout.py:701`, `git_reads.py:165`).
  - Other rules: unknown. An audit-hook count (step 3) gives it.
- **Under load the worktree check stops judging.** When git fails, `agent_worktree_home` returns "unknown", which allows (`guard_checkout.py:250-255`). Fewer git starts close that gap too.
- **"git could not be run" refusal:** its source is unknown. A grep of `hooks/` and of the whole repo for that text found nothing, so I do not pin it on a rule.
- **Readers that start no process already exist:** `_git_common_dir` (`guard_checkout.py:456`), `_checkout_root_by_stat` (`hooks/guard_core.py:2613`), `head_sha_by_file` (`hooks/stale_install.py:356`).
- **Suites:**
  - Each guard case starts one python (`tests/guard/s27664-owner-judge.py:133-134`), plus its fixture's git calls. The case count is unknown; the suite prints it (`hooks/test_guard.py:1189`).
  - A mutation run repeats the named cases once per mutant (`test_guard.py:1204`). Lane lint runs it when the diff touches a mutation test file (`docs/decisions/lanes-run-no-full-ci-job.md:24`). This is likely the largest source in a ready pass or lane lint, but unmeasured.
  - Each ready check also starts one `bin/ci-job` per job (`lanes-run-no-full-ci-job.md:61`); its start count is unmeasured.

**2. Options, cheapest first**
- **a1. Wrapper forks** (only `settings.json`).
  - Find python with a shell PATH loop instead of `$(command -v)`: 1 fewer start per python hook.
  - Test `$OS`/`$MSYSTEM` instead of `$(uname -s)` at `:333`: 2 fewer per Bash call.
  - Expected cut: about 5 to 7 per Bash call.
  - Risks: `hooks/test_wrappers.py` pins exit 2 when the script or python is missing (`guard-hooks-fail-closed.md:19`). Running sessions keep their old hook list (`:12`). On this PC the owner copies `settings.json` to `~/.claude` by hand.
  - Unknown: which shell runs hooks off Windows (dash has no bash-only features).
- **a2. File reads for git** (one home). Move `_git_common_dir` into `git_reads` and have `_common_dir` and `primary_checkout` use it. Read `&lt;common&gt;/worktrees/*/gitdir` and `HEAD` in place of `git worktree list`. Keep a memo per process only, which the rule allows. Fall back to git when a file is unclear, never to "clear".
  - Cut: 4 git starts per agent call, 1 per write.
  - Risks: reftable, `core.worktree`, `GIT_DIR`, and Windows drive-form paths.
- **a3. One process per event.** Stop: 24 starts become 3, by one python that imports the 8 hooks. PostToolUse Bash: `config_watch`, `ci_wake` and `sim_boot_record` in one.
  - Risks: output merging, timeouts that differ per hook (10 to 80 s), and keeping the guard's fail-closed path apart from advisory hooks. Keep the guard its own entry.
- **a4. Suites import and call** instead of starting one process per case.
  - Risk: module state carries between cases (`AUDIT_SPAWN_PASSED` `hooks/guard.py:3697`, the `lru_cache`s at `guard_core.py:138,721,806`, `POWERSHELL_CALL`). Test-practices P1 and P8 and `verification-green-proves-only-its-fixtures` mean a slice of cases must keep starting the real launcher (`test_guard.py:88-94`).
- **a5. Bash-free hook entry:** unknown. I found no record of a hook shell setting.
- **b. "Hook server"** (a process, not an agent; GLOSSARY.md:77 puts "worker" in the Not cell for agent).
  - Floor: the harness still starts at least bash for each hook. A server pays off only if the client is not python, for example bash `/dev/tcp`; that is unproven.
  - Its record must show:
    - Dead or slow server: the client judges in-process with the old path, never allows.
    - Code freshness: a hash check of the source on each call, or exit on change (the risk `hooks/launch_guard.py:10-14` exists to stop).
    - Env passed per call: the guard reads `CLAUDE_PROJECT_DIR` and other env (`guard_checkout.py:574`). So one server per session, never one per PC.
    - Start lazily from a hook; stop at SessionEnd. Any idle or connect limit is a `limits.json` row.
    - Who may answer: a local socket could reply "allow".
    - Cost test: starts per call before and after, on this PC.
  - Effort: large.
  - Proposed rule sentence, in place of "That timer starts no new long-lived process": "A long-lived process that we build is allowed only when its record shows it costs less than it saves on the machine it runs on, a test proves that cost, and each caller still judges when it is dead."
- **c. Scheduling.** The load brake reads no CPU (`docs/decisions/machine-load-brake.md:5,7`). A queue spreads starts out but does not cut them.

**3. Best relief per effort: a2, then a1.**
- First step: a2's 4 duplicate rev-parses, all in `hooks/git_reads.py`. Test-author goes first, then a builder.
- Measure, through `verdict`, before and after, on this PC:
  - git starts per guard call, for one fixed agent Bash payload, counted by a Python audit hook on `subprocess.Popen`;
  - wall time of 5 runs of `launch_guard.py` on that payload.
- Tests:
  - P2: a new case asserts 0 git starts for an agent Bash call, red on 4a80e2fe69 by `bin/red-run`.
  - P3: it reads red for the named cause.
  - P8: fixtures for a linked worktree, a `.git` file, a missing `commondir`, and drive-form paths.
  - P11: the existing worktree-home cases stay green.
- Merge: M3, on a green run or a lane-lint PASS; M6, a fix check for any finding.

**4. Do not claim without a measure**
- Any cut in Defender CPU, or in seconds per hook.
- How many bash processes stay alive per running hook (192 bash.exe is the only data point).
- Whether python3 resolves to WindowsApps on this PC.
- Whether the shell wrappers matter more than git or the suites.
- That a hook server saves anything over a2 plus a1.

Input Needed (not blocking; the a2 lane can start meanwhile):
- Should a2 also move the 10 s git limit (`git_reads.py:30`) into `limits.json`, or remove it? Recommend moving it, as its own question.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\settings.json`, `...\hooks\git_reads.py`, `...\hooks\guard_checkout.py`, `...\hooks\launch_guard.py`, `...\tests\guard\s27664-owner-judge.py`, `...\docs\decisions\session-messages.md`.

## The brief file the prompt points at, word for word

# Brief for a Plan agent: cut process starts on the owner's Windows PC (Dec 3)

Repo: swlshiv/claude-settings (local checkout C:\Users\ShivamSemwal\Clones\claude-settings, read origin/main; write nothing; start no heavy run: the PC is loaded).

## Problem
The owner's Windows PC (24 cores) runs five claude-settings lanes plus sessions of other repos. Measured Dec 3:
- 13:20 CST: CPU 100%; a bare `git --version` took 3.47 s (1.04 s at 13:56); a GitHub round trip 0.3 s; a mailbox read (three child starts) 4.8 to 9.8 s.
- 14:08 CST, 20 s sample by program (processes alive at the end only): 16.8 cores busy; Defender antivirus scanner 3.91; claude 2.04 (28 processes); python 2.03 (50); Windows services 1.23; search indexer 0.90; Excel 0.77; Defender sensor 0.61; rapid7 events monitor 0.41; Sysmon 0.33; data-loss service 0.33. Short bash and git starts are not counted. 192 bash.exe, 73 python.exe, 34 git.exe alive at 13:45.
- The security tools are IT's and cannot be changed by us. They scan each process start, so cost scales with starts.
- Effects: hooks and guards time out (a 40 s page read cap, a 3 s mail bound), agents on small briefs run over an hour, ready passes take 4 to 40 min.

## The owner's words (14:12 CST Dec 3)
"couldl eaving long running processes running instead on this device and having the small runs run on those long living processes rather than open close open close save us on here?" and, on Defender being IT's: "thats valid, i'll look into it, but maybe we can do some things to ail the pain?"

## Governing rules and rulings (root CLAUDE.md; verify)
- outcomes-mechanize-rules: tracking, logging, monitoring or measuring that we build reads on demand inside a process already running, never on every tool call; a timer we build starts no new long-lived process; watching must cost less than what it watches. A warm worker process would be a new long-lived process: say plainly whether each option needs the owner to change that rule, and what its record must show (cost, a test of the cost).
- Fixed-numbers ruling (10:27 CST Dec 2; decision outsider-fixed-numbers): no new hand-written limit.
- Ruling 9a: the CPU queue (step cpu-queue-all-heavy-work; draft PR 4192) makes heavy runs take turns.
- verification-recovery-independent-of-state: a guard must still refuse if a worker is dead.

## What the plan must answer
1. MEASURE FIRST, by reading only: how many processes does one tool call start on Windows today? Read settings.json's hook lists (PreToolUse, PostToolUse, UserPromptSubmit, Stop, SubagentStart) and each hook's code for child starts (python, git, gh, bash). Give a count per event with file and line. Name the top sources of starts in a ready pass and in a test suite run (for example a subprocess per test case, `git` calls per check).
2. Options, cheapest first, each with its expected cut in starts and what it risks:
   a. Fewer starts with no new process: one dispatcher process per hook event instead of one per hook; in-process git reads (reading refs and files directly) or cached reads; suites that import and call instead of starting a subprocess per case; bash-free hook entry on Windows.
   b. A warm worker (his idea): one long-lived process per session or per PC that hooks and small runs talk to. How a hook still fails closed when the worker is dead or slow; how it is started without a new watcher; what it does to the rule above.
   c. Scheduling: the CPU queue; fewer agents running tests at once.
3. Which option gives the most relief per build effort, and the first small step that can be measured before and after on this PC (name the measure: starts per tool call, wall time of one guard call, by a bounded command).
4. What must not be claimed without a measure.

Report: a plan of at most 70 lines, big rocks only, each claim with its file and line.

## Added 14:20 CST Dec 3 (sent to the Plan agent as a message)
The owner, on the line "a warm worker is a new long-lived process, which your own rule on timers and watchers bars today": "relatively stale ruling here". So the rule against a new long-lived process is open to change: weigh the warm worker on its merits and say what the rule's sentence should become if it wins. Also measured by another repo's session at 14:10 CST: under load a `git rev-parse` took 3.4 s and a guard printed "git could not be run", refusing an agent spawn. Count git starts per guard call and say which can be read without a process.
