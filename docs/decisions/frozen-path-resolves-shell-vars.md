# Rule 7 resolves shell variables before it matches a write target

## The ruling

Before rule 7 (frozen-path) matches the target of a shell write, it reads the command left to right. It keeps a table of variable assignments: POSIX `VAR=value` (also after `export`, `declare`, `typeset`, `readonly` or `local`) and PowerShell `$VAR = value`.

- The last assignment wins. `unset` clears. A value it cannot resolve clears the older one.
- `$HOME` reads as `~`, also where the guard runs with no `HOME` set.

Each `$VAR` or `${VAR}` reads as its value at that point. Inside single quotes nothing expands. A write whose resolved target is frozen is refused. A variable with no known value at its use stays unresolved, and rule 7 allows it.

Why this option: it refuses only when the resolved target is frozen, so ordinary commands that write to `$OUT` stay allowed. Refusing any write to an unresolved variable when a frozen path is mentioned would fire on a read that writes nowhere frozen, and a guard that cries wolf is spent.

The shell-write scan reads the `--command` value of the guard's own probe as data, for every rule that uses the scan (owner, about 18:12 CST Dec 19, 2026). The guard's own probe is a `probe.py` whose `hooks/` folder also holds `guard.py` and `guard_core.py`. A relative script path after a `cd` is judged as before. Accepted loss: a `probe.py` edited to run its argument could hide a write.

Two safe writes pass (owner, 13:53 CST Dec 26, 2026, "approved"):

- A command that opens with its one `cd <folder>` has a relative target judged in that folder too, and passes when that folder accepts it. It only removes a refusal. The `cd` must join what follows by `&&`, `;` or a newline, and no `.`, `source` or `eval` may run. Any other shape is judged in the session's folder. A folder that exists when the command is checked is trusted.
- The quoted text of a `printf`, `echo` or other printer in the last segment is data, also when the command does more than print. This holds for every rule that uses the shell-write scan. Accepted loss: a `trap` set earlier can run a script that the last segment writes.

Rule 7 is a fence, not a wall. `settings.json` deny rules still refuse a direct Write or Edit. Owner, 2026-10-07: a value built from another env var, as `D="$CLAUDE_CONFIG_DIR/state/x"`, stays open. A `cp` with a frozen source is refused (`MUTATING_COMMAND` over-refuses `cp` and `mv` on purpose).

Kind: process
Home: hooks/guard_frozen.py
