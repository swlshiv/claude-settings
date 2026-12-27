# Lane `lane/verified-needs-run`: a commit cannot claim a check that did not run

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The mistake.** docs/debts/act-beside-its-refused-check.md on main, seen four times on Dec 24 and 26, 2026. A session sends a check and the commit that reports it in one message. The check is refused or still runs, and the commit runs all the same, so its `Verified:` line claims a run that never passed. The harm: a false proof in git, which a reviewer and a later session trust.

**The wish.** A `git commit` whose message holds a `Verified:` line is refused when the session's own record shows that the named command did not pass: it was refused, it failed last, or it still runs. The refusal names the command, what the record shows, and the way out: read the check's verdict, then commit.

**What the plan must settle first.**
1. What can the guard read? The transcript path is in the hook's payload; other guards read it (search hooks/ for how `rerun-after-body-edit-guard` and the `claims-carry-backing` check read runs). Can it see the result of a call in the same message, and a background task's end? Say what it cannot see.
2. **False alarms are the main risk.** A `Verified:` line is free prose: "python3 lint/test_x.py -> pass", a class name, a CI run id, "none: <reason>", a run made by an agent and named by its parent, a run through `verdict` or `red-run`, a shortened path. Refuse only on proof of the contrary: the same command is in the record and its last result is a refusal, a failure or still running. A command that is not in the record at all passes. Measure that rule on the last 300 commits of this repo that carry a `Verified:` line, as far as their transcripts exist here (/root/.claude/projects/), and count the refusals by hand as right or wrong.
3. Which guard module and rule name; its cost per call: it runs only when a commit message holds `Verified:`, starts no process, writes no file. Decision `mechanize` rules in CLAUDE.md (`outcomes-mechanize-rules`) bind: the record states the cost and a test proves it.
4. Where the message comes from: `-m`, `-F <file>`, a heredoc. What cannot be read passes.
If the measure shows that it cannot be built without mostly false alarms, say stop, and say what small text change helps instead.

**Files.** One guard module (its own family, by the repo's form for a new rule), its cases in the guard suite with a row in GUARD_MODULE_FAMILIES, its planted faults under hooks/mutants/, its decision record of 32 characters or fewer in the slug. Hands off guard_core.py, guard_frozen.py, guard_readonly.py (another session).

**Records.** The new decision, the refusal's row wherever the repo lists its guard rules, and the debt retired by its retire line.

**Done when:** red first: a commit beside its refused check, a commit after a failed last run, a commit while the check still runs; controls pass: a passing run, a run made by an agent, `Verified: none: <reason>`, a CI run id, a command the record does not hold, a message with no `Verified:` line, a message that cannot be read.
