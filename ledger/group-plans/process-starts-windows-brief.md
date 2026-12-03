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
