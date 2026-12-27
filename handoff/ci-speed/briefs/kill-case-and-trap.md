# Lane `lane/kill-case-and-trap`: the kill guard reads a case arm and a trap string

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**The gap (mail 40da6429ee2a of the compliance session, 19:27 CST Dec 26, 2026).** Rule machine-wide-kill (hooks/guard_kill.py; decision a-kill-by-pid-needs-an-owned-pid) refuses a kill by name across the machine. It passes two shell forms that Claude writes in normal work:
1. a `case` arm: `case "$1" in stop) pkill node ;; esac`. The arm's pattern `stop)` stands before the command word.
2. a `trap` string: `trap 'pkill node' EXIT`, also `trap "killall vite" INT TERM`. The kill is text that the shell runs later.

**The work.** Judge the command of a case arm, and the string of a trap, as the guard judges a command today: the same allowed forms (a kill by an owned pid, `kill $!`, `kill "$pid"` in a cleanup trap, the shared helpers) pass, and the same refusals and reasons hold. Find first whether hooks/guard_core.py has a splitter or a string reader that already does this for `bash -c` and `eval`, and extend that home, so that other rules which read the same segments gain it too. Say in the plan which other rules would then read a case arm or a trap, and whether that turns a call red that passes today: run the whole guard suite's families that read segments.

**False alarms to avoid.** `trap 'kill $server' EXIT`, `trap cleanup EXIT`, `trap - INT`, `trap '' HUP`, a `)` in a subshell or a command substitution, a case pattern that is itself the word pkill (`pkill) echo no ;;`), a commit message or heredoc text that quotes such a line (note kill-heredoc-false-alarm is a known one: do not make it wider).

**Files.** tests/guard/ (the family of machine-wide-kill, found by its rule name), hooks/guard_kill.py or hooks/guard_core.py, and planted faults beside hooks/mutants/s05163-kill.py. guard_core.py is the compliance session's file: a change there is allowed when the plan shows it is the one home; name it in the report.

**Records.** The kill guard's decision, in place, where it lists the forms it reads. No new debt.

**Cost.** No new process and no file.
