# Rule 7 resolves shell variables before it matches a write target

## The ruling

Before rule 7 (frozen-path) matches the target of a shell write, it reads the command left to right. It keeps a table of variable assignments: POSIX `VAR=value` (also after `export`, `declare`, `typeset`, `readonly` or `local`) and PowerShell `$VAR = value`.

- The last assignment wins. `unset` clears. A value it cannot resolve clears the older one.
- `$HOME` reads as `~`, also where the guard runs with no `HOME` set.

Each `$VAR` or `${VAR}` reads as its value at that point. Inside single quotes nothing expands. A write whose resolved target is frozen is refused. A variable with no known value at its use stays unresolved, and rule 7 allows it.

Why this option: it refuses only when the resolved target is frozen, so ordinary commands that write to `$OUT` stay allowed. Refusing any write to an unresolved variable when a frozen path is mentioned would fire on a read that writes nowhere frozen, and a guard that cries wolf is spent.

The shell-write scan reads the `--command` value of the guard's own probe as data, for every rule that uses the scan (owner, about 18:12 CST Dec 19, 2026). The guard's own probe is a `probe.py` whose `hooks/` folder also holds `guard.py` and `guard_core.py`. A relative script path after a `cd` is judged as before. Accepted loss: a `probe.py` edited to run its argument could hide a write.

Two safe writes pass (owner, 13:53 CST Dec 26, 2026, "approved"):

- A command that opens with its one `cd <folder>` passes a redirect onto a plain relative name when that folder accepts it. It only removes a refusal. The `cd` joins what follows by `&&`, `;` or a newline, and no word is `.`, `source` or `eval`. The redirect is one the scan reads as the shell's own, and its segment names the file nowhere else (edges: note `frozen-safe-write-edges`). The command runs nothing in the background, sets no `trap` or `coproc`, makes no link with `ln`, `mklink` or `cp -s`, holds no text the scan cannot read (`$(`, a backtick, a function), and is not PowerShell. A name with `~`, `$` or a backtick, and a command's operand, are judged in the session's folder. A folder that exists when the command is checked is trusted.
- The quoted text of a printer, a commit message or the guard's probe in the last segment is data, also when the command does more than print. A command with a background job, `trap` or `coproc` is read as before. This holds for every rule that uses the shell-write scan.
- A script file behind a wrapper (`timeout 5 python3 f`) reads as it does with no wrapper (decision `env-file-stays-unread`, the heredoc bullet).

Owner, 2026-12-28 00:52 CST, kept the guard as it is. The owner's words: "This is preferred for when I ask for emergency changes as normally there's no unasked for way that claude would be there right". Fact, measured 2026-12-28 by calling `pin_hit` (`hooks/guard_frozen.py`, which follows a `cd`): a shell write into the live pin after a `cd` into it is refused. The refused forms are a redirect, `tee`, `sed -i`, `cp`, `mv` and `rm`; this ruling names no other form. No override lifts a shell write into the pin (`never_lifted`, `hooks/guard.py`). An emergency change is an edit-tool change of an opened file, by its pin path, after the owner types `override frozen-path` (decision `owner-override`, "The frozen paths an override opens").

Rule 7 is a fence, not a wall. `settings.json` deny rules still refuse a direct Write or Edit. Owner, 2026-10-07: a value built from another env var, as `D="$CLAUDE_CONFIG_DIR/state/x"`, stays open. A `cp` with a frozen source is refused (`MUTATING_COMMAND` over-refuses `cp` and `mv` on purpose).

Kind: process
Home: hooks/guard_frozen.py
